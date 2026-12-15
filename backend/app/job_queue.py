"""The queue between the API and the judging workers, built on two Redis lists.

    enqueue -> [pending] -- claim --> [processing] -- finish --> gone

A worker moves a job to "processing" instead of just removing it, and keeps renewing a
heartbeat while it works. If the worker dies, the heartbeat expires, and the job is still on
that list to be found and put back (see recovery.py).

A job is only a submission id. Everything else is in Postgres, the single source of truth.
Delivery is "at least once": a job may occasionally arrive twice, or for a submission that
no longer exists, so workers must handle both.
"""

from functools import lru_cache

from redis import Redis

from app.config import get_settings


# Renewed every few seconds. Long enough to survive a short hiccup.
HEARTBEAT_SECONDS = 5
HEARTBEAT_EXPIRES_SECONDS = 20

# Runs inside Redis as one step, so the job can't be lost or doubled halfway.
MOVE_BACK = """
if redis.call('LREM', KEYS[1], 1, ARGV[1]) == 1 then
    redis.call('LPUSH', KEYS[2], ARGV[1])
    return 1
end
return 0
"""


class JobQueue:
    def __init__(self, redis: Redis, name: str = "judge") -> None:
        self._redis = redis
        self.pending = f"{name}:pending"
        self.processing = f"{name}:processing"
        self._alive = f"{name}:alive:"
        self._sweep_lock = f"{name}:sweep"

    def enqueue(self, submission_id: int) -> None:
        self._redis.lpush(self.pending, submission_id)

    def claim(self, timeout_seconds: float) -> int | None:
        """Take the oldest job, waiting up to the timeout. None if nothing arrived."""
        # BLMOVE is a single atomic step, so the job is always on one of the two lists,
        # and two workers can never take the same one.
        job = self._redis.blmove(
            self.pending, self.processing, timeout_seconds, src="RIGHT", dest="LEFT"
        )
        return int(job) if job is not None else None

    def finish(self, submission_id: int) -> None:
        self._redis.lrem(self.processing, 1, str(submission_id))

    # --- Recovery ---

    def beat(self, submission_id: int) -> None:
        """Say that someone is still working on this job."""
        self._redis.set(f"{self._alive}{submission_id}", 1, ex=HEARTBEAT_EXPIRES_SECONDS)

    def stop_beating(self, submission_id: int) -> None:
        self._redis.delete(f"{self._alive}{submission_id}")

    def put_back(self, submission_id: int) -> bool:
        """Move a claimed job to the end of the queue. False if it wasn't claimed any more."""
        moved = self._redis.eval(
            MOVE_BACK, 2, self.processing, self.pending, str(submission_id)
        )
        return moved == 1

    def abandoned(self) -> set[int]:
        """Claimed jobs without a heartbeat."""
        claimed = [int(job) for job in self._redis.lrange(self.processing, 0, -1)]
        if not claimed:
            return set()
        beats = self._redis.mget([f"{self._alive}{job}" for job in claimed])
        return {job for job, beat in zip(claimed, beats, strict=True) if beat is None}

    def all_jobs(self) -> set[int]:
        # Both lists in one step, so a job moving between them can't be missed.
        with self._redis.pipeline(transaction=True) as pipe:
            pipe.lrange(self.pending, 0, -1)
            pipe.lrange(self.processing, 0, -1)
            return {int(job) for jobs in pipe.execute() for job in jobs}

    def may_sweep(self, every_seconds: int) -> bool:
        """True for one caller per period, so several workers don't all do the same check."""
        return bool(self._redis.set(self._sweep_lock, 1, nx=True, ex=every_seconds))


@lru_cache
def get_queue() -> JobQueue:
    """The API's queue. Short timeouts: a request must not hang because Redis is down."""
    settings = get_settings()
    return JobQueue(
        Redis.from_url(
            settings.redis_url,
            socket_connect_timeout=settings.dependency_timeout_seconds,
            socket_timeout=settings.dependency_timeout_seconds,
        )
    )
