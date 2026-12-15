"""The judging worker: takes jobs from the queue, judges them, saves the verdicts.

Run with: uv run python -m app.worker. Start several to judge in parallel.
"""

import logging
import signal
import threading
from collections.abc import Iterator
from enum import Enum, auto

from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.db import new_session
from app.job_queue import JobQueue
from app.judge.judge import CompileError, JudgeTest, Outcome, judge, try_out
from app.judge.sandbox import docker_is_up
from app.models import Language, Problem, Submission, SubmissionStatus, TestCase, Verdict
from app.recovery import Heartbeat, sweep_until
from app.runs import RunCase, RunJob, RunResult, RunStore

logger = logging.getLogger("worker")

CLAIM_WAIT_SECONDS = 2
RETRY_SECONDS = 3
# One bad submission could crash every worker that touches it. This stops it from going round
# forever.
MAX_ATTEMPTS = 3


class Result(Enum):
    JUDGED = auto()
    SKIPPED = auto()  # nothing to do
    RETRY = auto()  # our fault, and worth another try


def load_tests(test_ids: list[int]) -> Iterator[JudgeTest]:
    """One at a time: together, a problem's tests could be too big to hold in memory."""
    for test_id in test_ids:
        with new_session() as db:
            test = db.get_one(TestCase, test_id)
        yield JudgeTest(test.input, test.expected_output, test.is_sample)


def judge_submission(submission_id: int) -> Result:
    # The session is closed before judging, so no database connection is held for seconds.
    with new_session() as db:
        submission = db.get(Submission, submission_id)
        if submission is None or submission.status == SubmissionStatus.DONE:
            return Result.SKIPPED  # removed, or a duplicate job: both are expected
        if submission.attempts >= MAX_ATTEMPTS:
            # Every earlier try ended without a verdict, so whole workers must have died.
            logger.error("Giving up on submission %s", submission_id)
            save(submission_id, Outcome(Verdict.INTERNAL_ERROR))
            return Result.JUDGED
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
        # Counted before judging: a worker that dies can't count afterwards.
        submission.attempts += 1
        last_try = submission.attempts >= MAX_ATTEMPTS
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
        if not last_try:
            return Result.RETRY
        outcome = Outcome(Verdict.INTERNAL_ERROR)
    save(submission_id, outcome)
    logger.info("Submission %s: %s", submission_id, outcome.verdict)
    return Result.JUDGED


def save(submission_id: int, outcome: Outcome) -> None:
    # Postgres text can't contain NUL, and the message comes from the user's program.
    message = outcome.message.replace("\x00", "") if outcome.message else None
    with new_session() as db:
        db.execute(
            update(Submission)
            # If two workers judged it after all, the first verdict stays.
            .where(Submission.id == submission_id, Submission.status != SubmissionStatus.DONE)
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
        self.stopping = threading.Event()

    def stop(self, *_: object) -> None:
        """Finish the current submission, then exit."""
        logger.info("Stopping after the current submission")
        self.stopping.set()

    def run(self) -> None:
        logger.info("Waiting for submissions")
        while not self.stopping.is_set():
            try:
                self._work_once()
            except (RedisError, SQLAlchemyError) as error:
                # Keep running and try again: Redis or Postgres may just be restarting. A job
                # we were on has no heartbeat now, so the sweeper will put it back.
                logger.warning("Lost a connection, trying again: %s", error)
                self.stopping.wait(RETRY_SECONDS)

    def _work_once(self) -> None:
        submission_id = self._queue.claim(CLAIM_WAIT_SECONDS)
        if submission_id is None:
            return
        with Heartbeat(self._queue, submission_id):
            result = judge_submission(submission_id)
            if result is Result.RETRY:
                self._queue.put_back(submission_id)
            else:
                self._queue.finish(submission_id)
        if result is Result.RETRY:
            self._wait_for_docker()

    def _wait_for_docker(self) -> None:
        """Docker is the usual reason for a failure. Taking more jobs while it is down would
        only use up their attempts."""
        while not self.stopping.wait(RETRY_SECONDS) and not docker_is_up():
            logger.warning("Docker isn't responding; waiting for it")


MAX_SHOWN_CHARS = 10_000


def shorten(text: str) -> str:
    return text if len(text) <= MAX_SHOWN_CHARS else text[:MAX_SHOWN_CHARS] + "\n… (shortened)"


def do_trial_run(job: RunJob) -> RunResult:
    try:
        results = try_out(
            job.code, job.language, job.time_limit_ms, job.memory_limit_mb, job.inputs,
            job.expected,
        )  # fmt: skip
    except CompileError as error:
        return RunResult(compile_error=str(error))
    except Exception:
        logger.exception("Trial run failed")
        return RunResult(failed=True)
    return RunResult(
        cases=[
            RunCase(
                input=shorten(text),
                output=shorten(run.stdout.decode(errors="replace")),
                expected=shorten(job.expected[index]) if job.expected else None,
                verdict=verdict,
                error="The program printed too much output"
                if run.too_much_output
                else shorten(run.stderr),
                runtime_ms=run.cpu_ms,
                memory_kb=run.memory_kb,
            )
            for index, (text, (run, verdict)) in enumerate(zip(job.inputs, results, strict=True))
        ]
    )


def serve_trial_runs(stopping: threading.Event, store: RunStore) -> None:
    """Runs in its own thread next to the judging, so a quick try never waits behind it."""
    while not stopping.is_set():
        try:
            claimed = store.claim(CLAIM_WAIT_SECONDS)
            if claimed:
                run_id, job = claimed
                store.finish(run_id, do_trial_run(job))
        except RedisError as error:
            logger.warning("Trial runs lost the connection, trying again: %s", error)
            stopping.wait(RETRY_SECONDS)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
    # No socket timeout here: waiting for a job is this client's normal state.
    redis = Redis.from_url(get_settings().redis_url, socket_timeout=None)
    queue = JobQueue(redis)
    worker = Worker(queue)
    signal.signal(signal.SIGINT, worker.stop)
    signal.signal(signal.SIGTERM, worker.stop)
    threading.Thread(target=sweep_until, args=(worker.stopping, queue), daemon=True).start()
    trial_runs = threading.Thread(target=serve_trial_runs, args=(worker.stopping, RunStore(redis)))
    trial_runs.start()
    worker.run()
    trial_runs.join()


if __name__ == "__main__":
    main()
