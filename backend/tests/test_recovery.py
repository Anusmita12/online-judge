from contextlib import nullcontext
from datetime import UTC, datetime, timedelta

import pytest

from app import job_queue, recovery
from app.models import Problem, Submission, User
from app.recovery import Heartbeat, sweep


@pytest.fixture(autouse=True)
def use_test_database(db, monkeypatch):
    monkeypatch.setattr(recovery, "new_session", lambda: nullcontext(db))


@pytest.fixture
def make_submission(db):
    user = User(username="ada", email="ada@example.com", password_hash="x")
    problem = Problem(
        slug="sum", title="Sum", statement="x", difficulty="easy", time_limit_ms=1000,
        memory_limit_mb=64,
    )
    db.add_all([user, problem])
    db.flush()

    def _make(minutes_old, **fields):
        created = datetime.now(UTC) - timedelta(minutes=minutes_old)
        submission = Submission(
            user_id=user.id, problem=problem, language="python", code="x", created_at=created,
            **fields,
        )
        db.add(submission)
        db.commit()
        return submission.id

    return _make


def test_job_of_a_dead_worker_is_put_back_once(queue):
    queue.enqueue(1)
    queue.claim(0.05)  # ...and the worker dies: no heartbeat
    assert sweep(queue, confirm_seconds=0) == {1}
    assert sweep(queue, confirm_seconds=0) == set()
    assert queue.claim(0.05) == 1
    assert queue.claim(0.05) is None


def test_job_with_a_heartbeat_is_left_alone(queue):
    queue.enqueue(1)
    queue.claim(0.05)
    with Heartbeat(queue, 1):
        assert sweep(queue, confirm_seconds=0) == set()
    assert queue.abandoned() == {1}  # the heartbeat ends with the block


def test_job_claimed_a_moment_ago_is_left_alone(queue, monkeypatch):
    queue.enqueue(1)
    queue.claim(0.05)
    # The worker sends its first heartbeat while the sweeper is double-checking.
    monkeypatch.setattr(recovery.time, "sleep", lambda seconds: queue.beat(1))
    assert sweep(queue) == set()


def test_heartbeat_is_renewed(queue, monkeypatch):
    monkeypatch.setattr(recovery, "HEARTBEAT_SECONDS", 0.01)
    beats = []
    monkeypatch.setattr(queue, "beat", beats.append)
    with Heartbeat(queue, 7):
        recovery.time.sleep(0.2)
    assert len(beats) > 3


def test_heartbeat_outlives_a_few_missed_beats():
    assert job_queue.HEARTBEAT_EXPIRES_SECONDS >= 3 * job_queue.HEARTBEAT_SECONDS


def test_submissions_missing_from_redis_are_queued_again(queue, make_submission):
    lost = make_submission(5)
    interrupted = make_submission(5, status="running")
    make_submission(0)  # the API may still be about to queue this one
    make_submission(5, status="done", verdict="accepted")
    waiting = make_submission(5)
    queue.enqueue(waiting)
    assert sweep(queue) == {lost, interrupted}
    assert sweep(queue) == set()
    assert queue.all_jobs() == {waiting, lost, interrupted}


def test_putting_back_a_finished_job_does_nothing(queue):
    queue.enqueue(1)
    queue.claim(0.05)
    queue.finish(1)
    assert queue.put_back(1) is False
    assert queue.all_jobs() == set()


def test_only_one_worker_sweeps_per_period(queue):
    assert [queue.may_sweep(60) for _ in range(3)] == [True, False, False]
