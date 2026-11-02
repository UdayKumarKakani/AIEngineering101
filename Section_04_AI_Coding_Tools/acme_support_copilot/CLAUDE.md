# Project: Acme Support Copilot
- Stack: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, SQLite, pytest
- Environment: the single venv at the repo root (`../../.venv`); packages come only from `../../requirements.txt`
- Run tests: pytest -q        Lint: ruff check .       Format: ruff format .
- Every new endpoint needs a Pydantic request/response model in app/schemas.py and a test in tests/
- Routes take the database as `db: DbSession` (from app/db.py); list endpoints use `paginate()`
- Seed data comes from data/seed.json — never edit it
- Never read or print .env; never commit secrets
- Keep changes small; explain the plan before editing more than 3 files
