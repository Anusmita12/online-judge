"""Runs untrusted programs in a locked-down Docker container.

One container serves one submission: compile once, then run once per test. This module only
runs and measures; it knows nothing about verdicts or expected answers.
"""

import random
import subprocess
import threading
import uuid
from dataclasses import dataclass
from functools import lru_cache
from typing import IO

LABEL = "online-judge-sandbox"
WORK_DIR = "/tmp"
MAX_OUTPUT_BYTES = 16 * 1024 * 1024
# Room for the supervisor and files in the temp dir, on top of the program's own limit.
SPARE_MEMORY_MB = 16
DOCKER_TIMEOUT_SECONDS = 20
# How long to wait for the supervisor's report after the program's wall time is over.
REPORT_GRACE_SECONDS = 10


class SandboxError(Exception):
    """The sandbox itself failed. Never the user's fault."""


@dataclass(frozen=True)
class RunResult:
    stdout: bytes = b""
    stderr: str = ""
    exit_code: int = 0  # 128 + signal number if a signal killed it, as in a shell
    cpu_ms: int = 0
    wall_ms: int = 0
    memory_kb: int = 0
    timed_out: bool = False
    out_of_memory: bool = False
    too_much_output: bool = False


def docker(*args: str, stdin: bytes | None = None) -> bytes:
    """Run a short docker command, raising SandboxError if it fails."""
    try:
        done = subprocess.run(
            ["docker", *args],
            input=stdin,
            capture_output=True,
            timeout=DOCKER_TIMEOUT_SECONDS,
            # Own session: Ctrl+C stops the worker, not the docker command it waits for.
            start_new_session=True,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise SandboxError(f"docker {args[0]}: {error}") from error
    if done.returncode != 0:
        raise SandboxError(f"docker {args[0]}: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def docker_is_up() -> bool:
    try:
        docker("version", "--format={{.Server.Version}}")
    except SandboxError:
        return False
    return True


@lru_cache
def cpu_count() -> int:
    """CPUs that Docker can use; on a Mac, that's its Linux VM rather than the Mac itself."""
    return int(docker("info", "--format={{.NCPU}}"))


class Sandbox:
    """Use as a context manager, so the container is always removed."""

    def __init__(self, image: str, memory_mb: int, lifetime_seconds: int) -> None:
        self._image = image
        self._memory_mb = memory_mb
        self._lifetime_seconds = lifetime_seconds
        self.name = f"judge-{uuid.uuid4().hex}"

    def __enter__(self) -> "Sandbox":
        memory = f"{self._memory_mb + SPARE_MEMORY_MB}m"
        docker(
            "run", "--detach", "--rm", "--pull=never", "--name", self.name, "--label", LABEL,
            "--network=none",  # no internet, and no access to Postgres or Redis
            "--read-only",  # the only writable place is the temp dir below
            f"--tmpfs={WORK_DIR}:rw,exec,nosuid,nodev,size=64m,mode=1777",
            # Otherwise /dev/shm and /dev/mqueue would be two more writable places.
            "--ipc=none", "--sysctl=fs.mqueue.queues_max=0",
            "--user=10001:10001",  # not root, even inside the container
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            f"--memory={memory}", f"--memory-swap={memory}",  # equal means no swap
            # One core, by pinning. "--cpus=1" looks equivalent, but it is a time budget: a
            # fork bomb can overspend it, and Linux then pauses the supervisor as well.
            f"--cpuset-cpus={random.randrange(cpu_count())}",
            "--pids-limit=64",  # stops fork bombs
            "--ulimit=core=0",
            "--ulimit=memlock=8388608",  # the supervisor keeps itself in RAM
            "--log-driver=none",
            f"--workdir={WORK_DIR}",
            f"--env=HOME={WORK_DIR}",
            "--env=LANG=C.UTF-8",
            "--entrypoint=runner",
            # If this worker dies, the container still ends by itself after this long.
            self._image, "hold", str(self._lifetime_seconds),
        )  # fmt: skip
        return self

    def __exit__(self, *exc_info: object) -> None:
        subprocess.run(
            ["docker", "rm", "--force", self.name], capture_output=True, start_new_session=True
        )

    def set_memory(self, memory_mb: int) -> None:
        memory = f"{memory_mb + SPARE_MEMORY_MB}m"
        docker("update", f"--memory={memory}", f"--memory-swap={memory}", self.name)

    def write_file(self, name: str, content: str) -> None:
        # "$1" keeps the name as data, so it can't be run as part of the command.
        docker(
            "exec", "-i", self.name, "sh", "-c", 'cat > "$1"', "sh", name, stdin=content.encode()
        )

    def run(
        self, command: tuple[str, ...], *, stdin: bytes = b"", cpu_ms: int, wall_ms: int
    ) -> RunResult:
        process = subprocess.Popen(
            ["docker", "exec", "-i", self.name,
             "runner", "run", str(cpu_ms), str(wall_ms), *command],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True,
        )  # fmt: skip
        assert process.stdin and process.stdout and process.stderr
        stdout, stderr = bytearray(), bytearray()
        too_much_output = threading.Event()

        def feed(pipe: IO[bytes]) -> None:
            try:
                with pipe:
                    pipe.write(stdin)
            except BrokenPipeError:
                pass  # the program ended without reading all of its input; that's allowed

        def collect(pipe: IO[bytes], into: bytearray) -> None:
            while chunk := pipe.read1(65536):  # type: ignore[attr-defined]
                into += chunk
                if len(into) > MAX_OUTPUT_BYTES:
                    too_much_output.set()
                    process.kill()
                    return

        # All three pipes are served at once. One after another could deadlock: the program
        # may stop reading until we read its output, and the other way round.
        threads = [
            threading.Thread(target=feed, args=(process.stdin,)),
            threading.Thread(target=collect, args=(process.stdout, stdout)),
            threading.Thread(target=collect, args=(process.stderr, stderr)),
        ]
        for thread in threads:
            thread.start()
        try:
            process.wait(timeout=wall_ms / 1000 + REPORT_GRACE_SECONDS)
        except subprocess.TimeoutExpired as error:
            # Backstop: no report at all. Either the program has choked even the supervisor, or
            # Docker is slow on a busy machine. Without a measurement there is no telling, so
            # this never counts against the program.
            process.kill()
            raise SandboxError("no report from the supervisor in time") from error
        finally:
            process.wait()
            for thread in threads:
                thread.join()

        if too_much_output.is_set():
            return RunResult(too_much_output=True)
        return self._parse_report(bytes(stdout), bytes(stderr))

    def _parse_report(self, stdout: bytes, stderr: bytes) -> RunResult:
        """Read the report line written by sandbox/runner.c."""
        line, _, program_stderr = stderr.partition(b"\n")
        fields = line.split()
        if len(fields) == 6 and fields[0] in (b"exited", b"signaled", b"timeout"):
            kind = fields[0]
            code, cpu_ms, wall_ms, memory_kb, oom = (int(field) for field in fields[1:])
            return RunResult(
                stdout=stdout,
                stderr=program_stderr.decode(errors="replace"),
                exit_code=code if kind == b"exited" else 128 + code,
                cpu_ms=cpu_ms,
                wall_ms=wall_ms,
                memory_kb=memory_kb,
                timed_out=kind == b"timeout",
                out_of_memory=bool(oom),
            )
        # No report. If the container is still fine, the program killed the supervisor, which
        # it can do because they share a user. That only ends its own run.
        state = docker("inspect", "--format={{.State.Running}}", self.name)
        if not stderr and state.strip() == b"true":
            return RunResult(stdout=stdout, stderr="Killed", exit_code=137)
        raise SandboxError(f"no report from the sandbox: {stderr[:500]!r}")
