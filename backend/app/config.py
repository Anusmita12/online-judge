"""Application settings, loaded from environment variables (and the repo-root .env)."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        extra="ignore",  # .env also holds docker-compose-only vars
    )

    app_name: str = "Online Judge API"
    database_url: str = "postgresql+psycopg://judge:change-me-local-only@localhost:5433/judge"
    redis_url: str = "redis://localhost:6379/0"

    # No default on purpose: a guessable secret would let anyone forge an admin token.
    # `make setup` generates a random one into .env.
    jwt_secret: str = Field(min_length=32)
    # Long enough that nobody is logged out in the middle of a contest.
    access_token_minutes: int = 12 * 60

    submissions_per_minute: int = 10  # per user
    runs_per_minute: int = 20  # per user
    logins_per_minute: int = 10  # per account name

    # How long a readiness check waits for Postgres/Redis before calling them down.
    dependency_timeout_seconds: float = 2.0


@lru_cache
def get_settings() -> Settings:
    """Read settings once and reuse them (FastAPI injects this as a dependency)."""
    return Settings()
