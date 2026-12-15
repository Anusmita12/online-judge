"""The queue between the API and the judging workers, built on two Redis lists.

    enqueue -> [pending] -- claim --> [processing] -- finish --> gone

A worker moves a job to "processing" instead of just removing it. If the worker dies, the
job is still on that list and can be found and retried.

A job is only a submission id. Everything else is in Postgres, the single source of truth.
Delivery is "at least once": a job may occasionally arrive twice, or for a submission that
no longer exists, so workers must handle both.
"""

from functools import lru_cache

from redis import Redis

from app.config import get_settings


class JobQueue:
    def __init__(self, redis: Redis, name: str = "judge") -> None:
        self._redis = redis
        self.pending = f"{name}:pending"
        self.processing = f"{name}:processing"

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
