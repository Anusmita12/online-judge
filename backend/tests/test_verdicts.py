"""Verdict rules on their own: no Docker needed."""

import pytest

from app.judge.languages import LANGUAGES
from app.judge.sandbox import RunResult
from app.judge.verdicts import decide, outputs_match
from app.models import Language, Verdict

PYTHON = LANGUAGES[Language.PYTHON]


@pytest.mark.parametrize(
    ("actual", "expected", "same"),
    [
        (b"3\n", b"3", True),
        (b"3  \n\n\n", b"3\n", True),
        (b"1 2\r\n3", b"1 2\n3", True),
        (b"1\n\n2", b"1\n2", False),
        (b"1  2", b"1 2", False),
        (b" 3", b"3", False),
        (b"", b"3", False),
        (b"3\n4", b"3", False),
        (b"\xff", b"3", False),
    ],
)
def test_outputs_match(actual, expected, same):
    assert outputs_match(actual, expected) is same


@pytest.mark.parametrize(
    ("run", "verdict"),
    [
        (RunResult(stdout=b"3"), Verdict.ACCEPTED),
        (RunResult(stdout=b"4"), Verdict.WRONG_ANSWER),
        (RunResult(stdout=b"3", exit_code=1), Verdict.RUNTIME_ERROR),
        (RunResult(stdout=b"3", too_much_output=True), Verdict.RUNTIME_ERROR),
        (RunResult(stdout=b"3", cpu_ms=1000), Verdict.ACCEPTED),  # exactly on the limit
        (RunResult(stdout=b"3", cpu_ms=1001), Verdict.TIME_LIMIT_EXCEEDED),
        (RunResult(timed_out=True, exit_code=137), Verdict.TIME_LIMIT_EXCEEDED),
        (RunResult(stdout=b"3", memory_kb=64 * 1024), Verdict.ACCEPTED),
        (RunResult(stdout=b"3", memory_kb=64 * 1024 + 1), Verdict.MEMORY_LIMIT_EXCEEDED),
        # Killed for memory: the exit code alone would look like a crash.
        (RunResult(out_of_memory=True, exit_code=137), Verdict.MEMORY_LIMIT_EXCEEDED),
        (RunResult(exit_code=1, stderr="...\nMemoryError\n"), Verdict.MEMORY_LIMIT_EXCEEDED),
        (RunResult(stdout=b"3", stderr="MemoryError"), Verdict.ACCEPTED),  # it only printed it
    ],
)
def test_decide(run, verdict):
    assert decide(run, b"3", PYTHON, cpu_limit_ms=1000, memory_limit_mb=64) == verdict
