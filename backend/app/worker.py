"""The judging worker: takes jobs from the queue, judges them, saves the verdicts.

Run with: uv run python -m app.worker. Start several to judge in parallel.
"""

import logging
import signal
from collections.abc import Iterator

from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import select, update

from app.config import get_settings
from app.db import new_session
from app.job_queue import JobQueue
from app.judge.judge import JudgeTest, Outcome, judge
from app.models import Language, Problem, Submission, SubmissionStatus, TestCase, Verdict

logger = logging.getLogger("worker")
CLAIM_WAIT_SECONDS = 2


def load_tests(test_ids: list[int]) -> Iterator[JudgeTest]:
    """One at a time: together, a problem's tests could be too big to hold in memory."""
    for test_id in test_ids:
        with new_session() as db:
            test = db.get_one(TestCase, test_id)
        yield JudgeTest(test.input, test.expected_output, test.is_sample)


def judge_submission(submission_id: int) -> Outcome | None:
    """Judge and save. Returns None if there was nothing to do."""
    # The session is closed before judging, so no database connection is held for seconds.
    with new_session() as db:
        submission = db.get(Submission, submission_id)
        if submission is None or submission.status == SubmissionStatus.DONE:
            return None  # removed, or a duplicate job: both are expected with this queue
        problem = db.get_one(Problem, submission.problem_id)
        # Samples first, so a failure is usually on a test the user can see.
        test_ids = list(
            db.scalars(
                select(TestCase.id)
                .where(TestCase.problem_id == problem.id)
                .order_by(TestCase.is_sample.desc(), TestCase.id)
            )
        )
        submission.status = SubmissionStatus.RUNNING
        db.commit()

    try:
        if not test_ids:
            raise RuntimeError("the problem has no test cases")
        outcome = judge(
            submission.code,
            Language(submission.language),
            problem.time_limit_ms,
            problem.memory_limit_mb,
            load_tests(test_ids),
            len(test_ids),
        )
    except Exception:
        # Whatever broke is ours, not the user's. Log the details and say only that much.
        logger.exception("Could not judge submission %s", submission_id)
        outcome = Outcome(Verdict.INTERNAL_ERROR)
    save(submission_id, outcome)
    return outcome


def save(submission_id: int, outcome: Outcome) -> None:
    # Postgres text can't contain NUL, and the message comes from the user's program.
    message = outcome.message.replace("\x00", "") if outcome.message else None
    with new_session() as db:
        db.execute(
            update(Submission)
            .where(Submission.id == submission_id)
            .values(
                status=SubmissionStatus.DONE,
                verdict=outcome.verdict,
                runtime_ms=outcome.runtime_ms,
                memory_kb=outcome.memory_kb,
                failed_test=outcome.failed_test,
                message=message,
            )
        )
        db.commit()


class Worker:
    def __init__(self, queue: JobQueue) -> None:
        self._queue = queue
        self._stopping = False

    def stop(self, *_: object) -> None:
        """Finish the current submission, then exit."""
        logger.info("Stopping after the current submission")
        self._stopping = True

    def run(self) -> None:
        logger.info("Waiting for submissions")
        while not self._stopping:
            submission_id = self._queue.claim(CLAIM_WAIT_SECONDS)
            if submission_id is None:
                continue
            outcome = judge_submission(submission_id)
            self._queue.finish(submission_id)
            logger.info(
                "Submission %s: %s", submission_id, outcome.verdict if outcome else "skipped"
            )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
    # No socket timeout here: waiting for a job is this client's normal state.
    worker = Worker(JobQueue(Redis.from_url(get_settings().redis_url, socket_timeout=None)))
    signal.signal(signal.SIGINT, worker.stop)
    signal.signal(signal.SIGTERM, worker.stop)
    try:
        worker.run()
    except RedisError as error:
        raise SystemExit(f"Lost the connection to Redis: {error}") from error


if __name__ == "__main__":
    main()
