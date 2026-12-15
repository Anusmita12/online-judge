"""Public problem routes. They only ever return published problems."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import ColumnElement, exists, func, select
from sqlalchemy.orm import Session

from app.api.deps import DbSession, OptionalUser
from app.models import Difficulty, Problem, Submission, TestCase, Verdict
from app.schemas import ProblemDetail, ProblemPage, Progress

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
        "tags": problem.tags,
    }


def solved_by(user_id: int) -> ColumnElement[bool]:
    """A condition on Problem: this user has an accepted submission for it."""
    return exists().where(
        Submission.problem_id == Problem.id,
        Submission.user_id == user_id,
        Submission.verdict == Verdict.ACCEPTED,
    )


@router.get("", response_model=ProblemPage)
def list_problems(
    db: DbSession,
    user: OptionalUser,
    difficulty: Difficulty | None = None,
    tag: Annotated[str | None, Query(max_length=30)] = None,
    solved: bool | None = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> dict[str, object]:
    """The "solved" filter is about the caller's own progress, so it does nothing without a login."""
    query = select(Problem).where(Problem.is_published)
    if difficulty is not None:
        query = query.where(Problem.difficulty == difficulty)
    if tag:
        query = query.where(Problem.tags.contains([tag]))
    if search:
        # autoescape: "%" and "_" are searched for literally, not used as wildcards.
        query = query.where(Problem.title.icontains(search, autoescape=True))
    if solved is not None and user is not None:
        query = query.where(solved_by(user.id) if solved else ~solved_by(user.id))

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    # A fixed order is essential: without it, pages could repeat or skip rows.
    problems = db.scalars(query.order_by(Problem.id).limit(limit).offset(offset)).all()

    # One query for the whole page, not one per problem.
    mine = Submission.user_id == (user.id if user else None)
    accepted = Submission.verdict == Verdict.ACCEPTED
    counts = {
        row.problem_id: row
        for row in db.execute(
            select(
                Submission.problem_id,
                func.count().filter(Submission.verdict.is_not(None)).label("judged"),
                func.count().filter(accepted).label("accepted"),
                func.count().filter(mine).label("my_tries"),
                func.count().filter(mine, accepted).label("my_accepted"),
            )
            .where(Submission.problem_id.in_([problem.id for problem in problems]))
            .group_by(Submission.problem_id)
        )
    }

    items = []
    for problem in problems:
        row = counts.get(problem.id)
        progress = None
        if row and row.my_accepted:
            progress = Progress.SOLVED
        elif row and row.my_tries:
            progress = Progress.TRIED
        items.append(
            {
                "slug": problem.slug,
                "title": problem.title,
                "difficulty": problem.difficulty,
                "tags": problem.tags,
                "submissions": row.judged if row else 0,
                "accepted": row.accepted if row else 0,
                "progress": progress,
            }
        )
    return {"items": items, "total": total}


@router.get("/tags/all", response_model=list[str])
def list_tags(db: DbSession) -> list[str]:
    """Every tag in use. Two parts in the address, so no problem's slug can clash with it."""
    tag = func.unnest(Problem.tags).label("tag")
    return list(db.scalars(select(tag).where(Problem.is_published).distinct().order_by(tag)))


@router.get("/{slug}", response_model=ProblemDetail)
def get_problem(slug: str, db: DbSession) -> dict[str, object]:
    problem = db.scalar(select(Problem).where(Problem.slug == slug, Problem.is_published))
    if problem is None:
        # Drafts give the same 404 as problems that don't exist, so they aren't revealed.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Problem not found")
    return problem_detail(db, problem)
