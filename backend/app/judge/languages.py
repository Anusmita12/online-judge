"""What the judge needs to know about each language. Adding one means adding an entry here
and an image in sandbox/Dockerfile."""

from dataclasses import dataclass

from app.models import Language


@dataclass(frozen=True)
class LanguageSpec:
    image: str
    source_file: str
    # Python has no real compile step, but this catches syntax errors before any test runs.
    compile: tuple[str, ...]
    # "{memory_mb}" is replaced with the problem's memory limit.
    run: tuple[str, ...]
    # How the language reports running out of memory when it notices before the kernel does.
    out_of_memory_text: str
    # Memory the language itself needs on top of the program's own.
    extra_memory_mb: int = 0


LANGUAGES: dict[Language, LanguageSpec] = {
    Language.PYTHON: LanguageSpec(
        image="judge-python",
        source_file="main.py",
        compile=("python3", "-m", "py_compile", "main.py"),
        run=("python3", "main.py"),
        out_of_memory_text="MemoryError",
    ),
    Language.CPP: LanguageSpec(
        image="judge-cpp",
        source_file="main.cpp",
        compile=("g++", "-O2", "-std=c++20", "-o", "main", "main.cpp"),
        run=("./main",),
        out_of_memory_text="std::bad_alloc",
    ),
    Language.JAVA: LanguageSpec(
        image="judge-java",
        source_file="Main.java",
        compile=("javac", "-J-XX:+UseSerialGC", "-encoding", "UTF-8", "Main.java"),
        # The heap gets the problem's limit. The JVM's own memory comes from extra_memory_mb.
        run=(
            "java", "-Xmx{memory_mb}m", "-Xss64m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1",
            "-XX:-UsePerfData", "Main",
        ),
        out_of_memory_text="java.lang.OutOfMemoryError",
        extra_memory_mb=128,
    ),
}
