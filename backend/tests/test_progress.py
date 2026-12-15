"""Tags, solved marks, acceptance counts and profiles."""

from datetime import UTC, datetime, timedelta

import pytest

from app.models import Contest, ContestParticipant, ContestProblem, Problem, Submission, User
from app.models import UserRole
from tests.conftest import auth_headers

NOW = datetime(2026, 5, 1, tzinfo=UTC)


@pytest.fixture
def problems(db):
    """sum and max are easy, graph is hard, and secret isn't published."""
    made = {}
    for slug, difficulty, tags, published in (
        ("sum", "easy", ["maths"], True),
        ("max", "easy", ["arrays", "maths"], True),
        ("graph", "hard", ["graphs"], True),
        ("secret", "hard", ["hidden tag"], False),
    ):
        made[slug] = Problem(
            slug=slug, title=slug.title(), statement="x", difficulty=difficulty, tags=tags,
            time_limit_ms=1000, memory_limit_mb=64, is_published=published,
        )  # fmt: skip
    db.add_all(made.values())
    db.commit()
    return made


@pytest.fixture
def ada(db):
    headers = auth_headers(db, "Ada", UserRole.USER)
    return db.query(User).filter_by(username="Ada").one(), headers


@pytest.fixture
def bob(db):
    headers = auth_headers(db, "bob", UserRole.USER)
    return db.query(User).filter_by(username="bob").one(), headers


@pytest.fixture
def submitted(db, problems):
    def _submitted(person, slug, verdict, day=0):
        db.add(
            Submission(
                user_id=person[0].id, problem=problems[slug], language="python", code="x",
                status="done" if verdict else "queued", verdict=verdict,
                created_at=NOW + timedelta(days=day),
            )
        )  # fmt: skip
        db.commit()

    return _submitted


def listing(client, headers=None, **params):
    return {p["slug"]: p for p in client.get("/problems", params=params, headers=headers).json()["items"]}


def test_progress_is_personal_and_acceptance_counts_everyone(client, submitted, ada, bob):
    submitted(ada, "sum", "wrong_answer")
    submitted(ada, "sum", "accepted")
    submitted(ada, "max", "wrong_answer")
    submitted(bob, "sum", "wrong_answer")
    submitted(bob, "max", None)  # still waiting: tried, but not counted as judged

    def progress(headers):
        return {slug: p["progress"] for slug, p in listing(client, headers).items()}

    assert progress(ada[1]) == {"sum": "solved", "max": "tried", "graph": None}
    assert progress(bob[1]) == {"sum": "tried", "max": "tried", "graph": None}
    assert progress(None) == {"sum": None, "max": None, "graph": None}
    counts = {slug: (p["accepted"], p["submissions"]) for slug, p in listing(client).items()}
    assert counts == {"sum": (1, 3), "max": (0, 1), "graph": (0, 0)}


def test_filter_by_tag_and_progress(client, submitted, ada):
    submitted(ada, "sum", "accepted")
    submitted(ada, "max", "wrong_answer")
    assert list(listing(client, tag="maths")) == ["sum", "max"]
    assert list(listing(client, tag="nope")) == []
    assert list(listing(client, ada[1], solved=True)) == ["sum"]
    assert list(listing(client, ada[1], solved=False)) == ["max", "graph"]
    assert list(listing(client, ada[1], solved=False, tag="maths")) == ["max"]
    assert len(listing(client, solved=True)) == 3  # a guest has no progress to filter by


def test_tags_of_unpublished_problems_stay_secret(client, problems):
    assert client.get("/problems/tags/all").json() == ["arrays", "graphs", "maths"]


def test_tags_are_not_shown_in_a_contest(client, db, problems, ada):
    contest = Contest(
        title="Cup", description="", is_published=True,
        starts_at=datetime.now(UTC) - timedelta(hours=1),
        ends_at=datetime.now(UTC) + timedelta(hours=1),
    )  # fmt: skip
    db.add(contest)
    db.flush()
    db.add(ContestProblem(contest_id=contest.id, problem_id=problems["sum"].id, position=0))
    db.add(ContestParticipant(contest_id=contest.id, user_id=ada[0].id))
    db.commit()
    url = f"/contests/{contest.id}"
    assert client.get(f"{url}/problems/sum", headers=ada[1]).json()["tags"] == []
    assert "maths" not in client.get(url, headers=ada[1]).text


def test_profile(client, submitted, ada, bob):
    submitted(ada, "sum", "accepted", day=1)
    submitted(ada, "sum", "accepted", day=5)  # solving it again doesn't move the date
    submitted(ada, "graph", "accepted", day=3)
    submitted(ada, "max", "wrong_answer", day=4)
    submitted(ada, "secret", "accepted", day=6)
    submitted(bob, "max", "accepted")

    response = client.get("/users/ada")  # any capitalisation
    body = response.json()
    assert (body["username"], body["submissions"]) == ("Ada", 5)
    assert [(s["slug"], s["solved_at"][:10]) for s in body["solved"]] == [
        ("graph", "2026-05-04"), ("sum", "2026-05-02"),
    ]  # fmt: skip
    assert body["by_difficulty"] == [
        {"difficulty": "easy", "solved": 1, "total": 2},
        {"difficulty": "medium", "solved": 0, "total": 0},
        {"difficulty": "hard", "solved": 1, "total": 1},
    ]
    assert "example.com" not in response.text and "secret" not in response.text.lower()


def test_unknown_profile_is_404(client):
    assert client.get("/users/nobody").status_code == 404
