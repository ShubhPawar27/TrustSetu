SHELL := /bin/bash

.PHONY: dev dev-d migrate rollback db-status seed test test-api test-web lint build clean help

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
	python scripts/seed_demo.py

## Run all tests
test: test-api test-web

## Run backend tests
test-api:
	cd services/api && pytest tests/ -v --tb=short

## Run frontend tests
test-web:
	cd apps/web && npm test -- --run --pool=vmThreads

## Lint and type-check everything
lint:
	cd services/api && mypy src/trustsetu
	cd apps/web && npm run lint && npm run type-check

## Production build check
build:
	cd apps/web && npm run build

## Remove Docker volumes and build artifacts (WARNING: destroys local DB data)
clean:
	docker compose down -v
	rm -rf apps/web/node_modules apps/web/dist

## Show help
help:
	@grep -E '^##' Makefile | sed 's/## //'
