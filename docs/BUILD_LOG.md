# Build log

How this online judge was built, one step at a time: what each step adds, why it was
designed that way, how it works, and how to check it.

| Step | What | Status |
|------|------|--------|
| 1 | Project skeleton, docker-compose, health endpoint | Done |
| 2 | Auth: signup, login, JWT, roles | Done |
| 3 | Problems: admin CRUD, list and detail | Done |
| 4 | Test cases (sample and hidden) | Done |
| 5 | Submission endpoint and queue | Done |
| 6 | Worker and sandbox judging | Done |
| 7 | Frontend | Done |
| 8 | Contests and leaderboard | Done |
| 9 | Admin panel | Done |
| 10 | Hardening | Done |
| 11 | Run button, progress, new design, CI | Done |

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

---

## Step 3: Problems

**Goal:** admins can create, edit, publish and delete problems; everyone can browse and
read the published ones.

### New concept: access control by router

A router is a group of routes. The admin check is attached to the whole `/admin/problems`
group instead of to each function, so a route added later is protected by default. This is
the "secure by default" idea: forgetting something should leave a door locked, not open.

### Routes

| Route | Who | What |
|-------|-----|------|
| `GET /problems` | Anyone | Published problems, with `difficulty`, `search`, `limit`, `offset` |
| `GET /problems/{slug}` | Anyone | One published problem |
| `GET /admin/problems` | Admin | All problems, including drafts |
| `POST /admin/problems` | Admin | Create, always as a draft |
| `GET /admin/problems/{id}` | Admin | One problem, including drafts |
| `PATCH /admin/problems/{id}` | Admin | Change only the fields sent |
| `DELETE /admin/problems/{id}` | Admin | Delete |

### Decisions

| Decision | Why | Alternative |
|----------|-----|-------------|
| `is_published` flag (added to the original data model) | A problem needs test cases before users see it, and contest problems must stay secret | Visible as soon as it is created |
| A draft returns 404 to the public, not 403 | 403 would confirm that a secret problem exists | 403 |
| Public address is a `slug` that never changes | Readable, and links survive a title change | Numeric id: simpler, but unfriendly |
| Time and memory limits stored per problem, with upper bounds | Problems differ, and one bad value can't tie up the judge | One global limit |
| PATCH for edits | Send only what changed | PUT: must resend everything, so it is easy to wipe a field |
| `limit`/`offset` pages | Simple, and fine for thousands of problems | Cursor pages: faster for very deep pages, more complex |
| Separate public and admin response shapes | Internal fields can't leak into public pages | One shape with fields hidden by condition |

### Files

- `app/models/problem.py`: the `Problem` table. The database also checks difficulty and
  positive limits, as a second line of defence behind the API's validation.
- `migrations/versions/0002_create_problems.py`: creates the table.
- `app/schemas.py`: `ProblemCreate`, `ProblemUpdate` and the response shapes. Unknown
  fields are rejected, so a typo is an error instead of being ignored.
- `app/api/problems.py`: public routes. Every query filters on `is_published`.
- `app/api/admin_problems.py`: admin routes. `slugify()` makes an address from the title;
  `find_problem()` returns the problem or a 404.
- `app/main.py`: `invalid_data()` turns values Postgres can't store into a 422 instead of
  a 500.

### Details worth knowing

- Pages need a fixed `ORDER BY`. Without one, Postgres may return rows in any order, so
  pages could repeat or skip problems.
- `%` and `_` are wildcards in SQL `LIKE`. Search escapes them, so searching "100%" finds
  exactly that.
- One test reads the route list from the app itself and checks that every `/admin` route
  returns 401 to visitors and 403 to normal users. New admin routes are covered too.

### Known limits

- Search scans every title. That is fine for thousands of problems; beyond that, a trigram
  index would help.
- If two admins edit the same field at once, the last save wins.
- The statement is stored as raw Markdown. The frontend must render it safely (step 7).

### How it was checked

- 47 automated tests in total, 26 of them new.
- On the running server: a normal user was refused (403); an admin created a draft, which
  the public couldn't see (404); after publishing it appeared; after deleting it was gone.

### Try it

1. `make dev`, then open http://localhost:8000/docs and click **Authorize** as an admin
2. `POST /admin/problems` with a title, statement and difficulty
3. `GET /problems`: it isn't listed, because it is a draft
4. `PATCH /admin/problems/{id}` with `{"is_published": true}` (since step 4, the problem
   needs a test case first)
5. `GET /problems`: now it is

### Interview questions

- *How do you make sure no admin route is left unprotected?* The check is on the router,
  and a test goes through every admin route in the app.
- *What is the difference between PUT and PATCH?* PUT replaces the whole resource; PATCH
  changes part of it.
- *Why validate in both the API and the database?* The API gives helpful errors. The
  database protects the data from bugs, scripts and manual edits.
- *What is wrong with offset pages?* Postgres still reads all the skipped rows, and rows
  added or removed between requests can shift the pages.

---

## Step 4: Test cases

**Goal:** each problem has test cases. Samples are shown to users; the others are hidden
and used only for judging.

### New concepts

**One-to-many with a foreign key.** One problem has many test cases, so each test case row
stores a `problem_id`. Postgres refuses an id that doesn't exist, and `ON DELETE CASCADE`
removes the test cases when their problem is deleted.

