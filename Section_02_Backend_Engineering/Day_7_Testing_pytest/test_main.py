"""Tests for main.py. Run with: pytest -v"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from main import Base, app, get_db, word_count


# ---- Fixtures ---------------------------------------------------------------
@pytest.fixture
def client():
    """A TestClient whose requests use a fresh in-memory database."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def note(client):
    """A note that already exists. Fixtures can use other fixtures."""
    return client.post("/notes", json={"title": "Buy milk"}).json()


# ---- A plain function -------------------------------------------------------
@pytest.mark.parametrize(
    "text, expected",
    [("hello world", 2), ("", 0), ("  spaced   out  ", 2), ("one", 1)],
)
def test_word_count(text, expected):
    assert word_count(text) == expected


def test_word_count_rejects_none():
    with pytest.raises(AttributeError):
        word_count(None)


# ---- The API ----------------------------------------------------------------
def test_create_note(client):
    r = client.post("/notes", json={"title": "Call mom"})
    assert r.status_code == 201
    assert r.json() == {"id": 1, "title": "Call mom", "done": False}


@pytest.mark.parametrize("payload", [{}, {"title": ""}, {"title": "x" * 101}])
def test_invalid_note_returns_422(client, payload):
    assert client.post("/notes", json=payload).status_code == 422


def test_get_note(client, note):
    r = client.get(f"/notes/{note['id']}")
    assert r.status_code == 200
    assert r.json()["title"] == "Buy milk"


def test_missing_note_returns_404(client):
    r = client.get("/notes/999")
    assert r.status_code == 404
    assert r.json() == {"detail": "Note not found"}


def test_mark_done_and_filter(client, note):
    client.post("/notes", json={"title": "Still open"})
    client.post(f"/notes/{note['id']}/done")

    done = client.get("/notes", params={"done": True}).json()
    open_ = client.get("/notes", params={"done": False}).json()

    assert [n["title"] for n in done] == ["Buy milk"]
    assert [n["title"] for n in open_] == ["Still open"]


def test_delete_note(client, note):
    assert client.delete(f"/notes/{note['id']}").status_code == 204
    assert client.get(f"/notes/{note['id']}").status_code == 404


def test_each_test_starts_with_an_empty_database(client):
    assert client.get("/notes").json() == []
