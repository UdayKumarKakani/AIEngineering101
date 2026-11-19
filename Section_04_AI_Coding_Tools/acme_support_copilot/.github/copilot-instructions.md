# Copilot instructions — Acme Support Copilot
- Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, SQLite, Streamlit, pytest
- Backend in app/; Streamlit UI in ui/. The UI calls the API only through ui/api_client.py, never the database
- New API calls the UI needs go in ui/api_client.py with a test in tests/test_ui.py
- Every new endpoint needs a Pydantic model in app/schemas.py and a test in tests/
- Routes take the database as `db: DbSession` (from app/db.py); list endpoints use `paginate()`
- Run `ruff check .` and `pytest -q` before you finish
- Never edit data/seed.json; never read .env or print secrets
