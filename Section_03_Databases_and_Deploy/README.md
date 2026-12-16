# Section 3 — Databases & Deploy

Relational design, SQL and SQLAlchemy 2.0 on SQLite, then everything a backend needs to run in production: a Redis
cache, clean layered architecture, background jobs, Docker, CI/CD and cloud deployment. It ends in the **Notes API**
capstone: the Section 2 backend with a real database, tests, a Docker image and a CI pipeline.

| Day | Topic | Folder |
|-----|-------|--------|
| 9 | SQL & SQLAlchemy basics | `Day_9_SQL_SQLAlchemy/` |
| 10 | Relationships, migrations (Alembic) & FastAPI integration | `Day_10_Relationships_Migrations/` |
| 11 | Introduction to Redis — caching, TTL, invalidation, counters & rate limits | `Day_11_Redis_Caching/` |
| 12 | Clean architecture — routers, services, repositories, SOLID, configuration | `Day_12_Clean_Architecture/` |
| 13 | Background jobs & real-time — `BackgroundTasks`, Celery + Redis, email notifications, WebSockets | `Day_13_Background_Jobs/` |
| 14 | Docker — images, containers, Dockerfile, layers, volumes, `.dockerignore` | `Day_14_Docker/` |
| 15 | Docker Compose & CI/CD — multi-service stacks, GitHub Actions, branch protection | `Day_15_Compose_CICD/` |
| 16 | Cloud deployment & observability — Render, health checks, structured logging, monitoring | `Day_16_Cloud_Deploy/` |
| 17 | Capstone — Notes API | `Day_17_Capstone_Notes_API/` |

Days 9–16 follow the Section 2 layout (`concepts.ipynb`, `main.py`, `assignments.ipynb`), and from Day 11 each app has a
`test_main.py`. Some days add their own files: Day 12 is a layered `app/` package with `tests/`; Day 13 has a Celery
`worker.py`; Days 14–16 have a `Dockerfile`, Day 15 a `docker-compose.yml` and `.github/workflows/ci.yml`, Day 16 a
`render.yaml`. Day 17 is a full project: `README.md` (endpoints, Git workflow, extension ideas), `walkthrough.ipynb`,
the app itself (`main.py`, `database.py`, `models.py`, `schemas.py`, `auth.py`, `routers/`), `tests/`, a `Dockerfile`
and a CI workflow.

## Running
```bash
source .venv/bin/activate              # from the repo root; Windows: .venv\Scripts\Activate.ps1
cd Section_03_Databases_and_Deploy/Day_17_Capstone_Notes_API
uvicorn main:app --reload              # open http://127.0.0.1:8000/docs
pytest -v
```
SQLite needs no setup; each app creates its `.db` file on first run (they are not committed).

Days 11, 13 and 15 use **Redis** and Days 14–16 use **Docker**: install Docker Desktop
(https://docs.docker.com/get-docker/) and start Redis with `docker run -d --name redis -p 6379:6379 redis:7`. Without
Redis, the notebooks and tests fall back to `fakeredis`, so you can still follow along. Day 16 needs a free Render
account.

## Stack
SQLAlchemy 2.0 (`Mapped`, `mapped_column`, `select`) · Alembic · SQLite · Redis (`redis`, `fakeredis`) · Celery ·
`pydantic-settings` · Docker + Docker Compose · GitHub Actions · Render · plus the Section 2 stack

**Project: Notes API** — JWT auth, per-user notes CRUD, tags (many-to-many), rate-limited login, versioned `/v1` routes,
pytest suite, Docker image and CI. From Section 4 the course switches to one product, the Acme Support Copilot, which
reuses all of this.
