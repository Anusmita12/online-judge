"""Contests for users: look, join, solve, and follow the standings."""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, OptionalUser
from app.api.problems import Limit, Offset, problem_detail
from app.api.submissions import Queue, save_and_queue
from app.models import (
    Contest,
    ContestParticipant,
    ContestProblem,
    Problem,
    Submission,
    User,
    UserRole,
)
from app.schemas import (
    ContestDetail,
    ContestPage,
    ProblemDetail,
    StandingsOut,
    SubmissionCreate,
    SubmissionDetail,
)
from app.standings import Attempt, compute_standings

router = APIRouter(prefix="/contests", tags=["contests"])


def current_time() -> datetime:
    """In one place, so tests can move the clock."""
    return datetime.now(UTC)


def label(position: int) -> str:
    return chr(ord("A") + position)


def find_contest(db: Session, contest_id: int, user: User | None) -> Contest:
    contest = db.get(Contest, contest_id)
    is_admin = user is not None and user.role == UserRole.ADMIN
    if contest is None or not (contest.is_published or is_admin):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contest not found")
    return contest


def require_published(contest: Contest) -> None:
    """Admins can open drafts but not take part: a draft's problems may still change."""
    if not contest.is_published:
        raise HTTPException(status.HTTP_409_CONFLICT, "This contest isn't published yet")


def has_joined(db: Session, contest: Contest, user: User | None) -> bool:
    return user is not None and db.get(ContestParticipant, (contest.id, user.id)) is not None


def may_see_problems(db: Session, contest: Contest, user: User | None, now: datetime) -> bool:
    """Nobody but admins before the start, participants during, everybody afterwards."""
    if user is not None and user.role == UserRole.ADMIN:
        return True
    if contest.has_ended(now):
        return True
    return contest.has_started(now) and has_joined(db, contest, user)


def contest_problems(db: Session, contest_id: int) -> list[tuple[str, Problem]]:
    rows = db.execute(
        select(ContestProblem.position, Problem)
        .join(Problem, Problem.id == ContestProblem.problem_id)
        .where(ContestProblem.contest_id == contest_id)
        .order_by(ContestProblem.position)
    )
    return [(label(position), problem) for position, problem in rows]


def find_contest_problem(db: Session, contest_id: int, slug: str) -> Problem:
    problem = db.scalar(
        select(Problem)
        .join(ContestProblem, ContestProblem.problem_id == Problem.id)
        .where(ContestProblem.contest_id == contest_id, Problem.slug == slug)
    )
    if problem is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Problem not found")
    return problem


@router.get("", response_model=ContestPage)
def list_contests(db: DbSession, limit: Limit = 20, offset: Offset = 0) -> dict[str, object]:
    """Latest start first, so upcoming and running contests are at the top."""
    query = select(Contest).where(Contest.is_published)
    return {
        "items": db.scalars(
            query.order_by(Contest.starts_at.desc(), Contest.id.desc()).limit(limit).offset(offset)
        ).all(),
        "total": db.scalar(select(func.count()).select_from(query.subquery())),
        "server_time": current_time(),
    }


@router.get("/{contest_id}", response_model=ContestDetail)
def get_contest(contest_id: int, user: OptionalUser, db: DbSession) -> dict[str, object]:
    now = current_time()
    contest = find_contest(db, contest_id, user)
    problems = None
    if may_see_problems(db, contest, user, now):
        problems = [
            {"label": lbl, "slug": p.slug, "title": p.title, "difficulty": p.difficulty}
            for lbl, p in contest_problems(db, contest_id)
        ]
    return {
        "id": contest.id,
        "title": contest.title,
        "description": contest.description,
        "starts_at": contest.starts_at,
        "ends_at": contest.ends_at,
        "joined": has_joined(db, contest, user),
        "participants": db.scalar(
            select(func.count())
            .select_from(ContestParticipant)
            .where(ContestParticipant.contest_id == contest_id)
        ),
        "problems": problems,
        "server_time": now,
    }


