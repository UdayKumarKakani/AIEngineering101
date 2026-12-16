"""HTTP layer, tested with TestClient and an in-memory database."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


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


def test_create_and_get(client):
    created = client.post("/tasks", json={"title": "Pay rent"})
    assert created.status_code == 201
    assert client.get(f"/tasks/{created.json()['id']}").json()["title"] == "Pay rent"


@pytest.mark.parametrize(
    "setup, request_, status",
    [
        ([], ("post", "/tasks", {"title": " "}), 400),
        ([], ("get", "/tasks/9", None), 404),
        (["Pay rent"], ("post", "/tasks", {"title": "Pay rent"}), 409),
    ],
)
def test_business_errors_map_to_status_codes(client, setup, request_, status):
    for title in setup:
        client.post("/tasks", json={"title": title})
    method, url, body = request_
    response = client.request(method, url, json=body)
    assert response.status_code == status
    assert "detail" in response.json()


def test_complete_then_filter(client):
    client.post("/tasks", json={"title": "a"})
    client.post("/tasks", json={"title": "b"})
    client.post("/tasks/1/complete")
    assert [t["title"] for t in client.get("/tasks", params={"done": True}).json()] == ["a"]
    assert client.post("/tasks/1/complete").status_code == 409


def test_delete(client):
    client.post("/tasks", json={"title": "a"})
    assert client.delete("/tasks/1").status_code == 204
    assert client.get("/tasks/1").status_code == 404
