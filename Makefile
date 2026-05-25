.PHONY: install test test-cov lint lint-fix typecheck format run-cli run-api health check all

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
	mypy criticalcare/

format:
	ruff format criticalcare/ tests/

run-cli:
	criticalcare interactive

run-api:
	uvicorn criticalcare.api.app:app --host 0.0.0.0 --port 8000 --reload

health:
	criticalcare health

check: lint typecheck test

all: install check
