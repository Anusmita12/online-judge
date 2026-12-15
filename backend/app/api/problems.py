"""Public problem routes. They only ever return published problems."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import DbSession
from app.models import Difficulty, Problem, TestCase
from app.schemas import ProblemDetail, ProblemPage

router = APIRouter(prefix="/problems", tags=["problems"])

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


def problem_detail(db: Session, problem: Problem) -> dict[str, object]:
    """What a solver may see of a problem, whether in practice or in a contest."""
    # is_sample in the query: hidden tests are never even loaded here.
    samples = db.scalars(
        select(TestCase)
        .where(TestCase.problem_id == problem.id, TestCase.is_sample)
        .order_by(TestCase.id)
    ).all()
    return {
        "slug": problem.slug,
        "title": problem.title,
        "difficulty": problem.difficulty,
        "statement": problem.statement,
        "time_limit_ms": problem.time_limit_ms,
        "memory_limit_mb": problem.memory_limit_mb,
        "samples": samples,
    }


@router.get("", response_model=ProblemPage)
def list_problems(
    db: DbSession,
    difficulty: Difficulty | None = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> dict[str, object]:
    query = select(Problem).where(Problem.is_published)
    if difficulty is not None:
        query = query.where(Problem.difficulty == difficulty)
    if search:
        # autoescape: "%" and "_" are searched for literally, not used as wildcards.
        query = query.where(Problem.title.icontains(search, autoescape=True))

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    # A fixed order is essential: without it, pages could repeat or skip rows.
    items = db.scalars(query.order_by(Problem.id).limit(limit).offset(offset)).all()
    return {"items": items, "total": total}


@router.get("/{slug}", response_model=ProblemDetail)
def get_problem(slug: str, db: DbSession) -> dict[str, object]:
    problem = db.scalar(select(Problem).where(Problem.slug == slug, Problem.is_published))
    if problem is None:
        # Drafts give the same 404 as problems that don't exist, so they aren't revealed.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Problem not found")
    return problem_detail(db, problem)
