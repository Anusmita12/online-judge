"""Health endpoints.

/health        liveness:  "is the API process up?" Never touches dependencies.
/health/ready  readiness: "can the API actually serve requests?" Checks Postgres and Redis.

Splitting them matters: if Postgres is down, restarting the API (what a failed
liveness probe triggers) won't help, so liveness must stay green.
"""

from typing import Annotated

import redis
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import create_engine, text

from app.config import Settings, get_settings

router = APIRouter(prefix="/health", tags=["health"])


def check_database(settings: Settings) -> bool:
    engine = create_engine(
        settings.database_url,
        connect_args={"connect_timeout": max(1, int(settings.dependency_timeout_seconds))},
        pool_pre_ping=True,
    )
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
    finally:
        engine.dispose()


def check_redis(settings: Settings) -> bool:
    client = redis.Redis.from_url(
        settings.redis_url,
        socket_connect_timeout=settings.dependency_timeout_seconds,
        socket_timeout=settings.dependency_timeout_seconds,
    )
    try:
        return bool(client.ping())
    except Exception:
        return False
    finally:
        client.close()


@router.get("")
def liveness() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
def readiness(
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict[str, object]:
    checks = {
        "database": check_database(settings),
        "redis": check_redis(settings),
    }
    ready = all(checks.values())
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ok" if ready else "unavailable",
        "checks": {name: "ok" if ok else "down" for name, ok in checks.items()},
    }
