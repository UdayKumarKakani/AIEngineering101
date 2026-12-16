"""
Day 16 - Cloud Deployment & Observability
-----------------------------------------
A notes API that is ready for the cloud:
  - every setting comes from environment variables (pydantic-settings)
  - GET /health  liveness: the process is up
  - GET /ready   readiness: the database answers (the platform sends traffic only when this is 200)
  - one JSON log line per request, with a request id, status and duration
  - listens on $PORT, which platforms like Render set for you

Run locally:
    uvicorn main:app --reload
Run like production:
    docker build -t notes-cloud . && docker run -p 8000:8000 -e PORT=8000 notes-cloud
Deploy: see render.yaml and the concepts notebook.
"""

import json
import logging
import sys
import time
import uuid
from contextlib import asynccontextmanager
from functools import lru_cache
from typing import Annotated

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker


# ---- Configuration ------------------------------------------------------------
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    database_url: str = "sqlite:///./day16_notes.db"
    log_level: str = "INFO"
    version: str = "dev"  # set to the git commit in CI/CD so you know what's running


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()


# ---- Structured (JSON) logging --------------------------------------------------
class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        entry.update(getattr(record, "fields", {}))
        return json.dumps(entry)


handler = logging.StreamHandler(sys.stdout)  # platforms collect whatever the app writes to stdout
handler.setFormatter(JsonFormatter())
log = logging.getLogger("notes")
log.handlers = [handler]
log.setLevel(settings.log_level)
log.propagate = False


# ---- Database -------------------------------------------------------------------
engine = create_engine(settings.database_url, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


class Note(Base):
    __tablename__ = "notes"
    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str]


class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class NoteOut(NoteIn):
    id: int


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]


# ---- App ------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    log.info("startup", extra={"fields": {"env": settings.app_env, "version": settings.version}})
    yield
    log.info("shutdown")


app = FastAPI(title="Day 16 - Notes in the cloud", version=settings.version, lifespan=lifespan)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", uuid.uuid4().hex[:12])
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("unhandled error", extra={"fields": {"request_id": request_id, "path": request.url.path}})
        response = JSONResponse({"detail": "Internal server error", "request_id": request_id}, status_code=500)
    duration_ms = round((time.perf_counter() - start) * 1000, 1)
    response.headers["X-Request-ID"] = request_id
    log.info(
        "request",
        extra={
            "fields": {
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": duration_ms,
            }
        },
    )
    return response


@app.get("/health")
def health():
    """Liveness: answers as long as the process runs. Keep it cheap: no database call."""
    return {"status": "ok", "env": settings.app_env, "version": settings.version}


@app.get("/ready")
def ready(db: DbSession):
    """Readiness: can we actually serve requests? Check the dependencies."""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        log.error("database not ready", extra={"fields": {"error": str(exc)}})
        raise HTTPException(status_code=503, detail="database unavailable") from exc
    return {"status": "ready"}


@app.post("/notes", response_model=NoteOut, status_code=201)
def add_note(payload: NoteIn, db: DbSession):
    note = Note(text=payload.text)
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@app.get("/notes", response_model=list[NoteOut])
def list_notes(db: DbSession):
    return db.scalars(select(Note).order_by(Note.id)).all()


@app.get("/boom")
def boom():
    """Raises on purpose, to see what an error looks like in the logs."""
    raise RuntimeError("something went wrong")


if __name__ == "__main__":
    uvicorn.run(app)
