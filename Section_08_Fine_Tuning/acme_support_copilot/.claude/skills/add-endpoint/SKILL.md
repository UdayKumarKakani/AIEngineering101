---
name: add-endpoint
description: Add a new FastAPI endpoint following Acme Support Copilot conventions
---
Add the endpoint $ARGUMENTS:

1. Add or reuse Pydantic models in app/schemas.py.
2. Add the route in the right router under app/api/ (take `db: DbSession`; use `paginate()` for lists).
3. Add tests in tests/ for the success case, a 404 or 422 case, and any filter.
4. Run `ruff check .` and `pytest -q`, and fix anything that fails.
5. Summarise the change in three lines.