**Row lock.** "Count the tests, then delete one" is two operations, and another request can
slip in between. `SELECT ... FOR UPDATE` locks the problem's row until the transaction
ends, so a second request that wants the same lock waits its turn.

### Routes

All are under `/admin/problems/{problem_id}/test-cases` and are admin only.

| Route | What |
|-------|------|
| `GET` | List with short previews and lengths |
| `POST` | Add one, hidden unless `is_sample` is true |
| `GET /{id}` | Full input and expected output |
| `PATCH /{id}` | Change only the fields sent |
| `DELETE /{id}` | Delete |

The public `GET /problems/{slug}` now includes `samples`.

### Decisions

| Decision | Why | Alternative |
|----------|-----|-------------|
| A separate table | Edit one test at a time, and filter hidden ones in the query | A JSON list on the problem: rewrites everything on each edit, easy to leak hidden tests |
| Hidden by default | If an admin forgets the flag, nothing leaks | Visible by default |
| Publishing needs at least one test case | With no tests nothing can fail, so everything would be accepted | Trusting admins to remember |
| New problems are always drafts | Follows from the rule above: a new problem has no tests yet | Allowing `is_published` on create, which could never succeed |
| Text stored in Postgres, up to 1 million characters each, 100 tests per problem | One place for all data, simple backups | Files or object storage such as S3: better for very large tests |
| The admin list returns previews | 100 full tests could be about 200 MB | Returning everything |

### Files

- `app/models/test_case.py`: the `TestCase` table.
- `migrations/versions/0003_create_test_cases.py`: creates it, with an index on `problem_id`.
- `app/api/admin_test_cases.py`: the routes above. `find_test_case()` also checks that the
  test belongs to the problem in the address.
- `app/api/admin_problems.py`: `find_problem(lock=True)` takes the row lock, and
  `update_problem()` enforces the publish rule.
- `app/api/problems.py`: loads samples with `is_sample` in the query, so hidden tests never
  reach the public code at all.
- `app/schemas.py`: the test case shapes. `PatchModel` now holds the update rules shared by
  problems and test cases.

### Details worth knowing

- Windows line endings are converted on save. Otherwise a stray `\r` in the expected output
  could fail a correct program.
- Expected output must contain something visible, or a program that prints nothing could pass.

### Known limits

- Each test has exactly one correct answer. Problems with several valid answers would need
  a custom checker program.
- Editing tests doesn't re-judge earlier submissions.
- The size limit is checked after the request body is read. Capping the body itself is
  planned for step 10.

### How it was checked

- 66 automated tests in total, 19 of them new, including one that looks for hidden text
  anywhere in the public responses.
- On the running server, 25 times: both remaining tests of a published problem were deleted
  at the same moment. Exactly one delete succeeded each time.
- 10 simultaneous adds with 98 of 100 places used: exactly 2 succeeded.

### Try it

1. `make dev`, open http://localhost:8000/docs and click **Authorize** as an admin
2. Create a problem and note its `id`
3. Try to publish it: refused with 409
4. `POST .../test-cases` with `{"input": "1 2", "expected_output": "3", "is_sample": true}`
5. Add another without `is_sample`, then publish
6. `GET /problems/{slug}`: only the sample is there

### Interview questions

- *How do you make sure hidden tests never leak?* They are hidden by default, the public
  query filters them out in the database, the public response shape has only samples, and a
  test searches the responses for hidden text.
- *What is a race condition? Give an example.* Two requests each see two tests left, and
  each deletes one, leaving none. Locking the problem row makes them take turns.
- *Why index the foreign key?* Postgres doesn't do it automatically, and without it, finding
  one problem's tests means scanning every test in the table.
- *When would you move test data out of Postgres?* When tests reach many megabytes. Object
  storage is cheaper for big files, and workers can cache them.

---

## Step 5: Submissions and the queue

**Goal:** a logged-in user can submit code. The API saves it, queues it for judging and
answers immediately. Judging itself comes in step 6.

### New concept: a job queue

Judging takes seconds and runs untrusted code, so it must not happen inside a web request.
The API puts a job on a queue and a separate worker process takes it. A burst of
submissions makes the queue longer, not the website slower, and more workers can be added
without touching the API.

### Flow

```
POST /problems/{slug}/submissions
  → save to Postgres as "queued" → push the id to Redis → 202 with the submission

Worker (step 6):   [pending] → claim → [processing] → judge → save verdict → finish
Browser:           GET /submissions/{id} every second or so until status is "done"
```

### Routes

| Route | Who | What |
|-------|-----|------|
| `POST /problems/{slug}/submissions` | Logged in | Submit code to a published problem |
| `GET /submissions` | Logged in | Your own history, newest first; `problem` filters by slug |
| `GET /submissions/{id}` | Owner or admin | One submission, with its code |

### Why a small queue on Redis lists

| Option | For | Against |
|--------|-----|---------|
| **Redis lists (chosen)** | About 20 lines, no hidden behaviour, full control over retries | Retry and crash recovery are ours to write (step 10) |
| RQ | Retries built in, popular, simple | Hides the part worth understanding; a judge needs its own retry rules |
| Celery | Schedules, workflows, many brokers | A lot of setup for one kind of job |

For an ordinary product with many kinds of background jobs, RQ or Celery would be the
better choice.

### Decisions

