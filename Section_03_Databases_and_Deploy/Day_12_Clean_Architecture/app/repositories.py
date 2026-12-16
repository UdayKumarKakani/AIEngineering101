"""Data layer: every database query for tasks lives here. No business rules, no HTTP."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Task


class TaskRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, task_id: int) -> Task | None:
        return self.db.get(Task, task_id)

    def list(self, done: bool | None, limit: int) -> list[Task]:
        stmt = select(Task).order_by(Task.id).limit(limit)
        if done is not None:
            stmt = stmt.where(Task.done == done)
        return list(self.db.scalars(stmt))

    def find_open_by_title(self, title: str) -> Task | None:
        return self.db.scalar(select(Task).where(Task.title == title, Task.done.is_(False)))

    def add(self, title: str) -> Task:
        task = Task(title=title)
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        return task

    def save(self, task: Task) -> Task:
        self.db.commit()
        self.db.refresh(task)
        return task

    def delete(self, task: Task) -> None:
        self.db.delete(task)
        self.db.commit()
