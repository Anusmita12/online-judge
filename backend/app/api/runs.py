"""The Run button: try code without submitting it."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.contests import current_time, find_contest, find_contest_problem, may_see_problems
from app.api.deps import AppSettings, CurrentUser, DbSession, Limiter
from app.models import Problem, TestCase, User
from app.runs import RunJob, RunStore, get_run_store
from app.schemas import RunCreate, RunOut, RunStarted

router = APIRouter(tags=["runs"])

Store = Annotated[RunStore, Depends(get_run_store)]


def start(
    db: Session, store: RunStore, limiter: Limiter, limit: int, user: User, problem: Problem,
    body: RunCreate,
) -> dict[str, str]:  # fmt: skip
    if body.input is None:
        samples = db.scalars(
            select(TestCase)
            .where(TestCase.problem_id == problem.id, TestCase.is_sample)
            .order_by(TestCase.id)
        ).all()
        if not samples:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "This problem has no samples; enter your own input"
            )
        inputs, expected = [s.input for s in samples], [s.expected_output for s in samples]
    else:
        inputs, expected = [body.input], None

    job = RunJob(
        user_id=user.id,
        language=body.language,
        code=body.code,
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
        inputs=inputs,
        expected=expected,
    )
    try:
        limiter.check("run", user.id, limit)
        return {"id": store.add(job)}
    except RedisError as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Running code is unavailable right now"
        ) from error


@router.post(
    "/problems/{slug}/runs", response_model=RunStarted, status_code=status.HTTP_202_ACCEPTED
)
def run_code(
    slug: str, body: RunCreate, user: CurrentUser, db: DbSession, store: Store, limiter: Limiter,
    settings: AppSettings,
) -> dict[str, str]:  # fmt: skip
    problem = db.scalar(select(Problem).where(Problem.slug == slug, Problem.is_published))
    if problem is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Problem not found")
    return start(db, store, limiter, settings.runs_per_minute, user, problem, body)


@router.post(
    "/contests/{contest_id}/problems/{slug}/runs",
    response_model=RunStarted,
    status_code=status.HTTP_202_ACCEPTED,
)
def run_code_in_contest(
    contest_id: int, slug: str, body: RunCreate, user: CurrentUser, db: DbSession, store: Store,
    limiter: Limiter, settings: AppSettings,
) -> dict[str, str]:  # fmt: skip
    """Anyone who can read the problem can run code on it, also after the contest."""
    contest = find_contest(db, contest_id, user)
    if not may_see_problems(db, contest, user, current_time()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Join the contest first")
    problem = find_contest_problem(db, contest_id, slug)
    return start(db, store, limiter, settings.runs_per_minute, user, problem, body)


@router.get("/runs/{run_id}", response_model=RunOut)
def get_run(run_id: str, user: CurrentUser, store: Store) -> dict[str, object]:
    """The frontend polls this until "result" is there."""
    try:
        job = store.get_job(run_id)
        if job is None or job.user_id != user.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "This run has expired")
        return {"id": run_id, "result": store.get_result(run_id)}
    except RedisError as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Running code is unavailable right now"
        ) from error