| Decision | Why | Alternative |
|----------|-----|-------------|
| The job is only the submission id | Postgres stays the single source of truth; losing Redis loses no code | Putting the code in the job: two copies that can disagree |
| Claiming moves the job to a "processing" list | If a worker dies, the job can still be found | A plain pop, where the job vanishes with the worker |
| Save to Postgres first, then queue | A fast worker could otherwise look for a row that isn't there yet | Queue first |
| If queueing fails, delete the row and return 503 | Better an honest error than "queued" forever | Keep the row and have a background task re-queue it |
| `status` and `verdict` are separate | Where it is in the pipeline and how it went are different questions | One combined column |
| Extra verdict `internal_error` | When the judge breaks, the user's code must not be blamed | Reporting it as a runtime error |
| 202 rather than 201 | It says the work has been accepted but isn't finished | 201, also reasonable |

### Files

- `app/models/submission.py`: the table. The database enforces that a verdict exists
  exactly when the status is `done`.
- `migrations/versions/0004_create_submissions.py`: creates it. The index on
  `(user_id, id)` serves "my submissions, newest first" directly.
- `app/job_queue.py`: `JobQueue` with three operations: `enqueue`, `claim` and `finish`.
  `claim` uses `BLMOVE`, one atomic Redis command, so two workers can't take the same job.
- `app/api/submissions.py`: the routes.
- `app/api/admin_problems.py`: deleting a problem that has submissions now gives 409.

### Details worth knowing

- **At-least-once delivery.** A job may arrive twice, or for a submission that was removed.
  Exactly-once can't be guaranteed across two systems, so the worker has to cope with both.
- **Two systems can't be updated as one.** If the API dies between saving and queueing, the
  submission stays `queued` with no job. Step 10 adds a sweep that re-queues these.
- Someone else's submission gives 404, not 403, so nobody can probe which ids exist.
- `lazy="raise"` on the problem relationship turns an accidental query per row (the "N+1"
  problem) into an error instead of a slow page.

### Known limits

- Nothing is judged yet, so submissions stay `queued`.
- There is no limit on how fast someone can submit (step 10).
- Jobs left on "processing" by a dead worker are not retried yet (step 10).

### How it was checked

- 85 automated tests in total, 19 of them new.
- On the running server: 200 submissions, 10 at a time, with 4 stand-in workers. Every job
  was claimed exactly once, and no worker got a job before its row was visible.
- With Redis unreachable: 503 in 0.2 seconds, and no submission left behind.

### Try it

1. `make dev`, open http://localhost:8000/docs and log in
2. You need a published problem (see step 4)
3. `POST /problems/{slug}/submissions` with `{"language": "python", "code": "print(3)"}`
4. See the waiting job: `docker compose exec redis redis-cli lrange judge:pending 0 -1`
5. `GET /submissions`: the status is `queued`

### Interview questions

- *Why use a queue at all?* Judging is slow, risky and comes in bursts. A queue keeps the
  API fast and lets judging scale separately.
- *What happens if a worker crashes halfway?* The job is still on the processing list, so
  it can be found and retried.
- *At-least-once or exactly-once?* At-least-once, with a worker that can safely handle the
  same job twice.
- *What if Postgres succeeds and Redis fails?* This is the dual-write problem. Here the row
  is removed and the user told to retry, and a sweep covers crashes. A stricter solution is
  the outbox pattern: write the job in the same database transaction, then copy it to Redis.

---

## Step 6: Worker and sandbox

**Goal:** a worker takes submissions from the queue, runs the code safely against every
test, and saves one of the verdicts. Python, C++ and Java are supported.

### New concept: a sandbox

Submitted code is untrusted. It may loop forever, use all the memory, or try to read files
and reach the network. A container is a normal Linux process with a restricted view
(*namespaces*: its own files, processes and network) and hard limits (*cgroups*: memory,
processes and CPU). The kernel enforces both, whatever the program does.

### Flow

```
claim job → mark "running" → start container → compile
  → for each test, samples first:
       supervisor runs the program with the test input, measures CPU time and memory
       worker compares the output, outside the container
       stop at the first failure
  → remove container → save verdict → finish job
```

### The limits

| Threat | Defence |
|--------|---------|
| Endless loop | CPU time limit, counted for the whole container |
| Sleeping forever | Wall time limit: twice the CPU limit plus 1 second |
| Using all memory | Memory limit, no swap |
| Fork bomb | At most 64 processes |
| Network access | No network at all |
| Writing to disk | Read-only filesystem, except a 64 MB temp dir held in memory |
| Gaining privileges | Not root, no capabilities, `no-new-privileges`, Docker's default seccomp filter |
| Endless output | Stopped at 16 MB |
| Reading the expected answers | They are never sent into the container |
| Leaking hidden tests through error messages | Error text is shown only for sample tests |
| Processes left behind for the next test | Everything is killed between tests |

### Decisions

| Decision | Why | Alternative |
|----------|-----|-------------|
| One container per submission | Starting one takes far longer than running a test | One per test: cleaner separation, much slower |
| A small C supervisor inside the container | Measures only the program, and needs nothing installed | Timing from outside, which includes Docker's own overhead |
| The limit is on CPU time, not wall time | A busy machine doesn't fail a correct program | Wall time only: simple, but unfair under load |
| Each container is pinned to one CPU core | See "Problems hit" | `--cpus=1` |
| Stop at the first failed test | Faster, and one failure decides the verdict | Run all tests, for partial scores |
| Compare line by line, ignoring spaces at line ends | Forgives invisible differences, but not wrong formatting | Exact match, or comparing words only |
| Ordinary `docker` commands | Same commands as in a terminal, easy to debug | Docker's Python library |

