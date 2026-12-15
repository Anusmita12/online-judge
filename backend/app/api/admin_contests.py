"""Admin routes for contests, including drafts.

Once a contest has started, whatever would change the result is locked: its start, its
problems, and whether it is published. The end can still be moved, for example to make up for
an outage, until the contest is over.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.contests import contest_problems, current_time
from app.api.deps import DbSession, require_admin
from app.api.problems import Limit, Offset
from app.models import Contest, ContestProblem, Problem, TestCase
from app.schemas import (
    ContestAdminOut,
    ContestAdminPage,
    ContestCreate,
    ContestProblems,
    ContestUpdate,
)

router = APIRouter(
    prefix="/admin/contests", tags=["admin: contests"], dependencies=[Depends(require_admin)]
)


def conflict(message: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, message)


def find_contest(db: Session, contest_id: int, *, lock: bool = False) -> Contest:
    contest = db.get(Contest, contest_id, with_for_update=lock)
    if contest is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contest not found")
    return contest


def is_locked(contest: Contest) -> bool:
    """A draft is never locked: nobody can have taken part in it."""
    return contest.is_published and contest.has_started(current_time())


def to_out(db: Session, contest: Contest) -> dict[str, object]:
    return {
        "id": contest.id,
        "title": contest.title,
        "description": contest.description,
        "starts_at": contest.starts_at,
        "ends_at": contest.ends_at,
        "is_published": contest.is_published,
        "problems": [
            {"id": problem.id, "label": label, "title": problem.title}
            for label, problem in contest_problems(db, contest.id)
        ],
    }


@router.get("", response_model=ContestAdminPage)
def list_all_contests(db: DbSession, limit: Limit = 20, offset: Offset = 0) -> dict[str, object]:
    contests = db.scalars(select(Contest).order_by(Contest.id.desc()).limit(limit).offset(offset))
    return {
        "items": [to_out(db, contest) for contest in contests.all()],
        "total": db.scalar(select(func.count()).select_from(Contest)),
    }


@router.post("", response_model=ContestAdminOut, status_code=status.HTTP_201_CREATED)
def create_contest(body: ContestCreate, db: DbSession) -> dict[str, object]:
    if body.ends_at <= body.starts_at:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "The end must be after the start"
        )
    contest = Contest(**body.model_dump())
    db.add(contest)
    db.commit()
    return to_out(db, contest)


@router.get("/{contest_id}", response_model=ContestAdminOut)
def get_any_contest(contest_id: int, db: DbSession) -> dict[str, object]:
    return to_out(db, find_contest(db, contest_id))


@router.patch("/{contest_id}", response_model=ContestAdminOut)
def update_contest(contest_id: int, body: ContestUpdate, db: DbSession) -> dict[str, object]:
    contest = find_contest(db, contest_id, lock=True)
    now = current_time()
    # Only real changes count, so a form that sends every field back still works.
    changes = {
        field: value
        for field, value in body.model_dump(exclude_unset=True).items()
        if value != getattr(contest, field)
    }
    if is_locked(contest):
        if "starts_at" in changes or "is_published" in changes:
            raise conflict("The contest has started; its start and visibility can't change")
        if "ends_at" in changes and contest.has_ended(now):
            raise conflict("The contest is over; its end can't change")
        if "ends_at" in changes and changes["ends_at"] < now:
            raise conflict("A running contest can't be given an end in the past")
    for field, value in changes.items():
        setattr(contest, field, value)
    if contest.ends_at <= contest.starts_at:
        db.rollback()
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "The end must be after the start"
        )
    if changes.get("is_published") and not contest_problems(db, contest_id):
        db.rollback()
        raise conflict("Add at least one problem before publishing")
    db.commit()
    return to_out(db, contest)


@router.put("/{contest_id}/problems", response_model=ContestAdminOut)
def set_problems(contest_id: int, body: ContestProblems, db: DbSession) -> dict[str, object]:
    """Replaces the whole list, which makes adding, removing and reordering one operation."""
    contest = find_contest(db, contest_id, lock=True)
    if is_locked(contest):
        raise conflict("The contest has started; its problems can't change")
    ids = body.problem_ids
    if len(set(ids)) != len(ids):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "The same problem is listed twice"
        )
    # Locked, so a problem's last test case can't be deleted at the same moment. Always in id
    # order, so two requests can't each hold what the other one needs (a deadlock).
    found = {
        problem.id: problem
        for problem in db.scalars(
            select(Problem).where(Problem.id.in_(ids)).order_by(Problem.id).with_for_update()
        )
    }
    with_tests = set(db.scalars(select(TestCase.problem_id).where(TestCase.problem_id.in_(ids))))
    for problem_id in ids:
        if problem_id not in found:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"There is no problem {problem_id}"
            )
        if problem_id not in with_tests:
            raise conflict(f"“{found[problem_id].title}” has no test cases yet")

    db.execute(delete(ContestProblem).where(ContestProblem.contest_id == contest_id))
    db.add_all(
        ContestProblem(contest_id=contest_id, problem_id=problem_id, position=position)
        for position, problem_id in enumerate(ids)
    )
    db.commit()
    return to_out(db, contest)


@router.delete("/{contest_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contest(contest_id: int, db: DbSession) -> None:
    db.delete(find_contest(db, contest_id))
    try:
        db.commit()
    except IntegrityError as error:  # the submissions foreign key refused it
        db.rollback()
        raise conflict("This contest has submissions, so it can't be deleted") from error
