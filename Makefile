# One-command local dev. Run `make help` to see targets.
.PHONY: help setup dev infra infra-down api test

help:
	@grep -E '^[a-z-]+:.*## ' Makefile | awk -F':.*## ' '{printf "  make %-11s %s\n", $$1, $$2}'

setup: ## First-time setup: create .env and install backend deps
	@test -f .env || (cp .env.example .env && echo "Created .env from .env.example")
	cd backend && uv sync

infra: ## Start Postgres + Redis in Docker and wait until healthy
	docker compose up -d --wait

infra-down: ## Stop Postgres + Redis (data is kept in Docker volumes)
	docker compose down

api: ## Run the FastAPI server with hot reload on :8000
	cd backend && uv run uvicorn app.main:app --reload --port 8000

dev: setup infra api ## Start everything

test: ## Run backend tests
	cd backend && uv run pytest -q
