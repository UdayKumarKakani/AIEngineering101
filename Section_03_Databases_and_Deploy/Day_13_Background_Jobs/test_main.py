"""Tests for main.py and worker.py. conftest.py switches Celery to eager mode. Run with: pytest -v"""

from fastapi.testclient import TestClient

from main import OUTBOX, app
from worker import build_email, send_order_confirmation

client = TestClient(app)


def test_signup_sends_welcome_email_in_background():
    OUTBOX.clear()
    r = client.post("/signup", params={"email": "asha@example.com"})
    assert r.status_code == 201
    # TestClient runs background tasks before returning, so the email is already in the outbox
    assert OUTBOX == ["Welcome to Acme, asha@example.com!"]


def test_order_confirmation_task():
    assert send_order_confirmation.delay("ravi@example.com", 7).get() == "confirmation sent to ravi@example.com"


def test_build_email():
    msg = build_email("a@example.com", "Hi", "Body")
    assert msg["To"] == "a@example.com"
    assert msg["Subject"] == "Hi"


def test_report_job_and_status():
    queued = client.post("/reports", params={"user_id": 42})
    assert queued.status_code == 202
    status = client.get(queued.json()["status_url"]).json()
    assert status["status"] == "SUCCESS"
    assert status["result"] == {"user_id": 42, "url": "/files/report-42.pdf"}


def test_websocket_broadcast():
    with client.websocket_connect("/ws/notifications") as ws:
        assert client.post("/notify", params={"message": "Report ready"}).json() == {"sent_to": 1}
        assert ws.receive_text() == "Report ready"
