"""Shared fixtures: a fresh in-memory database per test, a client, and a logged-in user."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from main import app
from routers.users import limiter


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
    limiter.reset()  # the login/register rate limit (5/min) would otherwise carry over between tests
    yield TestClient(app)
    app.dependency_overrides.clear()


def register_and_login(client, email="asha@example.com", password="s3cret-pass"):
    client.post("/v1/users/register", json={"email": email, "password": password})
    token = client.post("/v1/users/login", data={"username": email, "password": password}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth(client):
    """Headers for a registered, logged-in user."""
    return register_and_login(client)
