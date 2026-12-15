"""The worker's own logic, with the judge replaced by a stand-in."""

from contextlib import nullcontext

import pytest
from redis.exceptions import RedisError

from app import models, worker
from app.judge.judge import Outcome
from app.models import Problem, Submission, User, Verdict
from app.worker import Result


@pytest.fixture(autouse=True)
def use_test_database(db, monkeypatch):
    monkeypatch.setattr(worker, "new_session", lambda: nullcontext(db))


@pytest.fixture
def submission(db):
    user = User(username="ada", email="ada@example.com", password_hash="x")
    problem = Problem(
        slug="sum", title="Sum", statement="x", difficulty="easy", time_limit_ms=1000,
        memory_limit_mb=64, is_published=True,
    )
    db.add_all([user, problem])
    db.flush()
    for text, is_sample in (("hidden", False), ("sample", True)):
        db.add(
            models.TestCase(
                problem_id=problem.id, input=text, expected_output="1", is_sample=is_sample
            )
        )
    submission = Submission(user_id=user.id, problem=problem, language="python", code="x")
    db.add(submission)
    db.commit()
    return submission


@pytest.fixture
def fake_judge(monkeypatch):
    """Replace the judge. Returns the list of test inputs each call received."""

    def _fake(result):
        calls = []

        def judge(code, language, time_ms, memory_mb, tests, count):
            calls.append([t.input for t in tests])
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(worker, "judge", judge)
        return calls

    return _fake


def test_saves_the_outcome_and_runs_samples_first(db, submission, fake_judge):
    calls = fake_judge(Outcome(Verdict.WRONG_ANSWER, 12, 3400, 2, "bad\x00text"))
    worker.judge_submission(submission.id)
    db.refresh(submission)
    assert calls == [["sample", "hidden"]]
    assert (submission.status, submission.verdict) == ("done", "wrong_answer")
    assert (submission.runtime_ms, submission.memory_kb, submission.failed_test) == (12, 3400, 2)
    assert submission.message == "badtext"


def test_judge_failure_is_retried_and_never_blamed_on_the_user(db, submission, fake_judge):
    calls = fake_judge(RuntimeError("docker is down"))
    assert worker.judge_submission(submission.id) is Result.RETRY
    assert worker.judge_submission(submission.id) is Result.RETRY
    db.refresh(submission)
    assert (submission.verdict, submission.attempts) == (None, 2)
    assert worker.judge_submission(submission.id) is Result.JUDGED
    db.refresh(submission)
    assert submission.verdict == "internal_error"
    assert submission.message is None  # details go to the log only
    assert len(calls) == worker.MAX_ATTEMPTS


def test_a_failure_followed_by_success_gives_the_real_verdict(db, submission, fake_judge):
    fake_judge(RuntimeError("hiccup"))
    worker.judge_submission(submission.id)
    fake_judge(Outcome(Verdict.ACCEPTED))
    assert worker.judge_submission(submission.id) is Result.JUDGED
    db.refresh(submission)
    assert submission.verdict == "accepted"


def test_a_submission_that_keeps_killing_workers_is_given_up(db, submission, fake_judge):
    calls = fake_judge(Outcome(Verdict.ACCEPTED))
    submission.status, submission.attempts = "running", worker.MAX_ATTEMPTS
    db.commit()
    assert worker.judge_submission(submission.id) is Result.JUDGED
    db.refresh(submission)
    assert (submission.verdict, calls) == ("internal_error", [])


def test_the_first_verdict_stays(db, submission):
    worker.save(submission.id, Outcome(Verdict.ACCEPTED))
    worker.save(submission.id, Outcome(Verdict.INTERNAL_ERROR))
    db.refresh(submission)
    assert submission.verdict == "accepted"


def test_duplicate_and_unknown_jobs_are_skipped(submission, fake_judge):
    calls = fake_judge(Outcome(Verdict.ACCEPTED))
    assert worker.judge_submission(submission.id) is Result.JUDGED
    assert worker.judge_submission(submission.id) is Result.SKIPPED
    assert worker.judge_submission(999_999) is Result.SKIPPED
    assert len(calls) == 1


def test_worker_empties_the_queue_and_stops_after_the_current_job(queue, monkeypatch):
    w = worker.Worker(queue)
    seen = []

    def judge_submission(submission_id):
        seen.append(submission_id)
        if submission_id == 2:
            w.stop()
        return Result.JUDGED

    monkeypatch.setattr(worker, "judge_submission", judge_submission)
    for job in (1, 2, 3):
        queue.enqueue(job)
    w.run()
    assert seen == [1, 2]
    assert queue.claim(0.05) == 3  # left for the next worker


def test_failed_jobs_go_to_the_back_and_the_worker_waits_for_docker(queue, monkeypatch):
    w = worker.Worker(queue)
    seen, docker_answers = [], iter([False, False, True])

    def judge_submission(submission_id):
        seen.append(submission_id)
        if seen == [1]:
            return Result.RETRY
        if submission_id == 1:
            w.stop()
        return Result.JUDGED

    monkeypatch.setattr(worker, "judge_submission", judge_submission)
    monkeypatch.setattr(worker, "docker_is_up", lambda: next(docker_answers))
    monkeypatch.setattr(worker, "RETRY_SECONDS", 0.01)
    queue.enqueue(1)
    queue.enqueue(2)
    w.run()
    assert seen == [1, 2, 1]
    assert next(docker_answers, "all used") == "all used"
    assert queue.all_jobs() == set()


def test_worker_survives_lost_connections(queue, monkeypatch):
    w = worker.Worker(queue)
    claims = iter([RedisError("restarting"), RedisError("restarting"), None])

    def claim(timeout):
        answer = next(claims)
        if answer is None:
            w.stop()
            return None
        raise answer

    monkeypatch.setattr(queue, "claim", claim)
    monkeypatch.setattr(worker, "RETRY_SECONDS", 0.01)
    w.run()  # returns normally instead of crashing
