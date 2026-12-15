import threading

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app import models, worker
from app.config import get_settings
from app.judge.judge import CompileError, try_out
from app.models import Language, Problem, Submission, UserRole
from app.runs import RunJob, RunResult
from tests.conftest import auth_headers

CODE = {"language": "python", "code": "print(3)"}


@pytest.fixture
def problem(db):
    problem = Problem(
        slug="sum", title="Sum", statement="x", difficulty="easy", time_limit_ms=1000,
        memory_limit_mb=64, is_published=True,
    )  # fmt: skip
    db.add(problem)
    db.flush()
    for text, is_sample in (("1 2", True), ("SECRET", False), ("4 5", True)):
        db.add(
            models.TestCase(
                problem_id=problem.id, input=text, expected_output="3", is_sample=is_sample
            )
        )
    db.commit()
    return problem


@pytest.fixture
def start(client, user_headers):
    def _start(headers=user_headers, slug="sum", **changes):
        return client.post(f"/problems/{slug}/runs", json={**CODE, **changes}, headers=headers)

    return _start


def test_running_samples_never_includes_hidden_tests(start, problem, run_store, db):
    response = start()
    assert response.status_code == 202
    run_id, job = run_store.claim(0.05)
    assert run_id == response.json()["id"]
    assert (job.inputs, job.expected) == (["1 2", "4 5"], ["3", "3"])
    assert db.query(Submission).count() == 0  # a run is not a submission


def test_running_own_input(start, problem, run_store):
    start(input="7 8\r\n")
    _, job = run_store.claim(0.05)
    assert (job.inputs, job.expected) == (["7 8\n"], None)


def test_result_is_for_its_owner_only(client, db, start, problem, run_store, user_headers):
    run_id = start().json()["id"]
    url = f"/runs/{run_id}"
    assert client.get(url, headers=user_headers).json() == {"id": run_id, "result": None}
    run_store.finish(run_id, RunResult(compile_error="oops"))
    assert client.get(url, headers=user_headers).json()["result"]["compile_error"] == "oops"
    assert client.get(url, headers=auth_headers(db, "eve", UserRole.USER)).status_code == 404
    assert client.get(url).status_code == 401
    assert client.get("/runs/nope", headers=user_headers).status_code == 404


def test_refused_runs(client, db, start, problem, run_store, monkeypatch):
    assert client.post("/problems/sum/runs", json=CODE).status_code == 401
    assert start(slug="nope").status_code == 404
    assert start(input="x" * 20_001).status_code == 422
    problem.is_published = False
    db.commit()
    assert start().status_code == 404
    problem.is_published = True
    db.query(models.TestCase).delete()
    db.commit()
    assert start().status_code == 409  # no samples to run

    def broken(job):
        raise RedisConnectionError("down")

    monkeypatch.setattr(run_store, "add", broken)
    assert start(input="1").status_code == 503


def test_runs_are_limited(start, problem, monkeypatch):
    from app import rate_limit

    monkeypatch.setattr(rate_limit.time, "time", lambda: 6_000_000)
    limit = get_settings().runs_per_minute
    assert [start().status_code for _ in range(limit + 1)] == [202] * limit + [429]


def test_everything_about_a_run_expires(start, problem, run_store):
    run_store.finish(start().json()["id"], RunResult())
    redis = run_store._redis
    for key in redis.keys("test-run:job:*") + redis.keys("test-run:result:*"):
        assert 0 < redis.ttl(key) <= 600


# --- The worker's side ---


def job(**changes):
    fields = {
        "user_id": 1, "language": "python", "code": "print(sum(map(int, input().split())))",
        "time_limit_ms": 1000, "memory_limit_mb": 64, "inputs": ["1 2", "4 5"],
        "expected": ["3", "8"],
    }  # fmt: skip
    return RunJob(**{**fields, **changes})


def test_all_samples_are_run_even_after_a_failure():
    result = worker.do_trial_run(job(inputs=["x", "1 2", "4 5"], expected=["3", "3", "8"]))
    assert [case.verdict for case in result.cases] == ["runtime_error", "accepted", "wrong_answer"]
    assert "ValueError" in result.cases[0].error
    assert (result.cases[2].output, result.cases[2].expected) == ("9\n", "8")


def test_own_input_has_no_right_answer():
    result = worker.do_trial_run(job(inputs=["20 22"], expected=None))
    [case] = result.cases
    assert (case.output, case.expected, case.verdict) == ("42\n", None, "accepted")


def test_compile_errors_and_long_output():
    assert "SyntaxError" in worker.do_trial_run(job(code="def (")).compile_error
    result = worker.do_trial_run(job(code="print('x' * 50_000)", inputs=[""], expected=None))
    assert len(result.cases[0].output) < 11_000


def test_judge_failure_is_not_blamed_on_the_user(monkeypatch):
    def broken(*args):
        raise RuntimeError("docker is down")

    monkeypatch.setattr(worker, "try_out", broken)
    assert worker.do_trial_run(job()) == RunResult(failed=True)


def test_try_out_raises_for_code_that_does_not_compile():
    with pytest.raises(CompileError):
        try_out("int main() {", Language.CPP, 1000, 64, [""], None)


def test_worker_thread_answers_and_stops(run_store, monkeypatch):
    stopping = threading.Event()

    def fake(received):
        stopping.set()
        return RunResult(compile_error=received.code)

    monkeypatch.setattr(worker, "do_trial_run", fake)
    run_id = run_store.add(job(code="hello"))
    worker.serve_trial_runs(stopping, run_store)
    assert run_store.get_result(run_id).compile_error == "hello"
