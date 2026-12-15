"""Submit code, and look at your own submissions."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from redis.exceptions import RedisError
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import AppSettings, CurrentUser, DbSession, Limiter
from app.api.problems import Limit, Offset
from app.job_queue import JobQueue, get_queue
from app.models import Problem, Submission, UserRole
from app.schemas import SubmissionCreate, SubmissionDetail, SubmissionPage

logger = logging.getLogger(__name__)
router = APIRouter(tags=["submissions"])

JUDGE_UNAVAILABLE = HTTPException(
    status.HTTP_503_SERVICE_UNAVAILABLE,
    "The judge is unavailable right now; please submit again shortly",
)


class Submitter:
    """Saving and queueing, shared by practice and contest submissions."""

    def __init__(
        self,
        db: DbSession,
        queue: Annotated[JobQueue, Depends(get_queue)],
        limiter: Limiter,
        settings: AppSettings,
    ) -> None:
        self._db = db
        self._queue = queue
        self._limiter = limiter
        self._limit = settings.submissions_per_minute

    def submit(self, submission: Submission) -> Submission:
        try:
            # Judging is by far the most expensive thing a user can ask for. Called last, so
            # requests refused for other reasons aren't counted.
            self._limiter.check("submit", submission.user_id, self._limit)
        except RedisError as error:
            raise JUDGE_UNAVAILABLE from error
        return save_and_queue(self._db, self._queue, submission)


SubmitterDep = Annotated[Submitter, Depends()]


def save_and_queue(db: Session, queue: JobQueue, submission: Submission) -> Submission:
    db.add(submission)
    # Commit before queueing: a fast worker could otherwise look for a row it can't see yet.
    db.commit()
    try:
        queue.enqueue(submission.id)
    except RedisError as error:
        logger.exception("Could not queue submission %s", submission.id)
        # Nothing would ever judge it, so remove it and say so, rather than leave it
        # showing "queued" forever.
        db.delete(submission)
        db.commit()
        raise JUDGE_UNAVAILABLE from error
    return submission


# 202 Accepted: "we have it, but the work isn't done yet".
@router.post(
    "/problems/{slug}/submissions",
    response_model=SubmissionDetail,
    status_code=status.HTTP_202_ACCEPTED,
)
def submit(
    slug: str, body: SubmissionCreate, user: CurrentUser, db: DbSession, submitter: SubmitterDep
) -> Submission:
    problem = db.scalar(select(Problem).where(Problem.slug == slug, Problem.is_published))
    if problem is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Problem not found")

    return submitter.submit(
        Submission(user_id=user.id, problem=problem, language=body.language, code=body.code)
    )


@router.get("/submissions", response_model=SubmissionPage)
def list_my_submissions(
    user: CurrentUser,
    db: DbSession,
    problem: str | None = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> dict[str, object]:
    """Newest first. "problem" is a slug, to show only that problem's submissions."""
    query = select(Submission).where(Submission.user_id == user.id)
    if problem is not None:
        query = query.where(Submission.problem.has(Problem.slug == problem))

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(
        query.options(joinedload(Submission.problem))
        .order_by(Submission.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return {"items": items, "total": total}


@router.get("/submissions/{submission_id}", response_model=SubmissionDetail)
def get_submission(submission_id: int, user: CurrentUser, db: DbSession) -> Submission:
    """The frontend polls this until status is "done"."""
    submission = db.get(Submission, submission_id, options=[joinedload(Submission.problem)])
    allowed = submission is not None and (
        submission.user_id == user.id or user.role == UserRole.ADMIN
    )
    if not allowed:
        # 404 rather than 403, so nobody can probe which submissions exist.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Submission not found")
    return submission
