import pytest
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app import models
from app.models import Problem, Submission, UserRole
from tests.conftest import auth_headers

CODE = {"language": "python", "code": "print(3)"}


@pytest.fixture
def make_problem(db):
    def _make(slug="sum", is_published=True):
        problem = Problem(
            slug=slug, title=slug.title(), statement="x", difficulty="easy",
            time_limit_ms=2000, memory_limit_mb=256, is_published=is_published,
        )
        db.add(problem)
        db.commit()
        return problem

    return _make


@pytest.fixture
def problem(make_problem):
    return make_problem()


@pytest.fixture
def submit(client, user_headers):
    def _submit(slug="sum", headers=user_headers, **changes):
        url = f"/problems/{slug}/submissions"
        return client.post(url, json={**CODE, **changes}, headers=headers)

    return _submit


def count(db):
    return db.scalar(select(func.count()).select_from(Submission))


def test_submit_saves_and_queues(submit, problem, queue):
    response = submit()
    assert response.status_code == 202
    body = response.json()
    assert (body["status"], body["verdict"], body["code"]) == ("queued", None, "print(3)")
    assert body["problem"]["slug"] == "sum"
    assert queue.claim(0.05) == body["id"]


def test_submitting_needs_a_login(client, problem):
    assert client.post("/problems/sum/submissions", json=CODE).status_code == 401
    assert client.get("/submissions").status_code == 401
    assert client.get("/submissions/1").status_code == 401


def test_cannot_submit_to_draft_or_unknown_problem(submit, make_problem, db):
    make_problem("draft", is_published=False)
    assert submit("draft").status_code == 404
    assert submit("nope").status_code == 404
    assert count(db) == 0


@pytest.mark.parametrize(
    "change",
    [
        {"language": "cobol"},
        {"code": ""},
        {"code": " \n"},
        {"code": "x" * 65_537},
        {"code": "\x00"},
        {"status": "done"},
    ],
)
def test_invalid_submission_is_rejected_and_not_queued(submit, problem, queue, change):
    assert submit(**change).status_code == 422
    assert queue.claim(0.05) is None


def test_redis_down_gives_503_and_leaves_nothing_behind(submit, problem, queue, db, monkeypatch):
    def broken(submission_id):
        raise RedisConnectionError("down")

    monkeypatch.setattr(queue, "enqueue", broken)
    assert submit().status_code == 503
    assert count(db) == 0


def test_only_the_owner_and_admins_can_see_a_submission(
    client, db, submit, problem, user_headers, admin_headers
):
    url = f"/submissions/{submit().json()['id']}"
    stranger = auth_headers(db, "stranger", UserRole.USER)
    assert client.get(url, headers=user_headers).json()["code"] == "print(3)"
    assert client.get(url, headers=admin_headers).status_code == 200
    assert client.get(url, headers=stranger).status_code == 404
    assert client.get("/submissions", headers=stranger).json()["total"] == 0


def test_history_is_newest_first_and_can_be_filtered(client, submit, make_problem, user_headers):
    make_problem("sum")
    make_problem("graph")
    ids = [submit(slug).json()["id"] for slug in ("sum", "graph", "sum")]

    def history(**params):
        return client.get("/submissions", params=params, headers=user_headers).json()

    assert [s["id"] for s in history()["items"]] == ids[::-1]
    assert [s["id"] for s in history(problem="sum")["items"]] == [ids[2], ids[0]]
    assert (history(limit=1)["total"], len(history(limit=1)["items"])) == (3, 1)
    assert "code" not in history()["items"][0]


def test_problem_with_submissions_cannot_be_deleted(client, submit, problem, admin_headers, db):
    db.add(models.TestCase(problem_id=problem.id, input="", expected_output="3", is_sample=False))
    db.commit()
    submit()
    url = f"/admin/problems/{problem.id}"
    assert client.delete(url, headers=admin_headers).status_code == 409
    assert client.get(url, headers=admin_headers).status_code == 200
    assert count(db) == 1


@pytest.mark.parametrize(
    ("status", "verdict"), [("done", None), ("queued", "accepted"), ("done", "great")]
)
def test_database_rejects_impossible_states(db, submit, problem, status, verdict):
    submission = db.get(Submission, submit().json()["id"])
    submission.status, submission.verdict = status, verdict
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
