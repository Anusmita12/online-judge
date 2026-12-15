# One-command local dev. Run `make help` to see targets.
.PHONY: help setup dev infra infra-down migrate api test make-admin

help:
	@grep -E '^[a-z-]+:.*## ' Makefile | awk -F':.*## ' '{printf "  make %-12s %s\n", $$1, $$2}'

setup: ## First-time setup: create .env and install backend deps
	@test -f .env || (cp .env.example .env && echo "Created .env from .env.example")
	@grep -q '^JWT_SECRET=.' .env || (echo "JWT_SECRET=$$(openssl rand -hex 32)" >> .env && echo "Added a random JWT_SECRET to .env")
	cd backend && uv sync

infra: ## Start Postgres + Redis in Docker and wait until healthy
	docker compose up -d --wait

infra-down: ## Stop Postgres + Redis (data is kept in Docker volumes)
	docker compose down

migrate: ## Apply database migrations
	cd backend && uv run alembic upgrade head

api: ## Run the FastAPI server with hot reload on :8000
	cd backend && uv run uvicorn app.main:app --reload --port 8000

dev: setup infra migrate api ## Start everything

test: infra ## Run backend tests (uses a separate judge_test database)
	cd backend && uv run pytest -q

make-admin: ## Promote an existing user: make make-admin EMAIL=you@example.com
	cd backend && uv run python -m app.cli make-admin "$(EMAIL)"
