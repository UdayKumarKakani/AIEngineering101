"""Tests for main.py. Run with: pytest -v (CI runs these before building the image)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from main import Base, app, get_db


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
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


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_add_and_list_quotes(client):
    client.post("/quotes", json={"text": "Simple is better than complex.", "author": "Tim Peters"})
    assert [q["author"] for q in client.get("/quotes").json()] == ["Tim Peters"]


def test_random_quote_when_empty(client):
    assert client.get("/quotes/random").json() is None
