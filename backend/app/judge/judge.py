"""Judges one submission: compile, then run the tests until one fails."""

from collections.abc import Iterable
from dataclasses import dataclass

from app.judge.languages import LANGUAGES
from app.judge.sandbox import RunResult, Sandbox
from app.judge.verdicts import decide
from app.models import Language, Verdict

COMPILE_CPU_MS = 15_000
COMPILE_WALL_MS = 30_000
COMPILE_MEMORY_MB = 512
MAX_MESSAGE_CHARS = 4000


@dataclass(frozen=True)
class JudgeTest:
    input: str
    expected_output: str
    is_sample: bool


@dataclass(frozen=True)
class Outcome:
    verdict: Verdict
    runtime_ms: int | None = None  # slowest test
    memory_kb: int | None = None  # hungriest test
    failed_test: int | None = None  # counted from 1
    message: str | None = None


def wall_limit(cpu_ms: int) -> int:
    """CPU time is the real limit. This one catches programs that sleep or wait forever, and
    is generous so that a busy machine doesn't fail a correct program."""
    return 2 * cpu_ms + 1000


def judge(
    code: str,
    language: Language,
    time_limit_ms: int,
    memory_limit_mb: int,
    tests: Iterable[JudgeTest],
    test_count: int,
) -> Outcome:
    spec = LANGUAGES[language]
    test_wall_ms = wall_limit(time_limit_ms)
    lifetime = 120 + (COMPILE_WALL_MS + test_count * (test_wall_ms + 1000)) // 1000

    with Sandbox(spec.image, COMPILE_MEMORY_MB, lifetime) as sandbox:
        sandbox.write_file(spec.source_file, code)
        compiled = sandbox.run(spec.compile, cpu_ms=COMPILE_CPU_MS, wall_ms=COMPILE_WALL_MS)
        if compiled.exit_code != 0 or compiled.too_much_output:
            return Outcome(Verdict.COMPILATION_ERROR, message=compile_message(compiled))

        # Compilers need more memory than programs do. From here on, the problem's limit holds.
        sandbox.set_memory(memory_limit_mb + spec.extra_memory_mb)
        command = tuple(part.format(memory_mb=memory_limit_mb) for part in spec.run)

        runtime_ms = memory_kb = 0
        for number, test in enumerate(tests, start=1):
            run = sandbox.run(
                command, stdin=test.input.encode(), cpu_ms=time_limit_ms, wall_ms=test_wall_ms
            )
            runtime_ms = max(runtime_ms, run.cpu_ms)
            memory_kb = max(memory_kb, run.memory_kb)
            verdict = decide(
                run, test.expected_output.encode(), spec, time_limit_ms, memory_limit_mb
            )
            if verdict != Verdict.ACCEPTED:
                return Outcome(
                    verdict, runtime_ms, memory_kb, number, run_message(run, verdict, test)
                )
    return Outcome(Verdict.ACCEPTED, runtime_ms, memory_kb)


def compile_message(compiled: RunResult) -> str:
    if compiled.timed_out:
        return "Compilation took too long"
    if compiled.out_of_memory:
        return "Compilation used too much memory"
    # The first compiler error is the useful one; the rest often follow from it.
    return compiled.stderr[:MAX_MESSAGE_CHARS] or "Compilation failed"


def run_message(run: RunResult, verdict: Verdict, test: JudgeTest) -> str | None:
    if run.too_much_output:
        return "The program printed too much output"
    # Only for samples. A program could print a hidden test's input to stderr, and showing
    # that would leak the test.
    if verdict == Verdict.RUNTIME_ERROR and test.is_sample:
        # A stack trace ends with the actual error, so keep the end.
        return run.stderr[-MAX_MESSAGE_CHARS:] or f"Exit code {run.exit_code}"
    return None
