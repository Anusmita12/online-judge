"""Request and response shapes. Separate from the models so that internal columns
(password_hash above all) can never leak into a response by accident."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
)

from app.models import Difficulty, Language, SubmissionStatus, Verdict
from app.runs import RunResult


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


class Progress(StrEnum):
    SOLVED = "solved"
    TRIED = "tried"


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Slug = Annotated[str, Field(max_length=120, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
Statement = Annotated[str, Field(min_length=1, max_length=50_000)]
Tag = Annotated[str, StringConstraints(max_length=30, pattern=r"^[a-z0-9]+( [a-z0-9]+)*$")]


def without_repeats(tags: list[str]) -> list[str]:
    return list(dict.fromkeys(tags))


Tags = Annotated[list[Tag], Field(max_length=5), AfterValidator(without_repeats)]
# Upper bounds stop one badly configured problem from tying up the judge.
TimeLimitMs = Annotated[int, Field(ge=100, le=10_000)]
MemoryLimitMb = Annotated[int, Field(ge=16, le=512)]


class ProblemCreate(BaseModel):
    """New problems are always drafts: they can't be published until they have a test case."""

    # Unknown fields are an error, so a typo can't be silently ignored.
    model_config = ConfigDict(extra="forbid")

    title: Title
    slug: Slug | None = None  # made from the title if left out
    statement: Statement
    difficulty: Difficulty
    tags: Tags = []
    time_limit_ms: TimeLimitMs = 2000
    memory_limit_mb: MemoryLimitMb = 256


class PatchModel(BaseModel):
    """Base for updates: every field is optional, and only the ones sent are changed."""

    model_config = ConfigDict(extra="forbid")

    @field_validator("*")
    @classmethod
    def reject_null(cls, value: object) -> object:
        # Runs only for fields that were sent: leaving one out is fine, null is not.
        if value is None:
            raise ValueError("must not be null")
        return value


class ProblemUpdate(PatchModel):
    """Slug is missing on purpose: it can't be changed."""

    title: Title | None = None
    statement: Statement | None = None
    difficulty: Difficulty | None = None
    tags: Tags | None = None
    time_limit_ms: TimeLimitMs | None = None
    memory_limit_mb: MemoryLimitMb | None = None
    is_published: bool | None = None


class ProblemSummary(BaseModel):
    """The least needed to name a problem and link to it."""

    model_config = ConfigDict(from_attributes=True)

    slug: str
    title: str
    difficulty: Difficulty


class ProblemListItem(ProblemSummary):
    """A row in the public list. No statement, which can be long."""

    tags: list[str]
    # How many judged submissions there were, and how many were accepted.
    submissions: int
    accepted: int
    # For the person asking: "solved", "tried", or None (also when not logged in).
    progress: Progress | None


class SampleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    input: str
    expected_output: str


class ProblemDetail(ProblemSummary):
    statement: str
    time_limit_ms: int
    memory_limit_mb: int
    samples: list[SampleOut]
    tags: list[str]  # always empty in a contest, where they would be a hint


class ProblemAdminOut(ProblemSummary):
    id: int
    tags: list[str]
    statement: str
    time_limit_ms: int
    memory_limit_mb: int
    is_published: bool
    created_at: datetime
    updated_at: datetime


class ProblemPage(BaseModel):
    items: list[ProblemListItem]
    total: int


class ProblemAdminPage(BaseModel):
    items: list[ProblemAdminOut]
    total: int


# --- Test cases ---

MAX_TEST_CASE_CHARS = 1_000_000


def use_unix_newlines(text: str) -> str:
    """Text pasted from Windows uses \\r\\n, which could break a correct program."""
    return text.replace("\r\n", "\n")


TestInput = Annotated[
    str, Field(max_length=MAX_TEST_CASE_CHARS), AfterValidator(use_unix_newlines)
]
# Must contain something visible: if blank output were correct, an empty program would pass.
ExpectedOutput = Annotated[
    str, Field(max_length=MAX_TEST_CASE_CHARS, pattern=r"\S"), AfterValidator(use_unix_newlines)
]


class TestCaseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input: TestInput = ""  # some problems take no input
    expected_output: ExpectedOutput
    is_sample: bool = False  # hidden unless the admin says otherwise


class TestCaseUpdate(PatchModel):
    input: TestInput | None = None
    expected_output: ExpectedOutput | None = None
    is_sample: bool | None = None


class TestCaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    input: str
    expected_output: str
    is_sample: bool


class TestCaseSummary(BaseModel):
    """A row in the admin list: only the start of each text, because tests can be huge."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    is_sample: bool
    input_preview: str
    input_length: int
    expected_output_preview: str
    expected_output_length: int


# --- Submissions ---


# About 64 KB, the same order as Codeforces. \S means it can't be blank.
Code = Annotated[str, Field(max_length=65_536, pattern=r"\S")]


class SubmissionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: Language
    code: Code


class SubmissionSummary(BaseModel):
    """A row in the history. No code, which can be long."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    problem: ProblemSummary
    contest_id: int | None
    language: Language
    status: SubmissionStatus
    verdict: Verdict | None
    runtime_ms: int | None
    memory_kb: int | None
    created_at: datetime


class SubmissionDetail(SubmissionSummary):
    code: str
    failed_test: int | None
    message: str | None


class SubmissionPage(BaseModel):
    items: list[SubmissionSummary]
    total: int


# --- Contests ---

Description = Annotated[str, Field(max_length=10_000)]


class ContestCreate(BaseModel):
    """New contests are always drafts, until they have problems and are published."""

    model_config = ConfigDict(extra="forbid")

    title: Title
    description: Description = ""
    # "Aware": a time zone is required, so "18:00" can't mean two different moments.
    starts_at: AwareDatetime
    ends_at: AwareDatetime


class ContestUpdate(PatchModel):
    title: Title | None = None
    description: Description | None = None
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    is_published: bool | None = None


class ContestProblems(BaseModel):
    """The contest's problems in order: the first is A, the second B, and so on."""

    model_config = ConfigDict(extra="forbid")

    problem_ids: list[int] = Field(min_length=1, max_length=26)


class ContestSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    starts_at: datetime
    ends_at: datetime


class ContestPage(BaseModel):
    items: list[ContestSummary]
    total: int
    server_time: datetime


class ContestProblemOut(ProblemSummary):
    label: str


class ContestDetail(ContestSummary):
    description: str
    joined: bool
    participants: int
    problems: list[ContestProblemOut] | None  # None while this visitor may not see them
    # Countdowns use this, because the clock on the visitor's computer may be wrong.
    server_time: datetime


class ContestAdminProblem(BaseModel):
    id: int
    label: str
    title: str


class ContestAdminOut(ContestSummary):
    description: str
    is_published: bool
    problems: list[ContestAdminProblem]


class ContestAdminPage(BaseModel):
    items: list[ContestAdminOut]
    total: int


class StandingsCell(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    wrong_tries: int
    solved_minute: int | None
    pending: int


class StandingsRow(BaseModel):
    rank: int
    username: str
    solved: int
    penalty: int
    cells: list[StandingsCell | None]  # one per problem; None if it wasn't tried


class StandingsOut(BaseModel):
    labels: list[str]
    rows: list[StandingsRow]
    is_final: bool


# --- Profiles ---


class DifficultyCount(BaseModel):
    difficulty: Difficulty
    solved: int
    total: int


class SolvedProblem(ProblemSummary):
    solved_at: datetime


class ProfileOut(BaseModel):
    """Public, so nothing private: no email address."""

    username: str
    joined_at: datetime
    submissions: int
    contests: int
    by_difficulty: list[DifficultyCount]
    solved: list[SolvedProblem]  # latest first


# --- Trial runs ---


class RunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: Language
    code: Code
    # Left out: run all samples. Short, because it is typed by hand.
    input: Annotated[str, Field(max_length=20_000), AfterValidator(use_unix_newlines)] | None = None


class RunStarted(BaseModel):
    id: str


class RunOut(BaseModel):
    id: str
    result: RunResult | None  # None while it is waiting or running
