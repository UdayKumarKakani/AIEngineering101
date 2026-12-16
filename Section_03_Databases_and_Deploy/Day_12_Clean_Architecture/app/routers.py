"""API layer: HTTP only. Parse the request, call the service, return the response."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.repositories import TaskRepository
from app.schemas import TaskCreate, TaskOut
from app.services import TaskService


def get_task_service(
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TaskService:
    return TaskService(TaskRepository(db), page_size=settings.page_size)


# Annotated[...] is the same as `service: TaskServiceDep`, written once and reused
TaskServiceDep = Annotated[TaskService, Depends(get_task_service)]


router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post("", response_model=TaskOut, status_code=201)
def create_task(payload: TaskCreate, service: TaskServiceDep):
    return service.create(payload.title)


@router.get("", response_model=list[TaskOut])
def list_tasks(service: TaskServiceDep, done: bool | None = None):
    return service.list(done)


@router.get("/{task_id}", response_model=TaskOut)
def get_task(task_id: int, service: TaskServiceDep):
    return service.get(task_id)


@router.post("/{task_id}/complete", response_model=TaskOut)
def complete_task(task_id: int, service: TaskServiceDep):
    return service.complete(task_id)


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: int, service: TaskServiceDep):
    service.delete(task_id)
    return Response(status_code=204)
