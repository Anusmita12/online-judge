"""Request and response shapes. Separate from the models so that internal columns
(password_hash above all) can never leak into a response by accident."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

from app.models import Difficulty


class SignupRequest(BaseModel):
    # No "@" allowed, so a login name is never ambiguous between username and email.
    username: str = Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_-]+$")
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    role: str
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


# --- Problems ---

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Slug = Annotated[str, Field(max_length=120, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
Statement = Annotated[str, Field(min_length=1, max_length=50_000)]
# Upper bounds stop one badly configured problem from tying up the judge.
TimeLimitMs = Annotated[int, Field(ge=100, le=10_000)]
MemoryLimitMb = Annotated[int, Field(ge=16, le=512)]


class ProblemCreate(BaseModel):
    # Unknown fields are an error, so a typo can't be silently ignored.
    model_config = ConfigDict(extra="forbid")

    title: Title
    slug: Slug | None = None  # made from the title if left out
    statement: Statement
    difficulty: Difficulty
    time_limit_ms: TimeLimitMs = 2000
    memory_limit_mb: MemoryLimitMb = 256
    is_published: bool = False


class ProblemUpdate(BaseModel):
    """Every field is optional: only the ones sent are changed. Slug can't be changed."""

    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    statement: Statement | None = None
    difficulty: Difficulty | None = None
    time_limit_ms: TimeLimitMs | None = None
    memory_limit_mb: MemoryLimitMb | None = None
    is_published: bool | None = None

    @field_validator("*")
    @classmethod
    def reject_null(cls, value: object) -> object:
        # Runs only for fields that were sent: leaving one out is fine, null is not.
        if value is None:
            raise ValueError("must not be null")
        return value


class ProblemSummary(BaseModel):
    """A row in the public list. No statement, which can be long."""

    model_config = ConfigDict(from_attributes=True)

    slug: str
    title: str
    difficulty: Difficulty


class ProblemDetail(ProblemSummary):
    statement: str
    time_limit_ms: int
    memory_limit_mb: int


class ProblemAdminOut(ProblemDetail):
    id: int
    is_published: bool
    created_at: datetime
    updated_at: datetime


class ProblemPage(BaseModel):
    items: list[ProblemSummary]
    total: int


class ProblemAdminPage(BaseModel):
    items: list[ProblemAdminOut]
    total: int
