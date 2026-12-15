import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app import body_limit, rate_limit
from app.config import get_settings
from app.models import Problem

CODE = {"language": "python", "code": "print(3)"}
LOGIN = {"username": "nobody", "password": "wrong"}


@pytest.fixture
def clock(monkeypatch):
    """Rate limits depend on the time, so hold it still and move it by hand."""

    def _set(seconds):
        monkeypatch.setattr(rate_limit.time, "time", lambda: 6_000_000 + seconds)

    _set(0)
    return _set


@pytest.fixture
def problem(db):
    db.add(
        Problem(
            slug="sum", title="Sum", statement="x", difficulty="easy", time_limit_ms=1000,
            memory_limit_mb=64, is_published=True,
        )
    )
    db.commit()


def test_submissions_are_limited_per_user(clock, client, problem, user_headers, admin_headers):
    limit = get_settings().submissions_per_minute

    def submit(headers=user_headers, **changes):
        return client.post("/problems/sum/submissions", json={**CODE, **changes}, headers=headers)

    for _ in range(3):
        submit(language="cobol")  # invalid requests don't use up the allowance
    assert [submit().status_code for _ in range(limit)] == [202] * limit
    clock(15)
    refused = submit()
    assert refused.status_code == 429
    assert refused.headers["retry-after"] == "45"
    assert client.get("/submissions", headers=user_headers).json()["total"] == limit
    assert submit(admin_headers).status_code == 202  # someone else isn't affected
    clock(60)
    assert submit().status_code == 202


def test_login_attempts_are_limited_per_name(clock, client):
    limit = get_settings().logins_per_minute
    codes = [client.post("/auth/login", data=LOGIN).status_code for _ in range(limit)]
    assert codes == [401] * limit
    # Same account, written differently.
    changed = {**LOGIN, "username": " NoBody "}
    assert client.post("/auth/login", data=changed).status_code == 429
    assert client.post("/auth/login", data={**LOGIN, "username": "other"}).status_code == 401


def test_without_redis_login_works_but_submitting_does_not(
    client, problem, limiter, user_headers, monkeypatch
):
    def broken(*args):
        raise RedisConnectionError("down")

    monkeypatch.setattr(limiter, "check", broken)
    assert client.post("/auth/login", data=LOGIN).status_code == 401
    sent = client.post("/problems/sum/submissions", json=CODE, headers=user_headers)
    assert sent.status_code == 503


def test_counters_expire(client, limiter):
    client.post("/auth/login", data=LOGIN)
    [key] = limiter._redis.keys("test-rate:*")
    assert 0 < limiter._redis.ttl(key) <= 120


def test_big_bodies_are_refused_before_parsing(client):
    def send(size, url="/auth/signup"):
        return client.post(url, content=b"x" * size).status_code

    assert send(body_limit.DEFAULT_LIMIT) == 422  # allowed through, but not valid JSON
    assert send(body_limit.DEFAULT_LIMIT + 1) == 413
    # Admins may send more, but only within reason.
    assert send(body_limit.DEFAULT_LIMIT + 1, "/admin/problems") == 401
    assert send(body_limit.ADMIN_LIMIT + 1, "/admin/problems") == 413


def test_bodies_without_a_declared_size_are_counted_too(client):
    chunks = (b"x" * 100_000 for _ in range(6))
    assert client.post("/auth/signup", content=chunks).status_code == 413


def test_largest_allowed_code_and_test_case_fit(client, problem, user_headers, admin_headers):
    # Worst case: JSON writes each of these as 6 characters.
    code = "\x01" * 65_535 + "x"
    sent = client.post(
        "/problems/sum/submissions", json={**CODE, "code": code}, headers=user_headers
    )
    assert sent.status_code == 202
    problem_id = client.get("/admin/problems", headers=admin_headers).json()["items"][0]["id"]
    sent = client.post(
        f"/admin/problems/{problem_id}/test-cases",
        json={"input": "\x01" * 1_000_000, "expected_output": "\x01" * 999_999 + "x"},
        headers=admin_headers,
    )
    assert sent.status_code == 201
