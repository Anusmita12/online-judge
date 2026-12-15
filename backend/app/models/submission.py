from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.problem import Problem


class Language(StrEnum):
    PYTHON = "python"
    CPP = "cpp"
    JAVA = "java"


class SubmissionStatus(StrEnum):
    """Where the submission is in the pipeline. How it went is the verdict."""

    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"


class Verdict(StrEnum):
    ACCEPTED = "accepted"
    WRONG_ANSWER = "wrong_answer"
    RUNTIME_ERROR = "runtime_error"
    TIME_LIMIT_EXCEEDED = "time_limit_exceeded"
    MEMORY_LIMIT_EXCEEDED = "memory_limit_exceeded"
    COMPILATION_ERROR = "compilation_error"
    # The judge itself failed. Never blame the user's code for our problem.
    INTERNAL_ERROR = "internal_error"


def one_of(column: str, values: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(repr(v.value) for v in values)})"


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        CheckConstraint(one_of("status", SubmissionStatus), name="status_valid"),
        CheckConstraint(one_of("verdict", Verdict), name="verdict_valid"),
        # A verdict exists exactly when judging is done.
        CheckConstraint("(status = 'done') = (verdict IS NOT NULL)", name="verdict_when_done"),
        # A contest submission must be for one of its problems, by someone who joined. These
        # don't apply when contest_id is empty.
        ForeignKeyConstraint(
            ["contest_id", "problem_id"],
            ["contest_problems.contest_id", "contest_problems.problem_id"],
            name="fk_submissions_contest_problem",
        ),
        ForeignKeyConstraint(
            ["contest_id", "user_id"],
            ["contest_participants.contest_id", "contest_participants.user_id"],
            name="fk_submissions_contest_participant",
        ),
        Index("ix_submissions_contest_id", "contest_id"),
        # Serves "my submissions, newest first" straight from the index.
        Index("ix_submissions_user_id_id", "user_id", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # No CASCADE: submissions are history, so Postgres refuses to delete what they refer to.
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id"), index=True)
    contest_id: Mapped[int | None]  # empty for practice
    language: Mapped[str] = mapped_column(String(20))
    code: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default=SubmissionStatus.QUEUED)
    # How often judging was started. More than once means a worker died or Docker failed.
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    # These stay empty until the submission has been judged.
    verdict: Mapped[str | None] = mapped_column(String(30))
    runtime_ms: Mapped[int | None]
    memory_kb: Mapped[int | None]
    failed_test: Mapped[int | None]  # first test that failed, counted from 1
    message: Mapped[str | None] = mapped_column(Text)  # compiler output or stack trace
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # lazy="raise": loading must be asked for, so a list can't quietly run a query per row.
    problem: Mapped[Problem] = relationship(lazy="raise")
