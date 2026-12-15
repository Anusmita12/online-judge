# One-command local dev. Run `make help` to see targets.
.PHONY: help setup dev infra infra-down migrate images api worker web test test-web make-admin seed bench

help:
	@grep -E '^[a-z-]+:.*## ' Makefile | awk -F':.*## ' '{printf "  make %-12s %s\n", $$1, $$2}'

setup: ## First-time setup: create .env and install dependencies
	@test -f .env || (cp .env.example .env && echo "Created .env from .env.example")
	@grep -q '^JWT_SECRET=.' .env || (echo "JWT_SECRET=$$(openssl rand -hex 32)" >> .env && echo "Added a random JWT_SECRET to .env")
	cd backend && uv sync
	cd frontend && npm install --no-audit --no-fund

infra: ## Start Postgres + Redis in Docker and wait until healthy
	docker compose up -d --wait

infra-down: ## Stop Postgres + Redis (data is kept in Docker volumes)
	docker compose down

migrate: ## Apply database migrations
	cd backend && uv run alembic upgrade head

images: ## Build the sandbox images (slow the first time only)
	docker build -q --target python -t judge-python sandbox
	docker build -q --target cpp -t judge-cpp sandbox
	docker build -q --target java -t judge-java sandbox

api: ## Run the FastAPI server with hot reload on :8000
	cd backend && uv run uvicorn app.main:app --reload --port 8000

worker: ## Run one judging worker (start more in other terminals to judge in parallel)
	cd backend && uv run python -m app.worker

web: ## Run the website on :3000
	cd frontend && npm run dev

dev: setup infra migrate images ## Start everything
	@$(MAKE) -j3 api worker web

test: infra images ## Run backend tests (uses a separate judge_test database)
	cd backend && uv run pytest -q

test-web: ## Check the frontend: types, lint and unit tests
	cd frontend && npm run typecheck && npm run lint && npm test

make-admin: ## Promote an existing user: make make-admin EMAIL=you@example.com
	cd backend && uv run python -m app.cli make-admin "$(EMAIL)"

seed: infra migrate ## Add ten starter problems (skips the ones already there)
	cd backend && uv run python -m app.cli seed

bench: infra images ## Measure judging speed with 1, 2 and 4 workers
	cd backend && uv run python -m bench.throughput
