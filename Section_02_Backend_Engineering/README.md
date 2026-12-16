# Section 2 — Backend Engineering & REST APIs

Eight days on REST API design, FastAPI, Pydantic v2, authentication, rate limiting and OpenAPI docs, then testing with
pytest and working in a team with Git and GitHub. Section 3 adds a database, Redis, clean architecture, background jobs,
Docker, CI/CD and deployment, and ends in the **Notes API** capstone that uses everything from both sections.

| Day | Topic | Folder |
|-----|-------|--------|
| 1 | Backend architecture & REST principles | `Day_1_Backend_REST_Principles/` |
| 2 | FastAPI basics — routing | `Day_2_FastAPI_Basics/` |
| 3 | Pydantic v2 — request validation | `Day_3_Pydantic_Validation/` |
| 4 | Middleware & dependency injection | `Day_4_Middleware_DI/` |
| 5 | Authentication — API keys & JWT | `Day_5_Auth_JWT/` |
| 6 | Rate limiting, versioning & OpenAPI docs | `Day_6_RateLimit_Versioning_Docs/` |
| 7 | Testing with pytest — fixtures, parametrize, TDD, `TestClient`, test databases, mocking, coverage | `Day_7_Testing_pytest/` |
| 8 | Git, GitHub & branching — commits, `.gitignore`, branches, merge conflicts, pull requests, code review, ruff + pre-commit | `Day_8_Git_GitHub/` |

## How each day is organized
- `concepts.ipynb` — the lesson (works in Colab too)
- `main.py` — the same code as a runnable app (Day 7 also has `test_main.py`; Day 8 is all Git, so it has no app)
- `assignments.ipynb` — 4 tasks + a bonus for students (the `# TODO` cells are left for them)

## Running
Use the course environment from the main README; it already has every library these days use.
```bash
source .venv/bin/activate              # from the repo root; Windows: .venv\Scripts\Activate.ps1
cd Section_02_Backend_Engineering/Day_2_FastAPI_Basics
uvicorn main:app --reload              # open http://127.0.0.1:8000/docs

cd ../Day_7_Testing_pytest
pytest -v                              # run the tests
```
On Colab, uncomment the `!pip install` line at the top of a notebook. Notebooks test the APIs in-process with
`fastapi.testclient.TestClient`, so no server is needed. Day 8 needs Git installed (https://git-scm.com) and a free
GitHub account.

## Stack
FastAPI + Uvicorn · Pydantic v2 · `python-jose` (JWT) + `bcrypt` (password hashing) · `slowapi` (rate limiting) ·
pytest + pytest-cov · Git + GitHub · ruff

**Prerequisite:** Section 1 (especially OOP, exception handling, type hints, JSON/CSV).
