"""
Day 12 - Clean Architecture
---------------------------
The tasks API split into layers: routers (HTTP) -> services (rules) -> repositories (data).

Run from the Day_12_Clean_Architecture folder:
    uvicorn app.main:app --reload       # http://127.0.0.1:8000/docs
    pytest -v
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import models  # noqa: F401  (registers the tables on Base)
from app.config import get_settings
from app.database import Base, engine
from app.routers import router
from app.services import DuplicateTask, InvalidTask, TaskAlreadyDone, TaskError, TaskNotFound

# One place that turns business errors into HTTP status codes
ERROR_STATUS = {InvalidTask: 400, TaskNotFound: 404, DuplicateTask: 409, TaskAlreadyDone: 409}


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)  # use Alembic migrations in a real project (Day 10)
    yield


app = FastAPI(title=get_settings().app_name, lifespan=lifespan)
app.include_router(router)


@app.exception_handler(TaskError)
def handle_task_error(request: Request, exc: TaskError):
    return JSONResponse(status_code=ERROR_STATUS[type(exc)], content={"detail": str(exc)})