### Files

- `sandbox/runner.c`: the supervisor. `hold` keeps the container alive and cleans up dead
  processes. `run` starts one program, enforces its limits and reports what it used.
- `sandbox/Dockerfile`: one image per language.
- `app/judge/languages.py`: how to compile and run each language.
- `app/judge/sandbox.py`: starts the container with every restriction, and runs programs in
  it. Knows nothing about verdicts.
- `app/judge/verdicts.py`: `outputs_match()` and `decide()`. Pure functions, so every rule
  is tested without Docker.
- `app/judge/judge.py`: compile, run the tests, build the outcome.
- `app/worker.py`: the loop. `judge_submission()` skips unknown and finished submissions,
  because a job can arrive twice.
- `migrations/versions/0005_add_judging_details.py`: adds `failed_test` and `message`.

### Problems hit

**A fork bomb froze the judge.** It was found by a test that attacks the sandbox. The
program was stopped only sometimes; otherwise the worker waited until it gave up. There
were three causes, each hidden behind the one before:

1. After a timeout, the supervisor killed only the main process, and its 60 children kept
   fighting over memory. Now it kills everything at once.
2. The supervisor reopened a kernel file on every check. That needs a little memory, and
   there was none. Now it opens the files once, at the start.
3. The real culprit: `--cpus=1` is a time *budget*. The fork bomb overspent it inside the
   kernel, so Linux paused the whole container, supervisor included. Pinning to one core
   has no budget to overspend.

After the fix, 60 out of 60 fork bombs were contained in under half a second. As a last
resort, the worker also gives up if no report arrives. (At first it then blamed the program,
which was a mistake: see step 11.)

**A second writable place.** A test that tries to write in every folder found
`/dev/mqueue`, which the read-only setting doesn't cover. It is now blocked.

### How safe is it, honestly?

Good enough for running it locally and for people you know. **Not enough for a public site
open to strangers.**

- Containers share one Linux kernel. A kernel bug could let a program escape. On a Mac it
  would land in Docker's Linux VM rather than on the Mac, but that VM holds the database.
- The worker can control Docker, which is equal to root on that VM.
- The program and the supervisor run as the same user. A program can kill the supervisor,
  which only fails its own run.

For a public service: a second wall such as gVisor or Firecracker, judging on separate
machines that hold no data, and regular kernel updates.

### Known limits

- Times vary by a few milliseconds between runs, and more on a busy machine.
- All languages get the same time limit, though Python is slower. Many judges give slower
  languages extra time.
- Java's memory figure includes the JVM itself (about 40 MB). It gets 128 MB extra for this.
- Each test costs about 0.1 seconds of Docker overhead.
- If a worker dies while judging, its submission stays `running` until step 10.

### How it was checked

- 151 automated tests in total, 66 of them new: every verdict in every language (18
  combinations), the verdict rules, and 13 kinds of hostile behaviour.
- Live, with two workers: 18 of 18 submissions got the right verdict.
- Ctrl+C while judging: the worker finished that submission, saved it, then stopped.

### Try it

1. Restart `make dev`, so the worker starts too
2. With a published problem, submit code as in step 5
3. `GET /submissions/{id}`: within a few seconds the status is `done`, with a verdict
4. Submit `while True: pass` and watch it get `time_limit_exceeded`

### Interview questions

- *How do you run untrusted code safely?* In layers: isolation (namespaces), limits
  (cgroups), fewer privileges, no network, and no secrets inside. No single layer is trusted.
- *Container or virtual machine?* Containers share the host's kernel, so they are light but
  a weaker wall. A VM has its own kernel. Firecracker gives each job a tiny VM.
- *How do you tell a memory failure from a crash?* Both end with a killed process. The
  kernel counts out-of-memory kills per container, so the supervisor compares that count
  before and after.
- *CPU time or wall time?* CPU time for the limit, because it's fair on a busy machine. Wall
  time as well, or a sleeping program would never be stopped.
- *Tell me about a hard bug.* The fork bomb above: found by an attack test, and explained by
  reading the kernel stack of the stuck process.

---

## Step 7: Frontend

**Goal:** a website where people sign up, read problems, write code in a proper editor,
submit, and watch the verdict arrive.

### New concept: server and client components

In Next.js, a page is built on the server by default and arrives as finished HTML. Parts
marked `"use client"` also run in the browser. Rule used here: **read on the server,
interact in the browser.** Lists and statements are server components; the editor, forms and
live verdict are client components.

### How a request travels

```
Reading a page:  browser → Next.js page → FastAPI (with the token from the cookie) → HTML
Submitting:      browser → /api/... (Next.js) → same request to FastAPI, token added → JSON
Live verdict:    browser asks /api/submissions/{id} every 0.7 s until status is "done"
```

### Pages

| Address | What |
|---------|------|
| `/problems` | List with search, difficulty filter and pages |
| `/problems/[slug]` | Statement and samples, editor, live verdict, your latest submissions |
| `/submissions` | Your history |
| `/submissions/[id]` | One submission with its code and error message |
| `/login`, `/signup` | Accounts |

