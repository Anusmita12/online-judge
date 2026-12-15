"""Limits how often something may happen, counted in Redis so all API processes share it.

Fixed window: count events in the current minute, and refuse once the count is too high. Up
to twice the limit can slip through around the turn of a minute, which is fine here. Sliding
windows are exact, but need more memory and code.
"""

import time
from functools import lru_cache

from fastapi import HTTPException, status
from redis import Redis

from app.config import get_settings

WINDOW_SECONDS = 60


class RateLimiter:
    def __init__(self, redis: Redis, prefix: str = "rate") -> None:
        self._redis = redis
        self._prefix = prefix

    def check(self, action: str, who: object, limit: int) -> None:
        """Count one event. Raises 429 Too Many Requests if that is one too many."""
        now = time.time()
        window = int(now // WINDOW_SECONDS)
        key = f"{self._prefix}:{action}:{who}:{window}"
        # Sent together, so a crash in between can't leave a counter that never expires.
        with self._redis.pipeline(transaction=True) as pipe:
            pipe.incr(key)
            pipe.expire(key, WINDOW_SECONDS * 2)
            count, _ = pipe.execute()
        if count > limit:
            wait = max(1, int((window + 1) * WINDOW_SECONDS - now))
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                f"Too many attempts. Try again in {wait} seconds",
                headers={"Retry-After": str(wait)},
            )


@lru_cache
def get_rate_limiter() -> RateLimiter:
    settings = get_settings()
    return RateLimiter(
        Redis.from_url(
            settings.redis_url,
            socket_connect_timeout=settings.dependency_timeout_seconds,
            socket_timeout=settings.dependency_timeout_seconds,
        )
    )
