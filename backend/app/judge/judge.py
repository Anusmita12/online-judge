"""Runs a program on several inputs: either to judge a submission, or for a trial run."""

from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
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


class CompileError(Exception):
    """The user's code doesn't compile. The text is the compiler's, meant for the user."""


def wall_limit(cpu_ms: int) -> int:
    """CPU time is the real limit. This one catches programs that sleep or wait forever, and
    is generous so that a busy machine doesn't fail a correct program."""
    return 2 * cpu_ms + 1000


@contextmanager
def compiled(
    code: str, language: Language, time_limit_ms: int, memory_limit_mb: int, run_count: int
) -> Iterator[Callable[[str], RunResult]]:
    """Compile in a fresh sandbox, and give back a function that runs the program on an input.
    Raises CompileError."""
    spec = LANGUAGES[language]
    wall_ms = wall_limit(time_limit_ms)
    lifetime = 120 + (COMPILE_WALL_MS + run_count * (wall_ms + 1000)) // 1000

    with Sandbox(spec.image, COMPILE_MEMORY_MB, lifetime) as sandbox:
        sandbox.write_file(spec.source_file, code)
        result = sandbox.run(spec.compile, cpu_ms=COMPILE_CPU_MS, wall_ms=COMPILE_WALL_MS)
        if result.exit_code != 0 or result.too_much_output:
            raise CompileError(compile_message(result))

        # Compilers need more memory than programs do. From here on, the problem's limit holds.
        sandbox.set_memory(memory_limit_mb + spec.extra_memory_mb)
        command = tuple(part.format(memory_mb=memory_limit_mb) for part in spec.run)

        def run_on(text: str) -> RunResult:
            def run() -> RunResult:
                return sandbox.run(
                    command, stdin=text.encode(), cpu_ms=time_limit_ms, wall_ms=wall_ms
                )

            result = run()
            if result.timed_out and result.cpu_ms < time_limit_ms:
                # The clock ran out, but the CPU limit didn't. Usually the program was sleeping
                # or waiting for input, but a busy machine looks the same. A second try tells
                # them apart.
                result = run()
            return result

        yield run_on


def judge(
    code: str,
    language: Language,
    time_limit_ms: int,
    memory_limit_mb: int,
    tests: Iterable[JudgeTest],
    test_count: int,
) -> Outcome:
    """Judge a submission: run the tests until one fails."""
    spec = LANGUAGES[language]
    runtime_ms = memory_kb = 0
    try:
        with compiled(code, language, time_limit_ms, memory_limit_mb, test_count) as run_on:
            for number, test in enumerate(tests, start=1):
                run = run_on(test.input)
                runtime_ms = max(runtime_ms, run.cpu_ms)
                memory_kb = max(memory_kb, run.memory_kb)
                expected = test.expected_output.encode()
                verdict = decide(run, expected, spec, time_limit_ms, memory_limit_mb)
                if verdict != Verdict.ACCEPTED:
                    message = run_message(run, verdict, test)
                    return Outcome(verdict, runtime_ms, memory_kb, number, message)
    except CompileError as error:
        return Outcome(Verdict.COMPILATION_ERROR, message=str(error))
    return Outcome(Verdict.ACCEPTED, runtime_ms, memory_kb)


def try_out(
    code: str, language: Language, time_limit_ms: int, memory_limit_mb: int, inputs: list[str],
    expected: list[str] | None,
) -> list[tuple[RunResult, Verdict]]:  # fmt: skip
    """A trial run: every input is run, even after a failure. Raises CompileError."""
    spec = LANGUAGES[language]
    results = []
    with compiled(code, language, time_limit_ms, memory_limit_mb, len(inputs)) as run_on:
        for index, text in enumerate(inputs):
            run = run_on(text)
            # Own input has no right answer: comparing the output with itself always matches,
            # so only crashes and limits are left to find.
            answer = run.stdout if expected is None else expected[index].encode()
            verdict = decide(run, answer, spec, time_limit_ms, memory_limit_mb)
            results.append((run, verdict))
    return results


def compile_message(result: RunResult) -> str:
    if result.timed_out:
        return "Compilation took too long"
    if result.out_of_memory:
        return "Compilation used too much memory"
    # The first compiler error is the useful one; the rest often follow from it.
    return result.stderr[:MAX_MESSAGE_CHARS] or "Compilation failed"


def run_message(run: RunResult, verdict: Verdict, test: JudgeTest) -> str | None:
    if run.too_much_output:
        return "The program printed too much output"
    # Only for samples. A program could print a hidden test's input to stderr, and showing
    # that would leak the test.
    if verdict == Verdict.RUNTIME_ERROR and test.is_sample:
        # A stack trace ends with the actual error, so keep the end.
        return run.stderr[-MAX_MESSAGE_CHARS:] or f"Exit code {run.exit_code}"
    return None