### Decisions

| Decision | Why | Alternative |
|----------|-----|-------------|
| Token in an `httpOnly` cookie | JavaScript can't read it, so a malicious script can't steal it | `localStorage`: simple, but any script on the page can read it |
| Next.js forwards API calls | Keeps the token on the server, and the browser sees one address, so no CORS setup | The browser calling FastAPI directly |
| Polling for verdicts | Verdicts take seconds; it survives reconnects and needs no extra server code | WebSockets: worth it when updates are constant |
| Filters in the address | Back button, bookmarks and sharing just work | Keeping them in page state |
| Unsent code saved in the browser | A refresh or expired login doesn't lose work | Saving drafts in the database |
| The editor is served by us | Works offline; no outside code on our pages | The default, which loads it from a CDN |
| Next.js Cache Components turned off | Nearly every page depends on who is logged in | On, as in the template: more to learn, little to gain here |

### Files

- `app/api/session/route.ts`: login and logout. Swaps a password for a token and sets the
  cookie.
- `app/api/[...path]/route.ts`: forwards everything else to FastAPI.
- `lib/server-api.ts`: `apiGet()` and `getUser()` for server components.
- `lib/session.ts`: `safeNextPath()` and `isSameOrigin()`, the security checks. Pure
  functions, so they are easy to test.
- `lib/use-submission.ts`: the polling. Waits for each answer before asking again, slows
  down after a while, and keeps trying if the connection drops.
- `lib/drafts.ts`: starter code and saved drafts.
- `components/workspace.tsx`: the editor, language menu and submit button.
- `components/result-panel.tsx`: the live verdict, shared by two pages.

### Security details

- **CSRF.** Browsers send cookies automatically, so another site could try to submit as the
  user. Every request that changes something must come from our own address (checked with
  the `Origin` header), and the cookie is `SameSite=Lax`.
- **XSS.** Statements are Markdown. Raw HTML in them is shown as text and never run. Tested
  with a planted `<script>`.
- **Open redirect.** `/login?next=...` only follows paths on this site.
- None of this replaces the API's own checks. FastAPI still decides who may do what.

### Problems hit

- **A correct solution was judged "Wrong answer".** The page kept a copy of the code in React
  state, which updates a moment after typing. Pasting and pressing ⌘Enter at once sent the
  old version. Now the code is read from the editor when submitting. Lesson: keep one
  source of truth.
- **"Try again" did nothing.** On the error page, `reset` redraws without loading the data
  again; `retry` is the one that reloads. Found by starting the API while the error page was
  open.

### Known limits

- The login lasts a limited time (60 minutes at first, 12 hours since step 8). Drafts
  survive logging in again.
- `npm audit` reports DOMPurify, a library inside the editor. The flaw is in a template mode
  that isn't used here, and the suggested fix is an older editor. Check again on updates.
- The unit tests cover the helper functions. Pages were checked by hand in a browser.

### How it was checked

- 6 frontend unit tests, type checks, lint and a production build.
- In a real browser: signup, login, submitting, verdicts with error text, switching
  languages, drafts after a refresh, dark and light mode, and phone size.
- Requests from another site (403), an invalid login, odd addresses, and the API being down.

### Try it

1. `make dev`, then open http://localhost:3000
2. Sign up, open a published problem, write a solution and press ⌘Enter

### Interview questions

- *Why not keep the token in localStorage?* Any script on the page can read it, so one XSS
  bug gives away the account. An `httpOnly` cookie can't be read by scripts.
- *Then why worry about CSRF?* Because cookies are sent automatically. `SameSite` and the
  `Origin` check cover that.
- *Polling or WebSockets?* Polling for a result that arrives once within seconds. WebSockets
  or server-sent events when many updates keep coming.
- *What is the difference between server and client components?* Server components run only
  on the server and send HTML. Client components also run in the browser, for interaction.

---

## Step 8: Contests and the live leaderboard

**Goal:** admins schedule a contest; people join, solve its problems inside a time window,
and follow a live leaderboard.

### New concept: derived data

The leaderboard isn't stored. It is worked out from the submissions on every request.

The original plan had a table of leaderboard entries. The trouble is that several workers
judge at once, so verdicts arrive out of order. Suppose a second try is accepted before the
first try turns out to be wrong: a stored score would need correcting, and every such case
is a possible bug. Working it out from the source is always right, whatever the order.

The price is work on each request. Measured with 1,000 people and 20,000 submissions: about
130 ms.

### Rules (ICPC style)

- More problems solved ranks higher. Ties are broken by lower penalty.
- Penalty of a solved problem: minutes from the contest start to the accepted submission,
  plus 20 for each wrong try before it. Unsolved problems cost nothing.
- Compilation errors and judge errors are free.
- Equal results share a rank, and the next is skipped: 1, 1, 3.
- What counts is when you submitted, not when it was judged.

### Who sees what

| | Before | During | After |
|---|---|---|---|
| Problems | Admins | People who joined | Everyone |
| Submitting | – | People who joined | – |
| Joining | Yes | Yes | – |
| Standings | Everyone | Everyone, problems shown only as letters | Everyone |

### Routes

