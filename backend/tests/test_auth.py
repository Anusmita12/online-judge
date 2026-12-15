from datetime import UTC, datetime, timedelta

import jwt
import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi import HTTPException
from sqlalchemy import select

from app.api.deps import require_admin
from app.cli import make_admin
from app.config import get_settings
from app.db import Base
from app.models import User
from app.security import create_access_token

ADA = {"username": "Ada", "email": "ada@example.com", "password": "correct-horse"}


def login(client, username="Ada", password="correct-horse"):
    return client.post("/auth/login", data={"username": username, "password": password})


def me(client, token):
    return client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})


def test_migrations_match_models(engine):
    with engine.connect() as conn:
        assert compare_metadata(MigrationContext.configure(conn), Base.metadata) == []


def test_signup_login_and_me(client):
    response = client.post("/auth/signup", json=ADA)
    assert response.status_code == 201
    assert response.json()["role"] == "user"
    assert "password" not in response.text

    token = login(client).json()["access_token"]
    assert me(client, token).json()["username"] == "Ada"


def test_password_is_stored_hashed(client, db):
    client.post("/auth/signup", json=ADA)
    stored = db.scalar(select(User)).password_hash
    assert stored.startswith("$argon2")
    assert ADA["password"] not in stored


def test_signup_cannot_choose_role(client):
    response = client.post("/auth/signup", json={**ADA, "role": "admin"})
    assert response.json()["role"] == "user"


@pytest.mark.parametrize(
    "change", [{"email": "other@example.com", "username": "ADA"},
               {"email": "ADA@example.com", "username": "someone"}],
)
def test_duplicate_username_or_email_conflicts_ignoring_case(client, change):
    client.post("/auth/signup", json=ADA)
    assert client.post("/auth/signup", json={**ADA, **change}).status_code == 409


@pytest.mark.parametrize(
    "change", [{"password": "short"}, {"email": "nope"}, {"username": "a@b"}, {"username": "ab"}]
)
def test_invalid_signup_is_rejected(client, change):
    assert client.post("/auth/signup", json={**ADA, **change}).status_code == 422


@pytest.mark.parametrize("name", ["ada", "ADA@EXAMPLE.COM"])
def test_login_by_username_or_email_ignoring_case(client, name):
    client.post("/auth/signup", json=ADA)
    assert login(client, username=name).status_code == 200


def test_wrong_password_and_unknown_user_look_identical(client):
    client.post("/auth/signup", json=ADA)
    wrong = login(client, password="wrong-password")
    unknown = login(client, username="nobody")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_missing_token_is_401(client):
    assert client.get("/auth/me").status_code == 401


def test_bad_tokens_are_401(client):
    user_id = client.post("/auth/signup", json=ADA).json()["id"]
    later = datetime.now(UTC) + timedelta(hours=1)
    secret = get_settings().jwt_secret
    claims = {"sub": str(user_id), "exp": later}
    bad = {
        "garbage": "not-a-token",
        "wrong signature": jwt.encode(claims, "x" * 40, algorithm="HS256"),
        "unsigned": jwt.encode(claims, None, algorithm="none"),
        "expired": jwt.encode(
            {**claims, "exp": datetime.now(UTC) - timedelta(seconds=1)}, secret, algorithm="HS256"
        ),
        "no expiry": jwt.encode({"sub": str(user_id)}, secret, algorithm="HS256"),
        "unknown user": create_access_token(user_id + 1000, get_settings()),
    }
    for reason, token in bad.items():
        assert me(client, token).status_code == 401, reason


def test_admin_guard_and_promotion(client, db):
    client.post("/auth/signup", json=ADA)
    token = login(client).json()["access_token"]
    user = db.scalar(select(User))
    with pytest.raises(HTTPException) as error:
        require_admin(user)
    assert error.value.status_code == 403

    assert make_admin(db, "ADA@example.com") is True
    assert require_admin(user) is user
    # The old token sees the new role at once, because role is read from the database.
    assert me(client, token).json()["role"] == "admin"


def test_make_admin_unknown_email(db):
    assert make_admin(db, "nobody@example.com") is False


def test_a_bad_token_does_not_lock_anyone_out_of_public_pages(client):
    gone = create_access_token(999_999, get_settings())
    for token in ("garbage", gone):
        for path in ("/problems", "/contests"):
            response = client.get(path, headers={"Authorization": f"Bearer {token}"})
            assert response.status_code == 200, (path, token)
        assert me(client, token).status_code == 401
