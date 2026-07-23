SHELL := /bin/bash

.PHONY: test lint api-test api-migrations web-test web-build verify

test: api-test web-test

api-test:
	cd apps/api && python -m pytest

api-migrations:
	cd apps/api && PHARMAIQ_DATABASE_URL=sqlite:////tmp/pharmaiq-migration-smoke.db alembic upgrade head
	cd apps/api && PHARMAIQ_DATABASE_URL=sqlite:////tmp/pharmaiq-migration-smoke.db alembic downgrade base
	cd apps/api && PHARMAIQ_DATABASE_URL=sqlite:////tmp/pharmaiq-migration-smoke.db alembic upgrade head

web-test:
	cd apps/web && npm test -- --run

web-build:
	cd apps/web && npm run build

lint:
	cd apps/api && python -m ruff check .
	cd apps/api && python -m ruff format --check .
	cd apps/web && npm run lint

verify: lint api-test api-migrations web-test web-build
