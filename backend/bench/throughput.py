"""Measures how many submissions per minute the judge handles with 1, 2 and 4 workers.

Run with: make bench. It uses its own database (judge_bench) and its own Redis database, so it
never touches real data. Close other programs first: a busy machine gives lower numbers.
"""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from redis import Redis
from sqlalchemy import create_engine, func, make_url, select, text
from sqlalchemy.orm import joinedload

from app.config import Settings

BENCH_DB = "judge_bench"
LOG = Path(tempfile.gettempdir()) / "judge-bench.log"  # what the workers say
BACKEND = Path(__file__).resolve().parents[1]
SUBMISSIONS = int(os.environ.get("BENCH_SUBMISSIONS", 40))
WORKER_COUNTS = [int(n) for n in os.environ.get("BENCH_WORKERS", "1,2,4").split(",")]


def main() -> None:
    settings = Settings()
    url = make_url(settings.database_url)
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {BENCH_DB} WITH (FORCE)"))
        conn.execute(text(f"CREATE DATABASE {BENCH_DB}"))

    # Set before importing the parts of the app that connect, and inherited by the workers.
    os.environ["DATABASE_URL"] = url.set(database=BENCH_DB).render_as_string(hide_password=False)
    os.environ["REDIS_URL"] = settings.redis_url.rsplit("/", 1)[0] + "/9"
    subprocess.run(["alembic", "upgrade", "head"], cwd=BACKEND, check=True, capture_output=True)
    try:
        measure()
    finally:
        with admin.connect() as conn:
            conn.execute(text(f"DROP DATABASE IF EXISTS {BENCH_DB} WITH (FORCE)"))


def measure() -> None:
    import inspect

    from app.db import new_session
    from app.job_queue import JobQueue
    from app.models import Problem, Submission, User
    from app.seed_problems import SEEDS, add_seed_problems

    redis = Redis.from_url(os.environ["REDIS_URL"])
    redis.flushdb()  # only the benchmark's own Redis database, number 9
    queue = JobQueue(redis)
    with new_session() as db:
        add_seed_problems(db)
        user = User(username="bench", email="bench@example.com", password_hash="x")
        db.add(user)
        db.commit()
        user_id = user.id
        problems = {p.slug: p.id for p in db.scalars(select(Problem))}

    # The reference solutions in turn: real programs on 7 to 10 tests each, some of them large.
    codes = [
        (
            problems[seed.slug],
            f"{inspect.getsource(seed.solve)}\nimport sys\n"
            f"print({seed.solve.__name__}(sys.stdin.read()))\n",
        )
        for seed in SEEDS
    ]

    print(f"{SUBMISSIONS} Python submissions, all ten starter problems in turn\n")
    print("workers  seconds  per minute")
    for worker_count in WORKER_COUNTS:
        workers = [
            subprocess.Popen(
                [sys.executable, "-m", "app.worker"], cwd=BACKEND, stderr=open(LOG, "a")
            )
            for _ in range(worker_count)
        ]
        try:
            time.sleep(3)  # starting Python isn't part of what is measured
            with new_session() as db:
                batch = [
                    Submission(
                        user_id=user_id, problem_id=problem_id, language="python", code=code
                    )
                    for problem_id, code in (codes[i % len(codes)] for i in range(SUBMISSIONS))
                ]
                db.add_all(batch)
                db.commit()
                ids = [submission.id for submission in batch]
            started = time.perf_counter()
            for submission_id in ids:
                queue.enqueue(submission_id)
            wait_until_judged(ids)
            seconds = time.perf_counter() - started
        finally:
            for worker in workers:
                worker.terminate()
            for worker in workers:
                worker.wait()
        print(f"{worker_count:7}  {seconds:7.1f}  {SUBMISSIONS / seconds * 60:10.0f}")


def wait_until_judged(ids: list[int]) -> None:
    from app.db import new_session
    from app.models import Submission

    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        with new_session() as db:
            verdicts = dict(
                db.execute(
                    select(Submission.verdict, func.count())
                    .where(Submission.id.in_(ids))
                    .group_by(Submission.verdict)
                ).all()
            )
        if None not in verdicts:
            if set(verdicts) != {"accepted"}:
                with new_session() as db:
                    wrong = db.scalars(
                        select(Submission)
                        .where(Submission.id.in_(ids), Submission.verdict != "accepted")
                        .options(joinedload(Submission.problem))
                    )
                    for s in wrong:
                        print(s.problem.slug, s.verdict, "on test", s.failed_test,
                              f"{s.runtime_ms} ms, attempt {s.attempts}", s.message)  # fmt: skip
                raise SystemExit("Not everything was accepted, so the numbers mean nothing")
            return
        time.sleep(0.1)
    raise SystemExit("The benchmark took too long")


if __name__ == "__main__":
    main()
