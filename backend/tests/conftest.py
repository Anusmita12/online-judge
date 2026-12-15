"""Shared fixtures. Tests use a real Postgres (a separate judge_test database), because
the rules we rely on, such as unique indexes on lower(...), live in the database."""

import os

# Must be set before the app is imported: a fixed secret, so tests don't depend on .env.
os.environ["JWT_SECRET"] = "test-only-secret-that-is-long-enough-000"

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from redis import Redis
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.job_queue import JobQueue, get_queue
from app.main import create_app
from app.models import User, UserRole
from app.rate_limit import RateLimiter, get_rate_limiter
from app.runs import RunStore, get_run_store
from app.security import create_access_token

TEST_DB = "judge_test"


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Recreate judge_test and build it with the real migrations, so those are tested too."""
    dev_url = make_url(get_settings().database_url)
    admin = create_engine(dev_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)"))
        conn.execute(text(f"CREATE DATABASE {TEST_DB}"))
    admin.dispose()

    test_url = dev_url.set(database=TEST_DB)
    config = Config(Path(__file__).parents[1] / "alembic.ini")
    config.attributes["url"] = test_url
    command.upgrade(config, "head")

    test_engine = create_engine(test_url)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    """Each test runs inside a transaction that is rolled back, so tests can't affect
    each other. The app's own commits become savepoints inside it."""
    with engine.connect() as connection:
        outer = connection.begin()
        with Session(
            connection, join_transaction_mode="create_savepoint", expire_on_commit=False
        ) as session:
            yield session
        outer.rollback()


@pytest.fixture
def queue() -> Iterator[JobQueue]:
    """A real Redis queue under its own name, so tests never touch real jobs."""
    with Redis.from_url(get_settings().redis_url) as redis:
        test_queue = JobQueue(redis, name="test-judge")
        yield test_queue
        for key in redis.scan_iter("test-judge:*"):
            redis.delete(key)


@pytest.fixture
def limiter() -> Iterator[RateLimiter]:
    with Redis.from_url(get_settings().redis_url) as redis:
        yield RateLimiter(redis, prefix="test-rate")
        for key in redis.scan_iter("test-rate:*"):
            redis.delete(key)


@pytest.fixture
def run_store() -> Iterator[RunStore]:
    with Redis.from_url(get_settings().redis_url) as redis:
        yield RunStore(redis, name="test-run")
        for key in redis.scan_iter("test-run:*"):
            redis.delete(key)


@pytest.fixture
def client(
    db: Session, queue: JobQueue, limiter: RateLimiter, run_store: RunStore
) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_queue] = lambda: queue
    app.dependency_overrides[get_run_store] = lambda: run_store
    app.dependency_overrides[get_rate_limiter] = lambda: limiter
    return TestClient(app)


def auth_headers(db: Session, name: str, role: UserRole) -> dict[str, str]:
    user = User(username=name, email=f"{name}@example.com", password_hash="unused", role=role)
    db.add(user)
    db.commit()
    return {"Authorization": f"Bearer {create_access_token(user.id, get_settings())}"}


@pytest.fixture
def user_headers(db: Session) -> dict[str, str]:
    return auth_headers(db, "regular", UserRole.USER)


@pytest.fixture
def admin_headers(db: Session) -> dict[str, str]:
    return auth_headers(db, "boss", UserRole.ADMIN)
