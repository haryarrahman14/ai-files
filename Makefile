.PHONY: db langfuse migrate api web test lint

db:  ## Postgres with pgvector on 127.0.0.1:5434
	docker compose up -d --wait

langfuse:  ## self-hosted Langfuse on http://127.0.0.1:3100 (copy .env.example to .env first)
	docker compose --profile langfuse up -d --wait

migrate:  ## create or update the tables (reads apps/api/.env)
	cd apps/api && uv run alembic upgrade head

api:  ## FastAPI on 127.0.0.1:8000 (reads apps/api/.env)
	cd apps/api && uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

web:  ## TanStack Start on localhost:3007
	cd apps/web && pnpm dev

test: db
	cd apps/api && uv run pytest
	cd apps/web && pnpm test

lint:
	cd apps/api && uv run ruff check . && uv run ruff format --check .
	cd apps/web && pnpm check
