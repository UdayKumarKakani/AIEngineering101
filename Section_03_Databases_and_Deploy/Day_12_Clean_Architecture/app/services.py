"""Business layer: the rules, in plain Python. No FastAPI, no SQL."""

from typing import Protocol


class TaskError(Exception):
    """Base class for business errors; the API maps each subclass to a status code."""


class InvalidTask(TaskError):
    pass


class DuplicateTask(TaskError):
    pass


class TaskNotFound(TaskError):
    pass


class TaskAlreadyDone(TaskError):
    pass


class TaskRepo(Protocol):
    """What the service needs from a repository (the real one or a fake)."""

    def get(self, task_id: int): ...
    def list(self, done: bool | None, limit: int): ...
    def find_open_by_title(self, title: str): ...
    def add(self, title: str): ...
    def save(self, task): ...
    def delete(self, task) -> None: ...


class TaskService:
    def __init__(self, repo: TaskRepo, page_size: int = 20):
        self.repo = repo
        self.page_size = page_size

    def create(self, title: str):
        title = title.strip()
        if not title:
            raise InvalidTask("Title can't be empty")
        if self.repo.find_open_by_title(title):
            raise DuplicateTask("An open task with this title already exists")
        return self.repo.add(title)

    def get(self, task_id: int):
        task = self.repo.get(task_id)
        if task is None:
            raise TaskNotFound(f"Task {task_id} not found")
        return task

    def list(self, done: bool | None = None):
        return self.repo.list(done=done, limit=self.page_size)

    def complete(self, task_id: int):
        task = self.get(task_id)
        if task.done:
            raise TaskAlreadyDone(f"Task {task_id} is already done")
        task.done = True
        return self.repo.save(task)

    def delete(self, task_id: int) -> None:
        self.repo.delete(self.get(task_id))
