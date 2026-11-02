# Section 2 — Backend Engineering & REST APIs

Six days on REST API design, FastAPI, Pydantic v2, authentication, rate limiting and OpenAPI docs. Section 3 adds a
database and ends in the **Notes API** capstone that uses everything from both sections.

| Day | Topic | Folder |
|-----|-------|--------|
| 1 | Backend architecture & REST principles | `Day_1_Backend_REST_Principles/` |
| 2 | FastAPI basics — routing | `Day_2_FastAPI_Basics/` |
| 3 | Pydantic v2 — request validation | `Day_3_Pydantic_Validation/` |
| 4 | Middleware & dependency injection | `Day_4_Middleware_DI/` |
| 5 | Authentication — API keys & JWT | `Day_5_Auth_JWT/` |
| 6 | Rate limiting, versioning & OpenAPI docs | `Day_6_RateLimit_Versioning_Docs/` |

Git branching (feature branches, PRs, code review) is taught with the capstone in
`../Section_03_Databases/Day_9_Capstone_Notes_API/`.

## How each day is organized
- `concepts.ipynb` — the lesson (works in Colab too)
- `main.py` — the same code as a runnable app
- `assignments.ipynb` — 4 tasks + a bonus for students (the `# TODO` cells are left for them)

## Running
Use the course environment from the main README; it already has every library these days use.
```bash
source .venv/bin/activate              # from the repo root; Windows: .venv\Scripts\Activate.ps1
cd Section_02_Backend_Engineering/Day_2_FastAPI_Basics
uvicorn main:app --reload              # open http://127.0.0.1:8000/docs
```
On Colab, uncomment the `!pip install` line at the top of a notebook. Notebooks test the APIs in-process with
`fastapi.testclient.TestClient`, so no server is needed.

## Stack
FastAPI + Uvicorn · Pydantic v2 · `python-jose` (JWT) + `bcrypt` (password hashing) · `slowapi` (rate limiting)

**Prerequisite:** Section 1 (especially OOP, exception handling, type hints, JSON/CSV).