| Route | What |
|-------|------|
| `GET /contests`, `GET /contests/{id}` | List, and one contest |
| `POST /contests/{id}/join` | Join |
| `GET /contests/{id}/problems/{slug}` | A problem, if you may see it |
| `POST /contests/{id}/problems/{slug}/submissions` | Submit for the contest |
| `GET /contests/{id}/standings` | The leaderboard |
| `/admin/contests` | Create, edit, publish, delete |
| `PUT /admin/contests/{id}/problems` | Set the list of problems, in order |

### Decisions

| Decision | Why | Alternative |
|----------|-----|-------------|
| Leaderboard worked out on request | Always right, even with verdicts out of order | A stored table, or a Redis sorted set: faster to read, hard to keep correct |
| A contest submission is a normal submission with a `contest_id` | Queue, worker and sandbox need no changes | A separate table and pipeline |
| Contests can use unpublished problems | Nobody can see them early | Publishing at the start by a timer, which could fail |
| The start, problems and visibility lock once it begins | Changing them would change results people already earned | Trusting admins to be careful |
| The end can still be moved while it runs | To make up for an outage | Locking everything |
| The leaderboard refreshes every 5 seconds by polling | Same simple approach as verdicts | WebSockets |
| Logins last 12 hours instead of 60 minutes | Nobody is logged out mid-contest. The `httpOnly` cookie limits the risk | Refresh tokens: safer, more to build |

### Files

- `app/standings.py`: the ranking, as pure functions. Tested without a database.
- `app/models/contest.py`: contests, their problems, and who joined.
- `app/models/submission.py`: two foreign keys make the database itself refuse a contest
  submission for a foreign problem, or by someone who didn't join.
- `app/api/contests.py`: `may_see_problems()` is the one place that decides who sees them.
- `app/api/admin_contests.py`: managing contests. `is_locked()` decides what may change.
- `frontend/components/countdown.tsx`: counts on from the server's time, and reloads the
  page when the contest starts or ends.
- `frontend/components/standings-table.tsx`: the live leaderboard. Pauses in hidden tabs and
  stops once the result is final.
- `frontend/components/problem-view.tsx`: the problem page, now shared by practice and
  contests.

### Details worth knowing

- **One clock reading.** The time that decides whether a submission is in time is also saved
  as its submission time, so the two can't disagree.
- **Never trust the visitor's clock.** The API sends its own time with each contest, and the
  countdown runs from that.
- **Time zones.** Times must include a zone when a contest is created, are stored as exact
  moments, and are shown in the reader's own zone.
- Results are final only when the contest has ended *and* nothing is still being judged.

### Known limits

- With hundreds of people watching, the leaderboard should be cached for a few seconds, so
  it is worked out once instead of once per viewer.
- A late joiner's penalty still counts from the contest start.
- Nothing stops people from sharing answers or using two accounts.

### How it was checked

- 33 new automated checks: 9 backend tests for the ranking, 21 for contest rules, and 3 for
  the frontend helpers.
- A real contest in the browser against two scripted rivals: the page opened by itself at
  the start, the leaderboard updated live, and submitting closed by itself at the end.
- Someone who hadn't joined couldn't reach the problems by any address.

### Interview questions

- *Why not store the leaderboard?* It is derived data. Storing it means keeping two things in
  step, and verdicts arrive out of order. Store it only when measurements say you must.
- *How would you scale it?* First a short cache. Then update one row per verdict, and
  rebuild from the submissions if anything looks wrong.
- *How do you stop people seeing the problems early?* One function decides, on the server,
  from the server's clock. The page only shows what the API allowed.
- *What if a submission arrives in the last second?* Its arrival time counts, not when the
  judge gets to it.

---

## Step 9: Admin panel

**Goal:** admins manage problems, test cases and contests from the website, without the API
docs page.

### New concept: defence in depth

The admin pages return "not found" to everyone else, and the menu link is hidden. That is
only for convenience: anyone can call an API directly, so FastAPI checks every request
again. A hidden button is not security. Two layers mean one mistake isn't enough.

### Pages

| Address | What |
|---------|------|
| `/admin/problems` | All problems, including drafts, with search |
| `/admin/problems/new`, `/admin/problems/[id]` | Edit, preview, publish, delete, and manage tests |
| `/admin/contests` | All contests |
| `/admin/contests/new`, `/admin/contests/[id]` | Times, description, problem order, publish |

### Decisions

| Decision | Why | Alternative |
|----------|-----|-------------|
| Hand-written forms on our own API | The API's rules always apply, such as "no publishing without tests" | A generated admin such as SQLAdmin: quicker, but it writes straight to the tables |
| Every page checks the role, not only the layout | Next.js doesn't run a layout again when moving between its pages | One check in the layout, which can be stale |
| Deleting takes two clicks | One slip can't delete a problem | A browser pop-up |
| Big tests are loaded from a file | Pasting a megabyte is painful | Text boxes only |
| Dates are shown in the admin's time zone and sent as exact moments | "18:00" alone is ambiguous | Making admins think in UTC |

### Files

- `frontend/lib/get-admin.ts`: loads admin data, and turns everyone else away.
- `frontend/lib/client-api.ts`: `send()`, which gives back either data or a readable error.
- `frontend/components/admin/`: the forms. `contest-form.tsx` converts the dates.

### Problems hit

- **Saving a contest's problems failed with 405.** The step 7 forwarder passed on GET, POST,
  PATCH and DELETE, but not PUT, which nothing had needed before. The API's tests couldn't
  catch it, because the fault was between the two. Only using the real page showed it.

