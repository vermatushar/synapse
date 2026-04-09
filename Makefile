.PHONY: install sync test lint format type-check all clean dashboard-build dashboard-dev

SDK = packages/synapse-sdk

# ---------- Python (uv) ----------

install:
	uv sync --all-extras

sync:
	uv sync --all-extras

test:
	cd $(SDK) && uv run pytest tests/ -v --tb=short

test-cov:
	cd $(SDK) && uv run pytest tests/ --cov=synapse --cov-report=term-missing --cov-fail-under=80

lint:
	cd $(SDK) && uv run ruff check src/ tests/

format:
	cd $(SDK) && uv run ruff format src/ tests/

type-check:
	cd $(SDK) && uv run mypy src/synapse/

all: lint format type-check test

# ---------- Dashboard ----------

dashboard-build:
	cd packages/dashboard && npm run build

dashboard-dev:
	cd packages/dashboard && npm run dev

# ---------- Cleanup ----------

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	find . -name "*.pyc" -delete
