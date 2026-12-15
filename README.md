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
| Node 20+ | `brew install node` (needed from step 7) |

## Run it

```bash
make dev
```

This copies `.env.example` → `.env` (first run only), installs Python deps,
starts Postgres and Redis in Docker, waits until they're healthy, and runs the
API at http://localhost:8000 with hot reload.

Check it:

```bash
curl localhost:8000/health        # {"status":"ok"}  — API process is up
curl localhost:8000/health/ready  # checks Postgres and Redis too
```

Interactive API docs: http://localhost:8000/docs

Other commands: `make test`, `make infra-down`, `make help`.

## Layout

```
docker-compose.yml   Postgres + Redis for local dev
backend/             FastAPI app (app/) and tests (tests/)
```
