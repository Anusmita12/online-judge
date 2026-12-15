"""The judge with real containers: normal programs first, then hostile ones."""

import subprocess
import time

import pytest

from app.judge import sandbox as sandbox_module
from app.judge.judge import JudgeTest, judge
from app.judge.sandbox import LABEL, RunResult, Sandbox, SandboxError
from app.models import Language, Verdict

SUM = [JudgeTest("1 2\n", "3\n", True), JudgeTest("5 6\n", "11\n", False)]


def run(code, language="python", tests=SUM, time_ms=1000, memory_mb=64):
    return judge(code, Language(language), time_ms, memory_mb, tests, len(tests))


def prints_ok(code, **limits):
    """Run a program that prints "ok" if it found what we hoped for."""
    return run(code, tests=[JudgeTest("", "ok", True)], **limits)


JAVA = "public class Main {{ public static void main(String[] a) throws Exception {{ {} }} }}"
CPP = "#include <bits/stdc++.h>\nusing namespace std;\nint main() {{ {} }}"

PROGRAMS = {
    "python": {
        "accepted": "a, b = map(int, input().split()); print(a + b)",
        "wrong_answer": "print(3)",
        "runtime_error": "print(1 // 0)",
        "time_limit_exceeded": "while True: pass",
        "memory_limit_exceeded": "x = []\nwhile True: x.append('a' * 1000000)",
        "compilation_error": "def broken(:",
    },
    "cpp": {
        "accepted": CPP.format("int a, b; cin >> a >> b; cout << a + b;"),
        "wrong_answer": CPP.format("cout << 3;"),
        "runtime_error": CPP.format("abort();"),
        "time_limit_exceeded": CPP.format("volatile int x = 0; while (true) x = x + 1;"),
        "memory_limit_exceeded": CPP.format("while (true) memset(malloc(1 << 20), 1, 1 << 20);"),
        "compilation_error": "int main() { return oops; }",
    },
    "java": {
        "accepted": JAVA.format(
            "var s = new java.util.Scanner(System.in);"
            "System.out.println(s.nextInt() + s.nextInt());"
        ),
        "wrong_answer": JAVA.format("System.out.println(3);"),
        "runtime_error": JAVA.format("Integer.parseInt(\"x\");"),
        "time_limit_exceeded": JAVA.format("long x = 0; while (true) x++;"),
        "memory_limit_exceeded": JAVA.format(
            "var l = new java.util.ArrayList<int[]>(); while (true) l.add(new int[1 << 18]);"
        ),
        "compilation_error": "public class Main { oops }",
    },
}


@pytest.mark.parametrize(
    ("language", "verdict"), [(lang, v) for lang, cases in PROGRAMS.items() for v in cases]
)
def test_every_verdict_in_every_language(language, verdict):
    outcome = run(PROGRAMS[language][verdict], language, time_ms=1500)
    assert outcome.verdict == verdict, outcome


def test_reports_which_test_failed_and_the_resources_used():
    outcome = run("print(3)")  # right for the first test only
    assert outcome.failed_test == 2
    assert outcome.runtime_ms > 0
    assert 1_000 < outcome.memory_kb < 64 * 1024


def test_one_huge_allocation_is_a_memory_error_too():
    assert run("x = bytearray(10**12)").verdict == Verdict.MEMORY_LIMIT_EXCEEDED
    code = CPP.format("vector<char> v(1'000'000'000'000);")
    assert run(code, "cpp").verdict == Verdict.MEMORY_LIMIT_EXCEEDED


def test_error_text_is_shown_for_samples_but_never_for_hidden_tests():
    leak = "import sys; sys.exit(input())"  # puts the test's input on stderr
    assert "1 2" in run(leak).message
    hidden = run(leak, tests=[JudgeTest("SECRET", "x", False)])
    assert hidden.verdict == Verdict.RUNTIME_ERROR
    assert hidden.message is None


def test_compile_error_message_points_at_the_problem():
    assert "oops" in run(PROGRAMS["cpp"]["compilation_error"], "cpp").message


def test_large_input_and_output_arrive_complete():
    data = "0123456789abcde\n" * 60_000  # about 1 MB
    echo = "import sys; sys.stdout.write(sys.stdin.read())"
    assert run(echo, tests=[JudgeTest(data, data, True)]).verdict == Verdict.ACCEPTED


def test_ignoring_a_large_input_is_fine():
    assert run("print(1)", tests=[JudgeTest("x" * 1_000_000, "1", True)]).verdict == "accepted"


# --- Hostile programs ---


def test_sleeping_forever_is_stopped():
    started = time.monotonic()
    assert run("import time; time.sleep(600)").verdict == Verdict.TIME_LIMIT_EXCEEDED
    assert time.monotonic() - started < 15


def test_cpu_time_cannot_be_hidden_in_child_processes():
    code = """
import os, time
for _ in range(4):
    if os.fork() == 0:
        while True: pass
time.sleep(2.5)
print("ok")
"""
    assert prints_ok(code).verdict == Verdict.TIME_LIMIT_EXCEEDED


@pytest.mark.parametrize(
    ("language", "code"),
    [
        ("python", "import os\nwhile True: os.fork()"),
        ("python", "import os\nwhile True:\n  try: os.fork()\n  except OSError: pass"),
        ("cpp", "#include <unistd.h>\nint main() { while (true) fork(); }"),
    ],
)
def test_fork_bomb_is_contained(language, code):
    started = time.monotonic()
    outcome = run(code, language)
    # Which limit it hits first varies, but it must be blamed on the program, and quickly.
    assert outcome.verdict in ("runtime_error", "time_limit_exceeded", "memory_limit_exceeded")
    assert time.monotonic() - started < 15


