.PHONY: bootstrap dev migrate seed test lint security eval

bootstrap:
	python -m pip install -r services/api/requirements.txt -r services/api/requirements-dev.txt
	cd apps/web && npm ci

dev:
	docker compose up --build

migrate:
	cd services/api && alembic upgrade head

seed:
	cd services/api && python -m app.seed

test:
	pytest tests/unit tests/integration tests/security -m "not postgres"
	@echo "Note: Run pytest -m postgres with PostgreSQL + pgvector running to verify RLS."

test-postgres:
	pytest tests/integration/test_rls_postgres.py -m postgres

lint:
	ruff check services/api tests scripts
	mypy services/api/app
	cd apps/web && npm run lint && npm run typecheck

openapi-export:
	python scripts/export_openapi.py

security:
	pip-audit -r services/api/requirements.txt || true
	cd apps/web && npm audit --audit-level=high || true

eval:
	@echo "AI evaluation suite is scheduled for Phase 3 (RAG & AI Gateway)."
