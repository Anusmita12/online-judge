"""Trial runs: the Run button. Try code on the samples or your own input, without submitting.

Runs are throwaway, so they live only in Redis and expire by themselves. They have their own
queue, so a quick try doesn't wait behind real submissions. There is no recovery: if one is
lost, the user presses Run again.
"""

import json
import uuid
from functools import lru_cache

from pydantic import BaseModel
from redis import Redis

from app.config import get_settings
from app.models import Language, Verdict

EXPIRES_SECONDS = 600


class RunJob(BaseModel):
    """What a worker needs. Holds no hidden tests, only what the user may see anyway."""

    user_id: int
    language: Language
    code: str
    time_limit_ms: int
    memory_limit_mb: int
    inputs: list[str]
    # The samples' outputs, or None for the user's own input, where nobody knows the answer.
    expected: list[str] | None


class RunCase(BaseModel):
    input: str
    output: str
    expected: str | None
    # For own input, "accepted" only means that it ran without a problem.
    verdict: Verdict
    error: str  # what the program wrote to stderr
    runtime_ms: int
    memory_kb: int


class RunResult(BaseModel):
    compile_error: str | None = None
    failed: bool = False  # our fault, not the user's
    cases: list[RunCase] = []


class RunStore:
    def __init__(self, redis: Redis, name: str = "run") -> None:
        self._redis = redis
        self._pending = f"{name}:pending"
        self._job = f"{name}:job:"
        self._result = f"{name}:result:"

    def add(self, job: RunJob) -> str:
        # Random, so nobody can guess the address of someone else's run.
        run_id = uuid.uuid4().hex
        with self._redis.pipeline(transaction=True) as pipe:
            pipe.set(self._job + run_id, job.model_dump_json(), ex=EXPIRES_SECONDS)
            pipe.lpush(self._pending, run_id)
            pipe.execute()
        return run_id

    def claim(self, timeout_seconds: float) -> tuple[str, RunJob] | None:
        popped = self._redis.brpop([self._pending], timeout_seconds)
        if popped is None:
            return None
        run_id = popped[1].decode()
        job = self.get_job(run_id)
        return (run_id, job) if job else None  # None: it waited so long that it expired

    def get_job(self, run_id: str) -> RunJob | None:
        stored = self._redis.get(self._job + run_id)
        return RunJob(**json.loads(stored)) if stored else None

    def finish(self, run_id: str, result: RunResult) -> None:
        self._redis.set(self._result + run_id, result.model_dump_json(), ex=EXPIRES_SECONDS)

    def get_result(self, run_id: str) -> RunResult | None:
        stored = self._redis.get(self._result + run_id)
        return RunResult(**json.loads(stored)) if stored else None


@lru_cache
def get_run_store() -> RunStore:
    settings = get_settings()
    return RunStore(
        Redis.from_url(
            settings.redis_url,
            socket_connect_timeout=settings.dependency_timeout_seconds,
            socket_timeout=settings.dependency_timeout_seconds,
        )
    )
