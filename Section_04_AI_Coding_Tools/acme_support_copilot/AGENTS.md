# Agent instructions
- Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, SQLite
- Use the repo-root virtual environment (`../../.venv`); never `pip install` anything new without asking
- Before finishing: run `ruff check .` and `pytest -q`; both must pass
- Add a test for every behaviour change
- Never edit data/seed.json
- Never read .env or print secrets
