.PHONY: install install-dev dev infra infra-down infra-reset \
        format lint check test \
        generate-docs ingest \
        clean

# ── Setup ──────────────────────────────────────────────────────────────────────

install:
	poetry install --only main

install-dev:
	poetry install

# ── App ────────────────────────────────────────────────────────────────────────

dev:
	poetry run uvicorn app.main:app --reload --port 8000

# ── Infrastructure ─────────────────────────────────────────────────────────────

infra:
	docker compose up -d
	@echo "ChromaDB disponível em http://localhost:8001"

infra-down:
	docker compose down

infra-reset:
	docker compose down -v
	docker compose up -d
	@echo "ChromaDB reiniciado (volume limpo)"

# ── Code quality ───────────────────────────────────────────────────────────────

format:
	poetry run isort app scripts tests
	poetry run black app scripts tests

lint:
	poetry run flake8 app scripts tests

check: format lint

# ── Tests ──────────────────────────────────────────────────────────────────────

test:
	poetry run pytest tests/ -v

# ── Data ───────────────────────────────────────────────────────────────────────

generate-docs:
	poetry run python scripts/generate_sample_docs.py

ingest:
	poetry run python scripts/ingest.py

# ── Utilities ──────────────────────────────────────────────────────────────────

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete
