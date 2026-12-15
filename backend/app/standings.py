"""Contest ranking, by ICPC rules. Pure functions: no database, no HTTP.

More problems solved is better; ties are broken by lower penalty. The penalty of a solved
problem is the minutes from the contest start to the accepted submission, plus 20 for every
rejected one before it. Unsolved problems cost nothing.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime

from app.models import Verdict

WRONG_TRY_MINUTES = 20
# Neither says anything about whether the solution works, so neither costs anything.
FREE_VERDICTS = {Verdict.COMPILATION_ERROR, Verdict.INTERNAL_ERROR}


@dataclass(frozen=True)
class Attempt:
    user_id: int
    problem_id: int
    submitted_at: datetime
    verdict: str | None  # None while it is being judged


@dataclass
class Cell:
    """One person's result on one problem."""

    wrong_tries: int = 0  # before the accepted one, if there is one
    solved_minute: int | None = None
    pending: int = 0  # still being judged, so the cell may change

    @property
    def penalty(self) -> int:
        if self.solved_minute is None:
            return 0
        return self.solved_minute + WRONG_TRY_MINUTES * self.wrong_tries


@dataclass
class Row:
    user_id: int
    username: str
    cells: dict[int, Cell] = field(default_factory=dict)  # by problem id
    rank: int = 0

    @property
    def solved(self) -> int:
        return sum(cell.solved_minute is not None for cell in self.cells.values())

    @property
    def penalty(self) -> int:
        return sum(cell.penalty for cell in self.cells.values())


def compute_standings(
    starts_at: datetime, participants: dict[int, str], attempts: Iterable[Attempt]
) -> list[Row]:
    """participants maps user id to username. attempts must be in the order submitted: what
    counts is when people submitted, not when a worker got round to judging."""
    rows = {user_id: Row(user_id, name) for user_id, name in participants.items()}
    for attempt in attempts:
        cell = rows[attempt.user_id].cells.setdefault(attempt.problem_id, Cell())
        if cell.solved_minute is not None:
            continue  # already solved: later submissions change nothing
        if attempt.verdict is None:
            cell.pending += 1
        elif attempt.verdict == Verdict.ACCEPTED:
            seconds = (attempt.submitted_at - starts_at).total_seconds()
            cell.solved_minute = int(seconds // 60)
        elif attempt.verdict not in FREE_VERDICTS:
            cell.wrong_tries += 1

    ranked = sorted(rows.values(), key=lambda r: (-r.solved, r.penalty, r.username.lower()))
    for index, row in enumerate(ranked):
        above = ranked[index - 1] if index else None
        # Equal results share a rank, and the next one is skipped: 1, 1, 3.
        tied = above and (above.solved, above.penalty) == (row.solved, row.penalty)
        row.rank = above.rank if above and tied else index + 1
    return ranked
