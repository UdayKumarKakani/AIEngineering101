# Section 3 — Databases

Relational design, SQL and SQLAlchemy 2.0, then the **Notes API** capstone: the Section 2 backend with a real database.

| Day | Topic | Folder |
|-----|-------|--------|
| 7 | SQL & SQLAlchemy basics | `Day_7_SQL_SQLAlchemy/` |
| 8 | Relationships, migrations (Alembic) & FastAPI integration | `Day_8_Relationships_Migrations/` |
| 9 | Git workflow + capstone — Notes API | `Day_9_Capstone_Notes_API/` |

Days 7–8 follow the Section 2 layout (`concepts.ipynb`, `main.py`, `assignments.ipynb`). Day 9 is a full project:
`README.md` (endpoints, Git workflow, extension ideas), `walkthrough.ipynb` (a tour that ends in a live demo), and the
app itself (`main.py`, `database.py`, `models.py`, `schemas.py`, `auth.py`, `routers/`).

## Running
```bash
source .venv/bin/activate              # from the repo root; Windows: .venv\Scripts\Activate.ps1
cd Section_03_Databases/Day_9_Capstone_Notes_API
uvicorn main:app --reload              # open http://127.0.0.1:8000/docs
```
SQLite needs no setup; the app creates `notes.db` on first run (it is not committed).

## Stack
SQLAlchemy 2.0 (`Mapped`, `mapped_column`, `select`) · Alembic · SQLite · plus the Section 2 stack

**Project: Notes API** — JWT auth, per-user notes CRUD, tags (many-to-many), rate-limited login, versioned `/v1` routes.
From Section 4 the course switches to one product, the Acme Support Copilot, which reuses all of this.
