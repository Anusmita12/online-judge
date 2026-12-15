"""Turns a finished run into a verdict. Pure functions: no Docker, no database."""

from app.judge.languages import LanguageSpec
from app.judge.sandbox import RunResult
from app.models import Verdict


def normalize(output: bytes) -> list[bytes]:
    """Split into lines, ignoring spaces at line ends and blank lines at the end."""
    return [line.rstrip() for line in output.rstrip().split(b"\n")]


def outputs_match(actual: bytes, expected: bytes) -> bool:
    return normalize(actual) == normalize(expected)


def decide(
    run: RunResult, expected: bytes, spec: LanguageSpec, cpu_limit_ms: int, memory_limit_mb: int
) -> Verdict:
    """The order matters: a program killed for using too much memory also has a failing exit
    code and wrong output, so the most specific cause is checked first."""
    if run.out_of_memory or run.memory_kb > (memory_limit_mb + spec.extra_memory_mb) * 1024:
        return Verdict.MEMORY_LIMIT_EXCEEDED
    if run.timed_out or run.cpu_ms > cpu_limit_ms:
        return Verdict.TIME_LIMIT_EXCEEDED
    if run.too_much_output:
        return Verdict.RUNTIME_ERROR
    if run.exit_code != 0:
        if spec.out_of_memory_text in run.stderr:
            return Verdict.MEMORY_LIMIT_EXCEEDED
        return Verdict.RUNTIME_ERROR
    return Verdict.ACCEPTED if outputs_match(run.stdout, expected) else Verdict.WRONG_ANSWER