### How it was checked

- In the browser: create a problem, be refused when publishing without tests, add a test,
  publish, be refused when deleting the last test; then the same for a contest, including an
  end before its start. 18:00 in India was stored as 12:30 UTC.
- Guests and normal users get 404 on every admin page, and 403 from the API.
- Unit test for the date conversion in three time zones.

### Interview questions

- *Is hiding the admin link enough?* No. The server must check every request, because the
  browser is under the user's control.

---

## Step 10: Hardening

**Goal:** stay up when someone sends too much, and lose nothing when a part fails.

### Limits

| What | Limit | Why |
|------|-------|-----|
| Submissions | 10 per minute per user | Judging is the most expensive thing a user can ask for |
| Logins | 10 per minute per account name | Slows down password guessing |
| Request size | 512 KB, or 16 MB for admins | A huge request can't fill the server's memory |

The counters live in Redis, so several API processes share them. If Redis is down, logging
in still works without the limit (better than locking everyone out), but submitting doesn't,
since there is no queue anyway.

### New concept: heartbeats

How can you tell that a worker has died? A fixed timeout is a poor answer, because judging
takes from one second to many minutes. Instead, a working worker renews a note in Redis
every 5 seconds, and the note expires after 20. No note means nobody is working on it.

### What happens when something fails

| Failure | What happens |
|---------|--------------|
| Worker dies while judging | The heartbeat expires; another worker queues the job again |
| API dies after saving, before queueing | The sweeper finds it in Postgres and queues it |
| Redis loses its data | The same: Postgres knows what is unfinished |
| Redis or Postgres restarts | Workers keep trying and carry on |
| Docker stops | The worker waits for it, and tries the job again |
| A submission kills every worker | After 3 tries it becomes `internal_error` |
| Two workers judge the same submission | The first verdict stays |

The **sweeper** runs inside every worker, and a lock in Redis lets one of them do it every 15
seconds. The guiding rule: queueing a job once too often is harmless, because workers skip
finished ones. Losing a job is not.

### Decisions

| Decision | Why | Alternative |
|----------|-----|-------------|
| Heartbeat | Works for short and long jobs alike | A fixed timeout: too short interrupts honest jobs, too long makes people wait |
| Tries are counted before judging starts | A worker that dies can't count afterwards | Counting failures |
| Fixed-window rate limit | Two Redis commands; up to double at the turn of a minute is fine here | Sliding window: exact, but more memory and code |
| Moving a job back is one Lua script | Redis runs it as a single step, so the job can't vanish halfway | Two commands, with a gap between them |
| The sweeper lives in the workers | No extra process to run and watch | A separate scheduler |

### Files

- `app/rate_limit.py`: `RateLimiter.check()` counts, and answers 429 with `Retry-After`.
- `app/body_limit.py`: counts the bytes that really arrive, since the declared size can lie.
- `app/recovery.py`: `sweep()` finds lost submissions; `Heartbeat` shows that work goes on.
- `app/job_queue.py`: new operations: `beat`, `put_back`, `abandoned`, `may_sweep`.
- `app/worker.py`: retries, the limit of 3 tries, and surviving lost connections.
- `migrations/versions/0007_count_judging_attempts.py`: adds `attempts`.
- `frontend/next.config.ts`: security headers.

### Known limits

- A dead worker's submission waits about 40 seconds before it is judged again.
- Sign-ups aren't rate limited. That needs the visitor's address, which the API doesn't see
  behind Next.js. A public site would do it in the reverse proxy.
- Someone who knows your username can use up your 10 login tries for that minute.
- A killed worker leaves its container behind until the container's own time limit ends it.

### How it was checked

- Automated tests for each limit and each kind of recovery.
- On the running system, a worker was killed with `kill -9` while judging: its submission was
  accepted 43 seconds later, on the second try.
- Redis and then Postgres were restarted while submissions were being judged: all 18 got
  the right verdict, and the worker kept running.
- A submission saved without ever being queued was found and judged.
- A worker that couldn't reach Docker waited, and a healthy one finished the job.

### Interview questions

- *What happens if a worker crashes halfway?* Its heartbeat stops, the sweeper puts the job
  back, and another worker judges it. If that keeps happening, it stops after 3 tries.
- *Couldn't a job be judged twice?* Yes, and that's fine: judging changes nothing else, and
  the first verdict stays. This is at-least-once delivery with an idempotent worker.
- *Why not exactly-once?* A worker can always die between finishing the work and saying so.
  Nobody can tell that apart from not finishing, so you either risk repeating or losing it.

---

## Starter problems

`make seed` adds ten original problems (3 easy, 4 medium, 3 hard), so the site isn't empty.

| Problem | Level | Idea |
|---------|-------|------|
| The Busiest Moment | Easy | Running total |
| The Missing Page | Easy | Sum of 1 to n |
| Warm Spell | Easy | One pass over the list |
| Boxes in Boxes | Medium | Stack |
| Coffee Budget | Medium | Sliding window |
| Enough Rooms | Medium | Sorting events |
| Island Survey | Medium | Flood fill on a grid |
| One Free Road | Hard | Dijkstra on two copies of the map |
| Festival Plan | Hard | Dynamic programming with binary search |
| Class Photo | Hard | Counting pairs out of order with merge sort |

