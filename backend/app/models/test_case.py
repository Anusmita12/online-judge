from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class TestCase(Base):
    """One input and the output a correct program prints for it."""

    __tablename__ = "test_cases"

    id: Mapped[int] = mapped_column(primary_key=True)
    # CASCADE: Postgres deletes the test cases along with their problem.
    # Indexed because we always look test cases up by problem.
    problem_id: Mapped[int] = mapped_column(
        ForeignKey("problems.id", ondelete="CASCADE"), index=True
    )
    input: Mapped[str] = mapped_column(Text)
    expected_output: Mapped[str] = mapped_column(Text)
    # Samples are shown to users. Everything else must never leave the admin routes.
    is_sample: Mapped[bool]
