from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import models
from app.api import admin_contests, contests
from app.models import Problem, Submission, UserRole
from tests.conftest import auth_headers

START = datetime(2030, 1, 1, 12, tzinfo=UTC)
END = START + timedelta(hours=2)
CODE = {"language": "python", "code": "print(3)"}


@pytest.fixture
def clock(monkeypatch):
    """Set the time, in minutes from the contest start. Starts a day before."""

    def _set(minutes):
        now = START + timedelta(minutes=minutes)
        for module in (contests, admin_contests):
            monkeypatch.setattr(module, "current_time", lambda: now)

    _set(-24 * 60)
    return _set


@pytest.fixture
def admin(client, admin_headers):
    def _send(method, url, body=None):
        return client.request(method, f"/admin/contests{url}", json=body, headers=admin_headers)

    return _send


@pytest.fixture
def make_problem(db):
    def _make(slug, has_tests=True):
        problem = Problem(
            slug=slug, title=f"Title {slug}", statement="x", difficulty="easy",
            time_limit_ms=1000, memory_limit_mb=64, is_published=False,
        )
        db.add(problem)
        db.flush()
        if has_tests:
            db.add(
                models.TestCase(
                    problem_id=problem.id, input="", expected_output="3", is_sample=True
                )
            )
        db.commit()
        return problem.id

    return _make


def times(start=START, end=END):
    return {"starts_at": start.isoformat(), "ends_at": end.isoformat()}


@pytest.fixture
def contest(clock, admin, make_problem):
    """A published contest with problems A = alpha and B = beta. Returns its id."""
    contest_id = admin("POST", "", {"title": "Cup", **times()}).json()["id"]
    ids = [make_problem("alpha"), make_problem("beta")]
    assert admin("PUT", f"/{contest_id}/problems", {"problem_ids": ids}).status_code == 200
    assert admin("PATCH", f"/{contest_id}", {"is_published": True}).status_code == 200
    return contest_id


@pytest.fixture
def player(client, db, contest):
    """Create a user and return a function that sends requests about the contest as them."""

    def _player(name, join=True):
        headers = auth_headers(db, name, UserRole.USER)

        def send(method, path="", body=None):
            return client.request(method, f"/contests/{contest}{path}", json=body, headers=headers)

        if join:
            assert send("POST", "/join").status_code == 204
        return send

    return _player


def submit(send, slug="alpha"):
    return send("POST", f"/problems/{slug}/submissions", CODE)


def judge(db, response, verdict):
    submission = db.get(Submission, response.json()["id"])
    submission.status, submission.verdict = "done", verdict
    db.commit()


# --- What people can see, and when ---


def test_problems_stay_secret_until_the_start(client, clock, contest, player):
    ada, bob = player("ada"), player("bob", join=False)

    def visible(send):
        listed = send("GET").json()["problems"] is not None
        opened = send("GET", "/problems/alpha").status_code == 200
        assert listed == opened
        return listed

    def guest(method, path=""):
        return client.request(method, f"/contests/{contest}{path}")

    clock(-1)
    assert [visible(s) for s in (ada, bob, guest)] == [False, False, False]
    assert "alpha" not in ada("GET").text
    clock(0)
    assert [visible(s) for s in (ada, bob, guest)] == [True, False, False]
    clock(120)
    assert [visible(s) for s in (ada, bob, guest)] == [True, True, True]
    # Being in a contest doesn't publish a problem.
    assert client.get("/problems").json()["total"] == 0
    assert client.get("/problems/alpha").status_code == 404


def test_a_hidden_problem_and_a_missing_one_look_the_same(clock, player):
    ada = player("ada")
    clock(-1)
    existing, missing = ada("GET", "/problems/alpha"), ada("GET", "/problems/nope")
    assert (existing.status_code, existing.json()) == (missing.status_code, missing.json())


def test_drafts_are_hidden_from_users_and_closed_to_admins(client, admin, clock, admin_headers):
    contest_id = admin("POST", "", {"title": "Draft", **times()}).json()["id"]
    url = f"/contests/{contest_id}"
    assert client.get(url).status_code == 404
    assert client.get(f"{url}/standings").status_code == 404
    assert client.get("/contests").json()["total"] == 0
    assert client.get(url, headers=admin_headers).status_code == 200
    assert client.post(f"{url}/join", headers=admin_headers).status_code == 409


# --- Taking part ---


def test_joining(clock, client, contest, player):
    ada = player("ada")
    assert ada("POST", "/join").status_code == 204  # twice is fine
    assert (ada("GET").json()["joined"], ada("GET").json()["participants"]) == (True, 1)
    assert client.post(f"/contests/{contest}/join").status_code == 401
    clock(60)
    player("late")  # during the contest
    clock(120)
    assert player("too_late", join=False)("POST", "/join").status_code == 409


@pytest.mark.parametrize(("minute", "status"), [(-1, 409), (0, 202), (119.99, 202), (120, 409)])
def test_submitting_only_inside_the_window(clock, player, queue, minute, status):
    ada = player("ada")
    clock(minute)
    assert submit(ada).status_code == status
    assert (queue.claim(0.05) is not None) == (status == 202)


def test_submitting_needs_joining_and_a_problem_of_this_contest(clock, player, make_problem):
    make_problem("elsewhere")
    clock(10)
    assert submit(player("bob", join=False)).status_code == 403
    assert submit(player("ada"), "elsewhere").status_code == 404


