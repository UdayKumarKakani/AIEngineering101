"""Tests for main.py: fakeredis for the counter, eager Celery for jobs. Run with: pytest -v"""

import fakeredis
import pytest
from fastapi.testclient import TestClient

from main import app, get_redis


@pytest.fixture
def client():
    fake = fakeredis.FakeRedis(decode_responses=True)
    app.dependency_overrides[get_redis] = lambda: fake
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health_reports_redis(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["redis"] is True


def test_visits_count_up(client):
    assert client.get("/visits").json() == {"visits": 1}
    assert client.get("/visits").json() == {"visits": 2}


def test_job_runs_and_reports_result(client):
    queued = client.post("/jobs", params={"n": 10})
    assert queued.status_code == 202
    assert client.get(queued.json()["status_url"]).json()["result"] == 55