def test_no_report_is_never_blamed_on_the_program(monkeypatch):
    # Give up after 1 second, while the supervisor still allows 3.
    monkeypatch.setattr(sandbox_module, "REPORT_GRACE_SECONDS", -2)
    with pytest.raises(SandboxError):
        run("import time; time.sleep(600)")


def starved_once(monkeypatch, cpu_ms):
    """The first run of the program times out after using this much CPU; later ones are real."""
    real, timed_out = Sandbox.run, []

    def fake(self, command, **options):
        if "py_compile" not in command and not timed_out:
            timed_out.append(True)
            return RunResult(timed_out=True, exit_code=137, cpu_ms=cpu_ms)
        return real(self, command, **options)

    monkeypatch.setattr(Sandbox, "run", fake)


def test_a_program_starved_by_a_busy_machine_gets_a_second_try(monkeypatch):
    starved_once(monkeypatch, cpu_ms=3)
    assert run(PROGRAMS["python"]["accepted"]).verdict == Verdict.ACCEPTED


def test_a_program_that_used_up_its_cpu_time_does_not(monkeypatch):
    starved_once(monkeypatch, cpu_ms=1001)
    assert run(PROGRAMS["python"]["accepted"]).verdict == Verdict.TIME_LIMIT_EXCEEDED


def test_endless_output_is_stopped():
    outcome = run("while True: print('x' * 10000)", time_ms=5000)
    assert outcome.verdict == Verdict.RUNTIME_ERROR
    assert "too much output" in outcome.message


def test_endless_stderr_does_not_hurt():
    code = "import sys\nfor _ in range(2000): sys.stderr.write('x' * 10000)\nprint('ok')"
    assert prints_ok(code, time_ms=3000).verdict == Verdict.ACCEPTED


def test_killing_the_supervisor_only_fails_the_program_itself():
    code = "import os, signal; os.kill(-1, signal.SIGKILL); os.kill(os.getppid(), signal.SIGKILL)"
    assert run(code).verdict == Verdict.RUNTIME_ERROR


def test_no_network():
    code = """
import os, socket
assert os.listdir("/sys/class/net") == ["lo"] or "eth0" not in os.listdir("/sys/class/net")
for host in ("1.1.1.1", "host.docker.internal", "172.17.0.1"):
    try: socket.create_connection((host, 80), timeout=0.3)
    except OSError: pass
    else: raise SystemExit("connected to " + host)
print("ok")
"""
    assert prints_ok(code).verdict == Verdict.ACCEPTED


def test_only_the_temp_dir_is_writable_and_user_is_not_root():
    code = """
import os
assert os.getuid() == 10001
open("/tmp/mine", "w").write("fine")
for folder, _, _ in os.walk("/"):
    if folder.startswith(("/proc", "/sys", "/tmp")): continue
    try: open(folder + "/x", "w")
    except OSError: pass
    else:
        raise SystemExit("could write to " + folder)
print("ok")
"""
    outcome = prints_ok(code, time_ms=5000)
    assert outcome.verdict == Verdict.ACCEPTED, outcome


def test_has_no_privileges():
    code = """
status = dict(l.split(":\\t", 1) for l in open("/proc/self/status").read().splitlines() if ":\\t" in l)
assert int(status["CapEff"], 16) == int(status["CapBnd"], 16) == 0
assert status["NoNewPrivs"] == "1" and status["Seccomp"] == "2"
print("ok")
"""
    assert prints_ok(code).verdict == Verdict.ACCEPTED


def test_cannot_forge_the_supervisors_report():
    code = """
import os
parent = f"/proc/{os.getppid()}"
for path in (f"{parent}/fd/2", f"{parent}/fd/10", f"{parent}/mem"):
    try: open(path, "wb", buffering=0)
    except OSError: pass
    else: raise SystemExit("opened " + path)
try: os.write(10, b"exited 0 0 0 0 0\\n")
except OSError: print("ok")
"""
    outcome = prints_ok(code)
    assert outcome.verdict == Verdict.ACCEPTED, outcome


def test_leftover_processes_are_killed_between_tests():
    code = """
import os, time
names = [open(f"/proc/{p}/cmdline").read() for p in os.listdir("/proc") if p.isdigit()]
if input() == "start":
    if os.fork() == 0:
        os.setsid()
        os.close(1); os.close(2)
        time.sleep(600)
    print("started")
else:
    print(sum("main.py" in n and "runner" not in n for n in names))
"""
    tests = [JudgeTest("start", "started", True), JudgeTest("count", "1", True)]
    assert run(code, tests=tests).verdict == Verdict.ACCEPTED


def test_compiler_cannot_be_used_to_hang_the_judge():
    started = time.monotonic()
    assert run('#include "/dev/zero"\nint main() {}', "cpp").verdict == Verdict.COMPILATION_ERROR
    assert time.monotonic() - started < 40


def test_container_is_removed_even_after_an_error():
    with pytest.raises(RuntimeError), Sandbox("judge-python", 64, 30) as sandbox:
        raise RuntimeError
    listed = subprocess.run(
        ["docker", "ps", "-aq", "--filter", f"label={LABEL}", "--filter", f"name={sandbox.name}"],
        capture_output=True, check=True,
    )
    assert listed.stdout == b""


def test_abandoned_container_ends_by_itself():
    sandbox = Sandbox("judge-python", 64, lifetime_seconds=1)
    sandbox.__enter__()
    time.sleep(4)
    with pytest.raises(SandboxError):
        sandbox.write_file("x", "y")