def test_database_rejects_contest_submissions_by_outsiders(db, contest, user_headers):
    user_id = db.scalar(select(models.User.id).where(models.User.username == "regular"))
    problem = db.scalar(select(Problem).where(Problem.slug == "alpha"))
    db.add(
        Submission(
            user_id=user_id, problem=problem, contest_id=contest, language="python", code="x"
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


# --- Standings ---


def test_standings(clock, client, db, contest, player):
    ada, bob = player("ada"), player("bob")
    player("cyd")
    clock(10)
    judge(db, submit(ada), "accepted")
    judge(db, submit(bob), "wrong_answer")
    clock(15)
    judge(db, submit(bob), "accepted")
    clock(50)
    judge(db, submit(bob, "beta"), "accepted")
    pending = submit(ada, "beta")

    def standings():
        return client.get(f"/contests/{contest}/standings").json()

    body = standings()
    assert body["labels"] == ["A", "B"]
    assert [(r["rank"], r["username"], r["solved"], r["penalty"]) for r in body["rows"]] == [
        (1, "bob", 2, 15 + 20 + 50),
        (2, "ada", 1, 10),
        (3, "cyd", 0, 0),
    ]
    assert body["rows"][0]["cells"][0] == {"wrong_tries": 1, "solved_minute": 15, "pending": 0}
    assert body["rows"][1]["cells"][1]["pending"] == 1
    assert body["rows"][2]["cells"] == [None, None]
    assert "Title" not in str(body) and "alpha" not in str(body)

    # Sent in time, but judged after the end: it still counts, and only then is it final.
    clock(121)
    assert standings()["is_final"] is False
    judge(db, pending, "accepted")
    body = standings()
    assert body["is_final"] is True
    assert (body["rows"][0]["username"], body["rows"][0]["penalty"]) == ("ada", 60)


def test_practice_submissions_do_not_count(clock, client, db, contest, player, user_headers):
    player("ada")
    db.scalar(select(Problem).where(Problem.slug == "alpha")).is_published = True
    db.commit()
    clock(10)
    sent = client.post("/problems/alpha/submissions", json=CODE, headers=user_headers)
    judge(db, sent, "accepted")
    rows = client.get(f"/contests/{contest}/standings").json()["rows"]
    assert [(r["username"], r["solved"]) for r in rows] == [("ada", 0)]


# --- Managing contests ---


@pytest.mark.parametrize(
    "change",
    [
        {"ends_at": START.isoformat()},
        {"starts_at": "2030-01-01T12:00:00"},  # no time zone
        {"title": " "},
        {"is_published": True},
    ],
)
def test_invalid_contest_is_rejected(admin, change):
    assert admin("POST", "", {"title": "Cup", **times(), **change}).status_code == 422


def test_publishing_needs_problems_and_problems_need_tests(clock, admin, make_problem):
    url = f"/{admin('POST', '', {'title': 'Cup', **times()}).json()['id']}"
    good, untested = make_problem("good"), make_problem("untested", has_tests=False)
    assert admin("PATCH", url, {"is_published": True}).status_code == 409
    assert admin("PUT", f"{url}/problems", {"problem_ids": [untested]}).status_code == 409
    assert admin("PUT", f"{url}/problems", {"problem_ids": [good, good]}).status_code == 422
    assert admin("PUT", f"{url}/problems", {"problem_ids": [good, 999999]}).status_code == 422
    assert admin("PUT", f"{url}/problems", {"problem_ids": []}).status_code == 422
    assert admin("PUT", f"{url}/problems", {"problem_ids": [good]}).status_code == 200
    assert admin("PATCH", url, {"is_published": True}).status_code == 200


def test_problems_can_be_reordered_before_the_start(contest, admin):
    ids = [p["id"] for p in admin("GET", f"/{contest}").json()["problems"]]
    body = admin("PUT", f"/{contest}/problems", {"problem_ids": ids[::-1]}).json()
    assert [(p["label"], p["title"]) for p in body["problems"]] == [
        ("A", "Title beta"), ("B", "Title alpha"),
    ]  # fmt: skip


def test_after_the_start_only_harmless_changes_are_allowed(clock, contest, admin):
    url = f"/{contest}"
    ids = [p["id"] for p in admin("GET", url).json()["problems"]]
    later = (END + timedelta(minutes=10)).isoformat()
    clock(60)
    assert admin("PUT", f"{url}/problems", {"problem_ids": ids[:1]}).status_code == 409
    assert admin("PATCH", url, {"starts_at": later}).status_code == 409
    assert admin("PATCH", url, {"is_published": False}).status_code == 409
    early = (START + timedelta(minutes=30)).isoformat()
    assert admin("PATCH", url, {"ends_at": early}).status_code == 409
    assert admin("PATCH", url, {"title": "Big Cup", "ends_at": later}).status_code == 200
    # Sending unchanged values back is fine.
    assert admin("PATCH", url, {"starts_at": START.isoformat()}).status_code == 200
    clock(200)
    assert admin("PATCH", url, {"ends_at": (END + timedelta(days=1)).isoformat()}).status_code == 409
    assert admin("PATCH", url, {"description": "Thanks!"}).status_code == 200


def test_things_a_contest_depends_on_cannot_be_deleted(
    clock, client, db, contest, admin, player, admin_headers
):
    problem_id = admin("GET", f"/{contest}").json()["problems"][0]["id"]
    test_id = db.scalar(
        select(models.TestCase.id).where(models.TestCase.problem_id == problem_id)
    )
    for url in (
        f"/admin/problems/{problem_id}",
        f"/admin/problems/{problem_id}/test-cases/{test_id}",
    ):
        assert client.delete(url, headers=admin_headers).status_code == 409
    clock(10)
    submit(player("ada"))
    assert admin("DELETE", f"/{contest}").status_code == 409


def test_contest_without_submissions_can_be_deleted(contest, admin, player):
    player("ada")
    assert admin("DELETE", f"/{contest}").status_code == 204
    assert admin("GET", f"/{contest}").status_code == 404
