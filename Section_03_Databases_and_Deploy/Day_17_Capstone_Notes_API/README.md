# Notes API — Capstone Project

A production-style, JWT-authenticated note-taking API that brings together everything covered in Days 1–16: REST design, FastAPI, Pydantic v2, middleware, dependency injection, JWT auth, rate limiting, OpenAPI customization, pytest, Git, SQLAlchemy 2.0 ORM with relationships, Docker and CI.

## Features

- JWT-based authentication (OAuth2 password flow)
- CRUD for user-owned notes
- Tags with a many-to-many relationship to notes (find-or-create by name)
- Rate limiting on auth endpoints via `slowapi` (5/minute)
- Versioned routes mounted under `/v1`
- Process-time middleware emitting an `X-Process-Time` header
- Auto-generated OpenAPI / Swagger UI at `/docs`
- SQLAlchemy 2.0 typed ORM (`Mapped`, `mapped_column`, `select`) on SQLite
- Settings from environment variables (`SECRET_KEY`, `DATABASE_URL`)
- `GET /health` for Docker and cloud health checks
- pytest suite (in-memory database per test) with 80%+ coverage
- Dockerfile and a GitHub Actions CI workflow (tests → image build → smoke test)

## Architecture

```
[Client] -> [FastAPI middleware] -> [Routers] -> [auth.py / db dep] -> [SQLAlchemy models] -> [SQLite notes.db]
                                                  |
                                                  +-> [Pydantic schemas in/out]
```

## Endpoints

| Method | Path                       | Auth | Description                                  |
|--------|----------------------------|------|----------------------------------------------|
| GET    | `/`                        | No   | Landing                                      |
| GET    | `/health`                  | No   | Liveness check                               |
| POST   | `/v1/users/register`       | No   | Create a new user (rate limited 5/min)       |
| POST   | `/v1/users/login`          | No   | Exchange creds for JWT (rate limited 5/min)  |
| GET    | `/v1/users/me`             | Yes  | Current user's profile                       |
| POST   | `/v1/notes/`               | Yes  | Create a note (optional `tag_names`)         |
| GET    | `/v1/notes/`               | Yes  | List my notes (`skip`, `limit`)              |
| GET    | `/v1/notes/{id}`           | Yes  | Get one of my notes                          |
| PATCH  | `/v1/notes/{id}`           | Yes  | Partial update; replaces tags if provided    |
| DELETE | `/v1/notes/{id}`           | Yes  | Delete one of my notes                       |
| GET    | `/v1/tags/`                | Yes  | List all tags                                |
| GET    | `/v1/tags/{id}/notes`      | Yes  | My notes carrying this tag                   |

## Setup

Use the course environment (see the main README); it already has every library this project needs.

```bash
source ../../.venv/bin/activate        # Windows: ..\..\.venv\Scripts\Activate.ps1
uvicorn main:app --reload
```

Then open <http://127.0.0.1:8000/docs>.

Settings come from environment variables (defaults are for local development only):

| Variable | Default | Notes |
|----------|---------|-------|
| `SECRET_KEY` | `changeme` | signs the JWTs; set a long random value anywhere but your laptop |
| `DATABASE_URL` | `sqlite:///./notes.db` | the Docker image uses `sqlite:////data/notes.db` (a volume) |

## Tests (Day 7)

```bash
pytest -v
pytest --cov=. --cov-report=term-missing
```

Each test gets a fresh in-memory SQLite database through `app.dependency_overrides` (see `tests/conftest.py`).

## Docker (Days 14–16)

```bash
docker build -t notes-api .
docker run -d --name notes -p 8000:8000 -e SECRET_KEY=change-me -v notes-data:/data notes-api
curl http://localhost:8000/health
```

`.github/workflows/ci.yml` runs the tests, builds the image and smoke-tests it on every push and pull request. Copy it
to `.github/workflows/` at the root of your own repository (Day 15). To deploy, follow Day 16 (Render).

## Project structure

```
Day_17_Capstone_Notes_API/
  README.md
  requirements.txt
  .gitignore
  main.py              # FastAPI app, middleware, router wiring
  database.py          # Engine, Base, get_db dependency
  models.py            # SQLAlchemy 2.0 typed models
  schemas.py           # Pydantic v2 request/response schemas
  auth.py              # Password hashing + JWT + get_current_user
  routers/
    __init__.py
    users.py           # /v1/users  (register, login, me)
    notes.py           # /v1/notes  (CRUD)
    tags.py            # /v1/tags   (list, notes-by-tag)
  tests/
    conftest.py        # in-memory DB, client, logged-in user fixtures
    test_users.py
    test_notes.py
  Dockerfile
  .dockerignore
  .github/workflows/ci.yml
  pyproject.toml       # pytest settings
  requirements-dev.txt # pytest + pytest-cov
  walkthrough.ipynb    # Runnable end-to-end walkthrough
```

## Git workflow (Day 8)

- Branch per change: `feature/notes-crud`, `fix/jwt-expiry`, `docs/readme-endpoints`
- Conventional commit prefixes: `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`
- PR checklist:
  - [ ] `pytest` passes (and CI is green)
  - [ ] New behaviour has a test
  - [ ] Docs / README updated if endpoints changed
  - [ ] No secrets, no `.db` files committed

## Extension ideas

- Full-text search across note content
- Soft delete + restore (`deleted_at` column)
- Attachments / file uploads (S3 or local)
- Refresh tokens and token revocation list
- Alembic migrations instead of `create_all` (Day 10)
- Cache `GET /v1/tags/` in Redis and invalidate it when tags change (Day 11)
- Refactor the routers into service and repository layers (Day 12)
- Send a welcome email with `BackgroundTasks` on registration (Day 13)
- `docker-compose.yml` with the API and Redis (Day 15)
- Make `ruff check .` pass and add it to CI (Day 15)
- Deploy to Render with `/health` as the health check (Day 16)
- Per-user tag namespaces
- WebSocket live updates
