# Build log

How this online judge was built, one step at a time: what each step adds, why it was
designed that way, how it works, and how to check it.

| Step | What | Status |
|------|------|--------|
| 1 | Project skeleton, docker-compose, health endpoint | Done |
| 2 | Auth: signup, login, JWT, roles | Done |
| 3 | Problems: admin CRUD, list and detail | Next |
| 4 | Test cases (sample and hidden) | |
| 5 | Submission endpoint and queue | |
| 6 | Worker and sandbox judging | |
| 7 | Frontend | |
| 8 | Contests and leaderboard | |
| 9 | Admin panel | |
| 10 | Hardening | |

## The system in one picture

```
Browser → Next.js → FastAPI → Postgres
                       └→ Redis queue → workers → Docker sandbox → verdict → Postgres
```

Judging is slow and runs untrusted code, so the API never does it. It saves the
submission, puts a job on a queue and answers immediately. Separate workers do the judging.

---

## Step 1: Project skeleton

**Goal:** one command starts the infrastructure and an API that can report whether it
can reach Postgres and Redis.

### Decisions

| Decision | Why | Alternative |
|----------|-----|-------------|
| Only Postgres and Redis run in Docker; the API runs on the Mac | Fast reload, easy debugging | Everything in Docker: closer to production, slower to work with |
| Two health endpoints | Restarting the API doesn't fix a dead database, so "alive" and "ready" are separate questions | One combined check, which can cause pointless restart loops |
| Ports bound to `127.0.0.1` | Other devices on the Wi-Fi can't reach the database | Docker's default, which listens on every network interface |
| Synchronous SQLAlchemy | Simpler to read and debug; FastAPI runs these routes in a thread pool | Async: more concurrent connections, more complexity |

### How it works

- `docker-compose.yml`: Postgres 16 and Redis 7. Health checks let `--wait` block until
  both accept connections. Named volumes keep data across restarts.
- `backend/app/config.py`: `Settings` reads and type-checks environment variables and `.env`.
- `backend/app/api/health.py`: `GET /health` means the process is up. `GET /health/ready`
  runs `SELECT 1` and `PING`, and returns 503 naming whatever is down.
- `backend/app/main.py`: `create_app()` builds the app in a function, so each test gets a
  fresh one.
- `Makefile`: `make dev` starts everything.

### Problems hit

- **Port 5432 was already in use** by another Postgres on the Mac. This project uses 5433.
- **The first push was rejected** because GitHub had created its own README commit, so the
  two histories didn't match. That commit held only a placeholder title, so a one-time
  force push replaced it. On a repo with real work, pull first instead.

---

## Step 2: Auth

**Goal:** people can sign up and log in, and the API knows who is calling and whether
they are an admin.

### New concepts

**ORM and migrations.** SQLAlchemy maps the `User` class to the `users` table. Changing
the class doesn't change an existing database, so Alembic records each schema change as a
numbered script with `upgrade` and `downgrade`. Every copy of the database can then be
brought to the same version with `make migrate`.

**Password hashing.** A hash is one-way: we can check a password against it but not turn
it back into the password. Argon2 adds a random salt, so equal passwords get different
hashes, and it is deliberately slow, so guessing billions of passwords is expensive.

**JWT.** A token of the form `header.payload.signature`. The payload holds the user id and
an expiry time. It is *signed, not encrypted*: anyone can read it, but nobody can change
it without the server's secret.

### Request flow

```
POST /auth/signup  validate → hash password → INSERT → 201, or 409 if taken
POST /auth/login   find user → verify hash → signed token valid for 60 minutes
GET  /auth/me      Bearer token → check signature and expiry → load user → 200, or 401
```

### Decisions

| Decision | Why | Alternative |
|----------|-----|-------------|
| JWT | No session lookup or session storage | Server-side sessions: easy to revoke, need a store |
| Role is read from the database, not the token | Promoting or demoting takes effect at once | Role in the token: stays stale until it expires |
| Unique indexes on `lower(username)` and `lower(email)` | "Ada" and "ada" can't both exist, even in a race | Checking with a SELECT first, which two simultaneous signups can both pass |
| First admin is made with a terminal command | No HTTP route can grant admin, so none can be abused | A default admin account, whose password tends to leak |
| `JWT_SECRET` has no default | The app refuses to start without one; a known secret would let anyone forge tokens | A default value, which is easily shipped by mistake |
| Tests use a real Postgres | Our rules live in Postgres indexes | SQLite: no Docker needed, but behaves differently |

### Files

- `app/db.py`: `get_engine()` creates one connection pool per process. `get_db()` gives
  each request its own session and always closes it.
- `app/models/user.py`: the `User` table and `UserRole`.
- `migrations/`: `env.py` connects Alembic to the app's settings;
  `versions/0001_create_users.py` creates the table.
- `app/security.py`: hashing and tokens, with no HTTP or database code.
  `read_access_token()` accepts only HS256, so a token can't choose a weaker algorithm.
- `app/schemas.py`: request and response shapes, kept apart from the model so
  `password_hash` can't appear in a response.
- `app/api/deps.py`: `get_current_user` answers "who are you?" (401) and `require_admin`
  answers "are you allowed?" (403).
- `app/api/auth.py`: the three routes.
- `app/cli.py`: the `make-admin` command.
- `tests/conftest.py`: rebuilds a separate `judge_test` database using the real
  migrations, and rolls each test back.

### Security details worth knowing

- Login gives the same message for a wrong password and an unknown account, and does the
  same hashing work for both, so neither reveals who has an account.
- Signup ignores a `role` field in the request. A test covers this.
- Passwords are capped at 128 characters.

### Known limits

- A stolen token works until it expires (60 minutes). There is no logout on the server.
- Login and signup have no rate limit yet (planned for step 10).
- Signup's 409 does reveal that a username or email is taken.
- Email addresses are checked for format but not confirmed by sending mail.

### How it was checked

- 21 automated tests, including forged, unsigned, expired and malformed tokens, and a
  check that the migrations match the models.
- On the running server: full signup, login and promotion, and 10 simultaneous signups
  with the same name, where exactly 1 succeeded and 9 got 409.
- The migration was rolled back and re-applied.

### Try it

1. `make dev`, then open http://localhost:8000/docs
2. Run `POST /auth/signup`
3. Click **Authorize** and log in, then run `GET /auth/me`
4. In a second terminal: `make make-admin EMAIL=you@example.com`
5. Run `GET /auth/me` again: the role is now `admin`, without logging in again

### Interview questions

- *Why hash instead of encrypt?* Encryption can be reversed by whoever has the key. We
  never need the original password, so nobody should be able to recover it.
- *What is the difference between 401 and 403?* 401: we don't know who you are. 403: we
  know, and you aren't allowed.
- *How would you revoke a JWT?* Short expiry plus a refresh token stored in the database,
  or a token version on the user that is checked on each request.
- *Why is a uniqueness check in application code not enough?* Two requests can both check
  before either one inserts. Only the database can enforce it.