**How do you know the expected answers are right?** They aren't typed in by hand. A reference
solution works them out, and a test compares it with a second, much simpler solution on 300
small random inputs per problem. Two different methods rarely make the same mistake. This is
called *differential testing*, or stress testing in competitive programming.

The reference solutions were also submitted to the real judge: all ten pass, using at most
about a tenth of the time limit in Python. Slow solutions to Coffee Budget, Festival Plan and
Class Photo run out of time, as intended.

The solutions are in `backend/app/seed_problems.py`, so anyone who reads the repo can find
them. For a real contest, keep the problems out of a public repo.

Loading is safe to repeat: problems that already exist are skipped, even if edited since.

---

## Step 11: Run button, progress, design and CI

**Goal:** what people expect from such a site, a look of its own, and proof that it works.

### New concept: throwaway data

Pressing **Run** tries code on the samples or your own input. That isn't a submission, so it
doesn't belong in Postgres. Runs live only in Redis and expire after 10 minutes.

```
POST /problems/{slug}/runs → job in Redis → worker's second thread → result in Redis
Browser: GET /runs/{id} every half second until the result is there
```

| | Submission | Run |
|---|---|---|
| Stored in | Postgres | Redis, 10 minutes |
| Tests | Hidden ones too, stops at the first failure | Samples or own input, always all |
| If lost | Found and judged again | Press Run again |
| Queue | Main queue | Its own, so it never waits behind judging |

### What was added

- **Progress:** each problem shows whether you solved or tried it, its topics, and how many
  submissions were accepted. The list can be filtered by topic and progress.
- **Profiles** at `/users/{name}`: solved problems by difficulty. Public, so no email address,
  and no problems that aren't published.
- **CI:** GitHub runs every test on each push, with real sandboxes.
- **Benchmark:** `make bench` measures judging speed in its own database.

### The design

At ICPC contests each problem has a colour, and a team gets a balloon of that colour for
solving it. So here each problem has its own balloon: filled when solved, an outline when
tried. The home page ties them all into one bunch, and the leaderboard uses them too.
Everything else is black and white, so colour always means something.

### Decisions

| Decision | Why | Alternative |
|----------|-----|-------------|
| Runs in Redis with an expiry | Nothing to clean up, and Postgres keeps only what matters | A table plus a clean-up job |
| A second thread in each worker for runs | Trying code stays quick while submissions are judged | One queue with priorities |
| Topics as a Postgres array | Short labels with no data of their own | A tags table and a join table |
| One query for a whole page of progress | The page costs the same for 1 or 100 problems | One query per problem (the "N+1" problem) |
| Topics hidden until asked for, and never shown in a contest | They can give away the idea | Always visible |
| Balloon colour worked out from the address | Always the same, nothing to store | A colour column |
| The bunch is laid out like sunflower seeds | Even spacing for any number of balloons | Fixed positions |

### Files

- `app/runs.py`: `RunStore`, the queue and results of runs. `app/api/runs.py`: the routes.
- `app/judge/judge.py`: `compiled()` now prepares the sandbox for both `judge()` and
  `try_out()`.
- `app/api/problems.py`: counts and progress. `app/api/users.py`: profiles.
- `frontend/lib/balloon.ts`: colours and layout. `frontend/components/balloon.tsx`: drawing.
- `frontend/components/run-panel.tsx`: results of a run. Correct samples are folded up.
- `.github/workflows/ci.yml`: CI. `backend/bench/throughput.py`: the benchmark.

### Problems hit

- **An old login locked people out of public pages.** If the account behind a saved login was
  deleted, even the problem list answered 401. On public pages, a bad login now counts as no
  login. Found because the test browser still had a login from a deleted test account.

- **A correct solution was judged "Time limit exceeded" after 0 ms.** It happened once in
  hundreds of submissions, and only the benchmark noticed, because it checks that everything
  is accepted. With 8 workers and 8 other programs hogging the CPU, it happened again. The
  cause was the last resort from step 6: if no report came in time, it blamed the program. But
  Docker can simply be slow on a busy machine. Now a missing report counts as the judge's
  failure, so the submission is judged again. And a program that runs out of clock time without
  using up its CPU time gets a second try. The rule: *never blame a program without a
  measurement.*

### Speed

| Workers | Submissions judged per minute |
|---|---|
| 1 | 32 |
| 2 | 58 |
| 4 | 77 |

Measured with `make bench` on a MacBook Air (Apple M1) with Docker Desktop: 40 Python submissions
to the ten starter problems, each with 7 to 10 tests. Numbers vary by some percent per run.

The program itself is a small part of this: each test costs about 0.2 seconds for Docker to
start a process in the container. To go faster, the supervisor could run all tests in one go.

### Interview questions

- *Why isn't a run just a submission with a flag?* They need different guarantees. A
  submission must never be lost; a run is worthless after a few minutes.
- *Tell me about a bug that was hard to reproduce.* The false time limit above: rare, only under
  load, and found by a benchmark that checks its own results.
- *Why doesn't four times the workers give four times the speed?* They share one machine, and
  one Docker service that starts every process.

---

## What I would do next

1. **A stronger sandbox** (gVisor or Firecracker) and separate judging machines, before any
   stranger could submit.
2. **A short cache for the leaderboard**, for contests with hundreds of viewers.
3. **Browser tests in CI.** Several of the bugs above appeared only in a real browser.
4. **Custom checkers**, for problems with more than one right answer.
