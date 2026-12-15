# Online Judge

A LeetCode/Codeforces-style platform: problems, a browser code editor, sandboxed
automatic judging, and timed contests with a live leaderboard.

```
Browser → Next.js → FastAPI → Postgres
                       └→ Redis queue → workers → Docker sandbox → verdict → Postgres
```

## Prerequisites (macOS)

| Tool | Install |
|------|---------|
| Docker (Desktop or OrbStack) | `brew install --cask docker` then open Docker.app once |
| uv (Python manager) | `brew install uv` |
| Node 20+ | `brew install node` |

## Run it

```bash
make dev
```

Open http://localhost:3000 once it has started.

This copies `.env.example` → `.env` (first run only), installs dependencies,
generates a random JWT secret, starts Postgres and Redis in Docker, waits until
they're healthy, applies database migrations, builds the sandbox images (about 1.4 GB, the
first time only), and starts three things: the website at http://localhost:3000, the API at
http://localhost:8000 and one judging worker. Restart `make dev` after changing worker or judge code. Postgres is on port 5433, so it doesn't clash
with one you may already run on 5432.

Check it:

```bash
curl localhost:8000/health        # {"status":"ok"}  — API process is up
curl localhost:8000/health/ready  # checks Postgres and Redis too
```

Interactive API docs: http://localhost:8000/docs

To make yourself an admin, sign up first, then:

```bash
make make-admin EMAIL=you@example.com
```

To run a contest, create it as an admin at http://localhost:8000/docs: `POST
/admin/contests`, then `PUT /admin/contests/{id}/problems`, then `PATCH` it with
`{"is_published": true}`.

To judge more submissions in parallel, run `make worker` in extra terminals.

Other commands: `make test`, `make test-web`, `make migrate`, `make infra-down`, `make help`.

Design decisions and how each part works: [docs/BUILD_LOG.md](docs/BUILD_LOG.md).

## Layout

```
docker-compose.yml   Postgres + Redis for local dev
backend/             FastAPI app (app/), migrations (migrations/) and tests (tests/)
frontend/            Next.js website
sandbox/             Sandbox images and the C supervisor that runs inside them
docs/BUILD_LOG.md    What each step added and why
```
