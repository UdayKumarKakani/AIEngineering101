"""Business rules, tested with a fake repository: no database, no HTTP."""

from dataclasses import dataclass

import pytest

from app.services import DuplicateTask, InvalidTask, TaskAlreadyDone, TaskNotFound, TaskService


@dataclass
class FakeTask:
    id: int
    title: str
    done: bool = False


class FakeTaskRepository:
    def __init__(self):
        self.tasks: list[FakeTask] = []

    def get(self, task_id):
        return next((t for t in self.tasks if t.id == task_id), None)

    def list(self, done, limit):
        return [t for t in self.tasks if done is None or t.done == done][:limit]

    def find_open_by_title(self, title):
        return next((t for t in self.tasks if t.title == title and not t.done), None)

    def add(self, title):
        task = FakeTask(id=len(self.tasks) + 1, title=title)
        self.tasks.append(task)
        return task

    def save(self, task):
        return task

    def delete(self, task):
        self.tasks.remove(task)


@pytest.fixture
def service():
    return TaskService(FakeTaskRepository(), page_size=2)


def test_create_strips_the_title(service):
    assert service.create("  Pay rent ").title == "Pay rent"


@pytest.mark.parametrize("title", ["", "   "])
def test_empty_title_is_invalid(service, title):
    with pytest.raises(InvalidTask):
        service.create(title)


def test_duplicate_open_task_is_rejected(service):
    service.create("Pay rent")
    with pytest.raises(DuplicateTask):
        service.create("Pay rent")


def test_same_title_allowed_after_completing(service):
    service.create("Pay rent")
    service.complete(1)
    assert service.create("Pay rent").id == 2


def test_complete_twice_is_rejected(service):
    service.create("Pay rent")
    service.complete(1)
    with pytest.raises(TaskAlreadyDone):
        service.complete(1)


def test_missing_task(service):
    with pytest.raises(TaskNotFound):
        service.get(42)


def test_list_respects_page_size(service):
    for title in ["a", "b", "c"]:
        service.create(title)
    assert [t.title for t in service.list()] == ["a", "b"]
