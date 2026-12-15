"""Admin problem routes, including drafts.

The admin check is on the router, so it covers every route here, including ones added later.
"""

import re
import unicodedata
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import DbSession, require_admin
from app.api.problems import Limit, Offset
from app.models import Problem, TestCase
from app.schemas import ProblemAdminOut, ProblemAdminPage, ProblemCreate, ProblemUpdate

router = APIRouter(
    prefix="/admin/problems", tags=["admin: problems"], dependencies=[Depends(require_admin)]
)


def slugify(title: str) -> str:
    """Turn "Two Sum II!" into "two-sum-ii". Empty if the title has no Latin letters or digits."""
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")


def find_problem(db: Session, problem_id: int, *, lock: bool = False) -> Problem:
    """lock=True makes other requests that also lock this problem wait until we commit."""
    problem = db.get(Problem, problem_id, with_for_update=lock)
    if problem is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Problem not found")
    return problem


def count_test_cases(db: Session, problem_id: int) -> int:
    query = select(func.count()).select_from(TestCase).where(TestCase.problem_id == problem_id)
    return db.scalar(query) or 0


@router.get("", response_model=ProblemAdminPage)
def list_all_problems(
    db: DbSession,
    search: Annotated[str | None, Query(max_length=100)] = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> dict[str, object]:
    """Newest first: that's usually the one being worked on."""
    query = select(Problem)
    if search:
        query = query.where(Problem.title.icontains(search, autoescape=True))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(query.order_by(Problem.id.desc()).limit(limit).offset(offset)).all()
    return {"items": items, "total": total}


@router.post("", response_model=ProblemAdminOut, status_code=status.HTTP_201_CREATED)
def create_problem(body: ProblemCreate, db: DbSession) -> Problem:
    slug = body.slug or slugify(body.title)
    if not slug:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Can't make a slug from this title; please provide one",
        )
    problem = Problem(**body.model_dump(exclude={"slug"}), slug=slug)
    db.add(problem)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Slug '{slug}' is already taken"
        ) from error
    return problem


@router.get("/{problem_id}", response_model=ProblemAdminOut)
def get_any_problem(problem_id: int, db: DbSession) -> Problem:
    return find_problem(db, problem_id)


@router.patch("/{problem_id}", response_model=ProblemAdminOut)
def update_problem(problem_id: int, body: ProblemUpdate, db: DbSession) -> Problem:
    # Locked, so the last test case can't be deleted while we publish.
    problem = find_problem(db, problem_id, lock=True)
    if body.is_published and count_test_cases(db, problem_id) == 0:
        # With no tests nothing can fail, so every submission would be accepted.
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Add at least one test case before publishing"
        )
    # exclude_unset keeps only the fields that were actually in the request.
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(problem, field, value)
    db.commit()
    return problem


@router.delete("/{problem_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_problem(problem_id: int, db: DbSession) -> None:
    db.delete(find_problem(db, problem_id))
    try:
        db.commit()
    except IntegrityError as error:  # a foreign key refused it
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This problem has submissions or is in a contest; unpublish it instead"
        ) from error
