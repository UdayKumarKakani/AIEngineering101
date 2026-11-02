import json
from pathlib import Path

import pytest

from app import llm
from tests.fake_llm import FakeLLM, rate_limit_error

ATTACHMENTS = Path(__file__).resolve().parent.parent / "data" / "attachments"
GOOD_TRIAGE = json.dumps({"intent": "payment_issue", "priority": "high", "summary": "UPI charged twice."})


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setenv("TOGETHER_API_KEY", "test-key")
    fake = FakeLLM([])
    monkeypatch.setattr(llm, "chat", fake.chat)
    monkeypatch.setattr(llm, "stream_chat", fake.stream_chat)
    return fake


TICKET = {"subject": "Money deducted twice", "message": "Rs 2,499 debited twice through UPI for A-1090."}


def test_triage_returns_validated_result(client, fake):
    fake.replies = [GOOD_TRIAGE]
    body = client.post("/tickets/triage", json=TICKET).json()
    assert body["intent"] == "payment_issue" and body["priority"] == "high"
    assert body["model"] == llm.MODELS["fast"]["model"]
    assert body["models_tried"] == ["fast"]
    assert body["cost_inr"] > 0


def test_triage_rejects_unknown_intent_and_escalates(client, fake):
    bad = json.dumps({"intent": "angry_customer", "priority": "high", "summary": "x"})
    fake.replies = [bad, bad, GOOD_TRIAGE]  # fast fails twice (with retry), strong succeeds
    body = client.post("/tickets/triage", json=TICKET).json()
    assert body["models_tried"] == ["fast", "strong"]
    assert body["model"] == llm.MODELS["strong"]["model"]


def test_ticket_text_is_sent_as_data_not_system_prompt(client, fake):
    fake.replies = [GOOD_TRIAGE]
    client.post("/tickets/triage", json=TICKET)
    messages = fake.calls[0]["messages"]
    assert messages[0]["role"] == "system" and TICKET["message"] not in messages[0]["content"]
    assert TICKET["message"] in messages[1]["content"]


def test_long_tickets_skip_the_cheap_model(client, fake):
    fake.replies = [GOOD_TRIAGE]
    body = client.post("/tickets/triage", json={"subject": "Long story", "message": "Please help. " * 300}).json()
    assert body["models_tried"] == ["strong"]


def test_triage_returns_503_when_ai_is_down(client, fake):
    fake.replies = [rate_limit_error(), rate_limit_error()]
    assert client.post("/tickets/triage", json=TICKET).status_code == 503


def test_triage_validates_input(client, fake):
    assert client.post("/tickets/triage", json={"subject": "Hi", "message": ""}).status_code == 422


def test_read_invoice_attachment(client, fake):
    fake.replies = [json.dumps({"kind": "invoice", "order_id": "A-1042", "amount_inr": 2113.0,
                                "error_message": None, "summary": "GST invoice for a silk saree."})]  # fmt: skip
    with open(ATTACHMENTS / "invoice_A-1042.png", "rb") as f:
        response = client.post("/attachments/read", files={"file": ("invoice.png", f, "image/png")})
    assert response.status_code == 200
    assert response.json()["order_id"] == "A-1042"
    sent = fake.calls[0]["messages"][0]["content"]
    assert sent[0]["image_url"]["url"].startswith("data:image/png;base64,")


def test_attachment_with_bad_order_id_is_retried(client, fake):
    bad = json.dumps({"kind": "invoice", "order_id": "1042", "amount_inr": 2113, "error_message": None, "summary": "x"})
    good = bad.replace('"1042"', '"A-1042"')
    fake.replies = [bad, good]
    with open(ATTACHMENTS / "invoice_A-1042.png", "rb") as f:
        response = client.post("/attachments/read", files={"file": ("invoice.png", f, "image/png")})
    assert response.json()["order_id"] == "A-1042"


def test_attachment_must_be_an_image(client, fake):
    response = client.post("/attachments/read", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert response.status_code == 415


def test_draft_reply_streams_and_uses_ticket_facts(client, fake, seed):
    ticket = next(t for t in seed["tickets"] if t["order_id"])
    fake.replies = ["Hi there, we are checking your order. Warm regards, Team Acme"]
    response = client.post(f"/tickets/{ticket['id']}/draft-reply")
    assert response.status_code == 200
    assert response.text.endswith("Team Acme")
    facts = fake.calls[0]["messages"][1]["content"]
    assert ticket["order_id"] in facts and ticket["message"] in facts


def test_draft_reply_for_missing_ticket(client, fake):
    assert client.post("/tickets/99999/draft-reply").status_code == 404


def test_draft_reply_returns_503_before_streaming_without_a_key(client, fake, monkeypatch):
    monkeypatch.delenv("TOGETHER_API_KEY")
    assert client.post("/tickets/1/draft-reply").status_code == 503
