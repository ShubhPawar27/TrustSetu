SHELL := /bin/bash

.PHONY: dev migrate rollback seed test test-api test-web lint build clean help

## Start the full Docker development stack
dev:
	docker compose up --build

## Start in background
dev-d:
	docker compose up --build -d

## Run database migrations (Alembic)
migrate:
	docker compose exec api alembic upgrade head

## Roll back one migration
rollback:
	docker compose exec api alembic downgrade -1

## Show current migration status
db-status:
	docker compose exec api alembic current

## Load fictional demo data (development only)
seed:
	docker compose exec api python scripts/seed_demo.py

## Run all tests
test: test-api test-web

## Run backend tests
test-api:
	docker compose exec api pytest services/api/tests/ -v --tb=short

## Run frontend tests
test-web:
	docker compose run --rm web pnpm test --run

## Lint and type-check everything
lint:
	docker compose exec api ruff check src/
	docker compose exec api mypy src/trustsetu
	docker compose run --rm web pnpm lint
	docker compose run --rm web pnpm tsc --noEmit

## Production build check
build:
	docker compose run --rm web pnpm build

## Remove Docker volumes and node_modules (WARNING: destroys local DB data)
clean:
	docker compose down -v
	rm -rf apps/web/node_modules apps/web/dist

## Show help
help:
	@grep -E '^##' Makefile | sed 's/## //'
