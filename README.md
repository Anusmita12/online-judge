# Online Judge

[![CI](https://github.com/Anusmita12/online-judge/actions/workflows/ci.yml/badge.svg)](https://github.com/Anusmita12/online-judge/actions/workflows/ci.yml)

A programming contest platform, in the style of Codeforces or LeetCode. Write Python, C++ or
Java in the browser, and your code is compiled and run against hidden tests in an isolated
container. Solve a problem and you get its balloon, as at university programming contests.

![Home page: a bunch of balloons, one for each problem](docs/screenshots/home.png)

| Solve problems | Compete live |
|---|---|
| ![A problem with the code editor and an accepted solution](docs/screenshots/problem.png) | ![A contest with its live leaderboard](docs/screenshots/contest.png) |

## What it does

- **Judges code** in three languages, with a verdict, running time and memory use
- **Runs code** on the samples or your own input before you submit
- **Hosts contests** with a start and end time, secret problems and a live leaderboard ranked
  by ICPC rules
- **Tracks progress** with solved marks, topics, acceptance rates and public profiles
- **Has an admin panel** for problems, sample and hidden tests, and contests

## How it works

```mermaid
flowchart LR
    Browser --> Web[Next.js]
    Web --> API[FastAPI]
    API --> DB[(Postgres)]
    API -- submission id --> Queue[(Redis queue)]
    Queue --> Worker[Workers]
    Worker -- code and test input --> Sandbox[Docker sandbox]
    Sandbox -- output, time, memory --> Worker
    Worker -- verdict --> DB
```

1. The API saves a submission in Postgres, puts its id on a Redis queue and answers at once.
2. A worker takes the id, starts a locked-down container and compiles the code.
3. It runs the program on each test and compares the output **outside** the container, so the
   expected answers are never within the program's reach.
4. The verdict is saved, and the browser, which has been asking for it, shows it.

**Built with** Python, FastAPI, PostgreSQL, SQLAlchemy, Redis and Docker; Next.js, TypeScript,
Tailwind and the Monaco editor; and a small process supervisor in C.

## The interesting parts

**Running untrusted code.** Each submission gets its own container:

| A program tries to… | What stops it |
|---|---|
| Loop or sleep forever | Limits on CPU time and on clock time |
| Use all the memory | A memory limit, without swap |
| Start thousands of processes | At most 64 processes |
| Reach the network or other services | No network |
| Change files or gain privileges | Read-only files, not root, no Linux capabilities |
| Reveal hidden tests in an error message | Error text is shown for sample tests only |

The tests include programs that attempt these attacks. One of them, a fork bomb, sometimes
froze the judge. The kernel's stack trace showed why: Docker's CPU budget paused the supervisor
along with the program. [Full story](docs/BUILD_LOG.md#step-6-worker-and-sandbox)

**Losing nothing when a part fails.** Workers send a heartbeat while they judge. If one is
killed, another finds its submission and judges it again. A submission that keeps crashing
workers is given up after three tries. [How recovery works](docs/BUILD_LOG.md#step-10-hardening)

**A leaderboard that is never stored.** With several workers, verdicts arrive out of order, so
saved scores could end up wrong. The ranking is worked out from the submissions each time
instead: about 130 ms for 1,000 people and 20,000 submissions.
[Why](docs/BUILD_LOG.md#step-8-contests-and-the-live-leaderboard)

**Never blaming a program for a slow machine.** Under heavy load, a correct solution was once
judged "Time limit exceeded" after 0 ms. The benchmark caught it, because it checks its own
results. [What went wrong](docs/BUILD_LOG.md#step-11-run-button-progress-design-and-ci)

## Speed

| Workers | Submissions judged per minute |
|---|---|
| 1 | 32 |
| 2 | 58 |
| 4 | 77 |

Measured with `make bench` on a MacBook Air (Apple M1) with Docker Desktop: 40 Python
submissions to the ten starter problems, each with 7 to 10 tests. Results vary a little from
run to run.

## Run it yourself

You need [Docker](https://docs.docker.com/get-docker/) (running),
[uv](https://docs.astral.sh/uv/getting-started/installation/) and
[Node.js 24](https://nodejs.org/). On a Mac with Homebrew:

```bash
brew install --cask docker
brew install uv node
```

Then start everything with one command:

```bash
git clone https://github.com/Anusmita12/online-judge.git
cd online-judge
make dev
```

The first start takes a while, because it builds the sandbox images (about 1.4 GB). When it's
ready, open **http://localhost:3000**.

In a second terminal, add ten starter problems:

```bash
make seed
```

To add your own problems and contests, sign up on the site, make yourself an admin, and reload
the page. An **Admin** link appears in the menu.

```bash
make make-admin EMAIL=you@example.com
```

### Commands

| Command | What it does |
|---|---|
| `make dev` | Starts the website, the API and one worker. Stop with Ctrl+C |
| `make worker` | Starts one more worker, to judge in parallel |
| `make test` | Backend tests, including real sandboxes and hostile programs |
| `make test-web` | Frontend types, lint and unit tests |
| `make bench` | Measures judging speed |
| `make infra-down` | Stops Postgres and Redis. Their data is kept |

Interactive API documentation is at http://localhost:8000/docs. Settings such as rate limits are
listed in [`.env.example`](.env.example); `make dev` creates your own `.env` with a random
secret. Postgres uses port 5433, so it doesn't clash with one you may already have.

## Tests

About 260 automated tests run on every push, against a real Postgres, Redis and Docker. They
cover every verdict in every language, attacks on the sandbox, contest rules, access rights,
and recovery from failures. The answers to the starter problems are checked as well: each
reference solution is compared with a simpler one on 300 random inputs.

## Project layout

```
backend/
  app/api/         HTTP routes
  app/judge/       Sandbox, languages and verdict rules
  app/worker.py    Takes submissions from the queue and judges them
  app/recovery.py  Heartbeats, and finding lost submissions
  app/standings.py Contest ranking
  migrations/      Database schema, step by step
  tests/
frontend/          Website
sandbox/           Container images and the supervisor in C
docs/BUILD_LOG.md  How it was built: decisions, alternatives and mistakes
```

## Limits

The sandbox is meant for local use and for people you know. Containers share one Linux kernel,
so a public site would need a stronger wall, such as gVisor or Firecracker, and separate
machines for judging. Other known limits and next steps are in the
[build log](docs/BUILD_LOG.md#what-i-would-do-next).
