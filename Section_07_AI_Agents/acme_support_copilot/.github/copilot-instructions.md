# Copilot instructions — Acme Support Copilot
- Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, SQLite, pytest
- Every new endpoint needs a Pydantic model in app/schemas.py and a test in tests/
- Routes take the database as `db: DbSession` (from app/db.py); list endpoints use `paginate()`
- Run `ruff check .` and `pytest -q` before you finish
- Never edit data/seed.json; never read .env or print secrets
- All LLM calls go through app/llm.py (model IDs live in its MODELS dict); never hard-code model names elsewhere
- Tests must use tests/fake_llm.py — never call a real AI provider from tests
- RAG settings live in app/rag/settings.py; tests use the `rag_env` fixture (fake embedder) and never download models
- Agent tools: `customer_id` comes from graph state; data-changing tools call interrupt() for approval first; tests use the `agent` fixture
