# Copilot instructions — Acme Support Copilot
- Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, SQLite, pytest
- Every new endpoint needs a Pydantic model in app/schemas.py and a test in tests/
- Routes take the database as `db: DbSession` (from app/db.py); list endpoints use `paginate()`
- Run `ruff check .` and `pytest -q` before you finish
- Never edit data/seed.json; never read .env or print secrets
