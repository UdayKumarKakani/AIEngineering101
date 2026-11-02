# Agent instructions
- Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, SQLite
- Use the repo-root virtual environment (`../../.venv`); never `pip install` anything new without asking
- Before finishing: run `ruff check .` and `pytest -q`; both must pass
- Add a test for every behaviour change
- Never edit data/seed.json
- Never read .env or print secrets
- All LLM calls go through app/llm.py (model IDs live in its MODELS dict); never hard-code model names elsewhere
- Tests must use tests/fake_llm.py — never call a real AI provider from tests