@router.post("/{contest_id}/join", status_code=status.HTTP_204_NO_CONTENT)
def join_contest(contest_id: int, user: CurrentUser, db: DbSession) -> None:
    """Before or during the contest. Joining twice is harmless."""
    contest = find_contest(db, contest_id, user)
    require_published(contest)
    if contest.has_ended(current_time()):
        raise HTTPException(status.HTTP_409_CONFLICT, "This contest is over")
    db.execute(
        insert(ContestParticipant)
        .values(contest_id=contest_id, user_id=user.id)
        .on_conflict_do_nothing()
    )
    db.commit()


@router.get("/{contest_id}/problems/{slug}", response_model=ProblemDetail)
def get_contest_problem(
    contest_id: int, slug: str, user: OptionalUser, db: DbSession
) -> dict[str, object]:
    contest = find_contest(db, contest_id, user)
    if not may_see_problems(db, contest, user, current_time()):
        # Says nothing about whether this problem is in the contest.
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Join the contest; its problems appear when it starts"
        )
    return problem_detail(db, find_contest_problem(db, contest_id, slug))


@router.post(
    "/{contest_id}/problems/{slug}/submissions",
    response_model=SubmissionDetail,
    status_code=status.HTTP_202_ACCEPTED,
)
def submit_in_contest(
    contest_id: int,
    slug: str,
    body: SubmissionCreate,
    user: CurrentUser,
    db: DbSession,
    queue: Queue,
) -> Submission:
    # One clock reading decides whether it is in time and is saved as the submission time, so
    # the two can never disagree. How long judging takes doesn't matter.
    now = current_time()
    contest = find_contest(db, contest_id, user)
    require_published(contest)
    if not contest.has_started(now):
        raise HTTPException(status.HTTP_409_CONFLICT, "This contest hasn't started yet")
    if contest.has_ended(now):
        raise HTTPException(status.HTTP_409_CONFLICT, "This contest is over")
    if not has_joined(db, contest, user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Join the contest first")
    problem = find_contest_problem(db, contest_id, slug)
    return save_and_queue(
        db,
        queue,
        Submission(
            user_id=user.id,
            problem=problem,
            contest_id=contest_id,
            language=body.language,
            code=body.code,
            created_at=now,
        ),
    )


@router.get("/{contest_id}/standings", response_model=StandingsOut)
def get_standings(contest_id: int, user: OptionalUser, db: DbSession) -> dict[str, object]:
    """Worked out from the submissions each time. Anyone can look; problems appear only as
    letters, so nothing about them leaks."""
    contest = find_contest(db, contest_id, user)
    problem_ids = list(
        db.scalars(
            select(ContestProblem.problem_id)
            .where(ContestProblem.contest_id == contest_id)
            .order_by(ContestProblem.position)
        )
    )
    participants = {
        user_id: username
        for user_id, username in db.execute(
            select(User.id, User.username)
            .join(ContestParticipant, ContestParticipant.user_id == User.id)
            .where(ContestParticipant.contest_id == contest_id)
        )
    }
    # Only the columns needed: loading everyone's code would be slow. The query above ran
    # first, so someone may have joined and submitted since; they appear next time.
    attempts = [
        Attempt(*row)
        for row in db.execute(
            select(
                Submission.user_id,
                Submission.problem_id,
                Submission.created_at,
                Submission.verdict,
            )
            .where(Submission.contest_id == contest_id, Submission.user_id.in_(participants))
            .order_by(Submission.created_at, Submission.id)
        )
    ]
    rows = compute_standings(contest.starts_at, participants, attempts)
    return {
        "labels": [label(position) for position in range(len(problem_ids))],
        "rows": [
            {
                "rank": row.rank,
                "username": row.username,
                "solved": row.solved,
                "penalty": row.penalty,
                "cells": [row.cells.get(problem_id) for problem_id in problem_ids],
            }
            for row in rows
        ],
        "is_final": contest.has_ended(current_time())
        and all(attempt.verdict is not None for attempt in attempts),
    }
