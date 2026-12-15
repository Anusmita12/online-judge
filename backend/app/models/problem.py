from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, String, Text, false, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class Problem(Base):
    __tablename__ = "problems"
    __table_args__ = (
        CheckConstraint("difficulty IN ('easy', 'medium', 'hard')", name="difficulty_valid"),
        CheckConstraint("time_limit_ms > 0", name="time_limit_positive"),
        CheckConstraint("memory_limit_mb > 0", name="memory_limit_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Public address, e.g. /problems/two-sum. Never changes, so links keep working.
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    title: Mapped[str] = mapped_column(String(120))
    statement: Mapped[str] = mapped_column(Text)  # Markdown
    difficulty: Mapped[str] = mapped_column(String(10))
    # A Postgres array: tags are short labels with no data of their own, so a separate table
    # and a join would add nothing.
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(30)), default=list, server_default="{}")
    # Limits belong to the problem: a hard graph problem needs more time than a sum.
    time_limit_ms: Mapped[int]
    memory_limit_mb: Mapped[int]
    # Drafts are visible only to admins.
    is_published: Mapped[bool] = mapped_column(default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
