"""Tests for main.py. Run with: pytest -v"""

import json
import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from main import Base, Settings, app, get_db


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
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


def test_settings_come_from_env(monkeypatch):
    monkeypatch.setenv("APP_ENV", "staging")
    monkeypatch.setenv("VERSION", "abc123")
    s = Settings()
    assert (s.app_env, s.version) == ("staging", "abc123")


def test_health_and_ready(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/ready").json() == {"status": "ready"}


def test_ready_returns_503_when_database_fails(client):
    class BrokenSession:
        def execute(self, *args):
            raise ConnectionError("db down")

    app.dependency_overrides[get_db] = lambda: BrokenSession()
    assert client.get("/ready").status_code == 503


def test_request_id_is_returned_and_logged(client, caplog):
    logger = logging.getLogger("notes")
    logger.addHandler(caplog.handler)
    try:
        r = client.get("/health", headers={"X-Request-ID": "test-123"})
    finally:
        logger.removeHandler(caplog.handler)
    assert r.headers["X-Request-ID"] == "test-123"
    record = next(rec for rec in caplog.records if rec.getMessage() == "request")
    assert record.fields["request_id"] == "test-123"
    assert record.fields["status"] == 200


def test_errors_become_json_500_with_request_id(client):
    r = client.get("/boom")
    assert r.status_code == 500
    assert "request_id" in r.json()


def test_notes_round_trip(client):
    client.post("/notes", json={"text": "deployed!"})
    assert client.get("/notes").json() == [{"id": 1, "text": "deployed!"}]


def test_json_formatter_outputs_json():
    from main import JsonFormatter

    record = logging.LogRecord("notes", logging.INFO, __file__, 1, "hello", None, None)
    record.fields = {"request_id": "x"}
    assert json.loads(JsonFormatter().format(record))["request_id"] == "x"
