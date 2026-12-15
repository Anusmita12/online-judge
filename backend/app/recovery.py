"""Finds submissions that would otherwise wait forever, and queues them again.

Every worker runs the sweeper in the background; a lock in Redis lets one do it at a time.
It may queue a job that didn't need it. That's harmless, because workers skip submissions
that are already judged. Losing one would not be.
"""

import logging
import threading
import time
from datetime import UTC, datetime, timedelta
from types import TracebackType

from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.db import new_session
from app.job_queue import HEARTBEAT_SECONDS, JobQueue
from app.models import Submission, SubmissionStatus

logger = logging.getLogger("recovery")

SWEEP_SECONDS = 15
CONFIRM_SECONDS = 2
# Old enough that the API has certainly finished queueing it.
UNQUEUED_AFTER = timedelta(minutes=1)


def sweep(queue: JobQueue, confirm_seconds: float = CONFIRM_SECONDS) -> set[int]:
    """Returns the submissions that were queued again."""
    recovered = set()

    # 1. Claimed by a worker that died. Looked at twice, because a job has no heartbeat yet
    #    in the instant after it is claimed.
    suspects = queue.abandoned()
    if suspects:
        time.sleep(confirm_seconds)
        recovered |= {job for job in suspects & queue.abandoned() if queue.put_back(job)}

    # 2. Saved in Postgres but not in Redis at all: the API died between the two, or Redis
    #    lost its data. Postgres is read first, so a job can only be queued too often.
    with new_session() as db:
        unfinished = set(
            db.scalars(
                select(Submission.id).where(
                    Submission.status != SubmissionStatus.DONE,
                    Submission.created_at < datetime.now(UTC) - UNQUEUED_AFTER,
                )
            )
        )
    for submission_id in sorted(unfinished - queue.all_jobs()):
        queue.enqueue(submission_id)
        recovered.add(submission_id)

    if recovered:
        logger.warning("Queued again: %s", sorted(recovered))
    return recovered


def sweep_until(stopping: threading.Event, queue: JobQueue) -> None:
    while not stopping.wait(1):
        try:
            if queue.may_sweep(SWEEP_SECONDS):
                sweep(queue)
        except (RedisError, SQLAlchemyError) as error:
            logger.warning("Sweep failed, trying again later: %s", error)


class Heartbeat:
    """While the "with" block runs, a background thread keeps the job's heartbeat going. If
    the whole process dies, so does the thread, and that is exactly the point."""

    def __init__(self, queue: JobQueue, submission_id: int) -> None:
        self._queue = queue
        self._submission_id = submission_id
        self._done = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self._done.wait(HEARTBEAT_SECONDS):
            try:
                self._queue.beat(self._submission_id)
            except RedisError:
                logger.warning("Missed a heartbeat for submission %s", self._submission_id)

    def __enter__(self) -> None:
        self._queue.beat(self._submission_id)
        self._thread.start()

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self._done.set()
        self._thread.join()
        try:
            self._queue.stop_beating(self._submission_id)
        except RedisError:
            pass  # it expires by itself
