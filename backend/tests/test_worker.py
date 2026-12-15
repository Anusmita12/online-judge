"""The worker's own logic, with the judge replaced by a stand-in."""

from contextlib import nullcontext

import pytest

from app import models, worker
from app.judge.judge import Outcome
from app.models import Problem, Submission, User, Verdict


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


def test_judge_failure_is_not_blamed_on_the_user(db, submission, fake_judge):
    fake_judge(RuntimeError("docker is down"))
    worker.judge_submission(submission.id)
    db.refresh(submission)
    assert submission.verdict == "internal_error"
    assert submission.message is None  # details go to the log only


def test_duplicate_and_unknown_jobs_are_skipped(submission, fake_judge):
    calls = fake_judge(Outcome(Verdict.ACCEPTED))
    assert worker.judge_submission(submission.id) is not None
    assert worker.judge_submission(submission.id) is None
    assert worker.judge_submission(999_999) is None
    assert len(calls) == 1


def test_worker_empties_the_queue_and_stops_after_the_current_job(queue, monkeypatch):
    w = worker.Worker(queue)
    seen = []

    def judge_submission(submission_id):
        seen.append(submission_id)
        if submission_id == 2:
            w.stop()

    monkeypatch.setattr(worker, "judge_submission", judge_submission)
    for job in (1, 2, 3):
        queue.enqueue(job)
    w.run()
    assert seen == [1, 2]
    assert queue.claim(0.05) == 3  # left for the next worker
