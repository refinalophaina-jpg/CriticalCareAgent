.PHONY: install test test-cov lint lint-fix typecheck format run-cli run-api health check all mock-ag verify-live

install:
	pip install -e ".[dev]"

test:
	python -m pytest tests/ -v

test-cov:
	python -m pytest tests/ -v --cov=criticalcare --cov-report=term-missing

lint:
	ruff check criticalcare/ tests/

lint-fix:
	ruff check --fix criticalcare/ tests/

typecheck:
	python -m mypy criticalcare/

format:
	ruff format criticalcare/ tests/

run-cli:
	criticalcare interactive

run-api:
	uvicorn criticalcare.api.app:app --host 0.0.0.0 --port 8000 --reload

health:
	criticalcare health

mock-ag:
	python scripts/mock_antigravity.py

verify-live:
	ANTIGRAVITY_URL=http://127.0.0.1:8080 python scripts/verify_live_retrieval.py

check: lint typecheck test

all: install check
