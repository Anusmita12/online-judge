"""Public profiles."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app.api.deps import DbSession
from app.models import ContestParticipant, Difficulty, Problem, Submission, User, Verdict
from app.schemas import ProfileOut

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/{username}", response_model=ProfileOut)
def get_profile(username: str, db: DbSession) -> dict[str, object]:
    user = db.scalar(select(User).where(func.lower(User.username) == username.lower()))
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")

    # Published problems only: solving a secret contest problem must not reveal its name.
    first_accepted = func.min(Submission.created_at)
    solved = db.execute(
        select(Problem.slug, Problem.title, Problem.difficulty, first_accepted.label("solved_at"))
        .join(Submission, Submission.problem_id == Problem.id)
        .where(
            Submission.user_id == user.id,
            Submission.verdict == Verdict.ACCEPTED,
            Problem.is_published,
        )
        .group_by(Problem.id)
        .order_by(first_accepted.desc())
    ).all()
    totals = dict(
        db.execute(
            select(Problem.difficulty, func.count())
            .where(Problem.is_published)
            .group_by(Problem.difficulty)
        ).all()
    )

    def count(model: type[Submission] | type[ContestParticipant]) -> int | None:
        return db.scalar(select(func.count()).select_from(model).where(model.user_id == user.id))

    return {
        "username": user.username,
        "joined_at": user.created_at,
        "submissions": count(Submission),
        "contests": count(ContestParticipant),
        "by_difficulty": [
            {
                "difficulty": difficulty,
                "solved": sum(row.difficulty == difficulty for row in solved),
                "total": totals.get(difficulty, 0),
            }
            for difficulty in Difficulty
        ],
        "solved": [row._asdict() for row in solved],
    }
