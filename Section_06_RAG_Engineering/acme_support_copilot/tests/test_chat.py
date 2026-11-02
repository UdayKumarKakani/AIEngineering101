import pytest

from app import llm
from tests.conftest import new_collection
from tests.fake_llm import FakeLLM, rate_limit_error


@pytest.fixture
def fake(monkeypatch, rag_env):
    monkeypatch.setenv("TOGETHER_API_KEY", "test-key")
    fake = FakeLLM([])
    monkeypatch.setattr(llm, "chat", fake.chat)
    monkeypatch.setattr(llm, "stream_chat", fake.stream_chat)
    return fake


def test_chat_returns_answer_with_citations(client, fake):
    fake.replies = ["Standard shipping is free on orders of Rs 499 and above [1]."]
    r = client.post("/chat", json={"message": "Is shipping free?"})
    assert r.status_code == 200
    body = r.json()
    assert body["citations"][0]["n"] == 1 and body["refused"] is False
    assert body["models_tried"] == ["fast"] and body["latency_ms"] >= 0


def test_chat_refusal(client, fake):
    fake.replies = ["I don't know based on Acme's help documents."]
    body = client.post("/chat", json={"message": "Who is the CEO of Acme?"}).json()
    assert body["refused"] is True and body["citations"] == []


def test_chat_with_history(client, fake):
    fake.replies = ["Do you ship to Bhutan?", "Yes [1]."]
    history = [{"role": "user", "content": "Do you ship to Nepal?"}, {"role": "assistant", "content": "Yes [1]."}]
    body = client.post("/chat", json={"message": "and Bhutan?", "history": history}).json()
    assert body["question"] == "Do you ship to Bhutan?"


def test_chat_validates_input(client, fake):
    assert client.post("/chat", json={"message": ""}).status_code == 422
    bad_role = {"message": "hi", "history": [{"role": "system", "content": "x"}]}
    assert client.post("/chat", json=bad_role).status_code == 422


def test_chat_503_when_models_fail(client, fake):
    fake.replies = [rate_limit_error()] * 3
    assert client.post("/chat", json={"message": "Is shipping free?"}).status_code == 503


def test_chat_503_without_any_key(client, fake, monkeypatch):
    from app.rag import settings

    monkeypatch.delenv("TOGETHER_API_KEY")
    monkeypatch.setattr(settings, "ANSWER_MODELS", ("fast", "strong"))  # cloud only: "local" needs no key
    assert client.post("/chat", json={"message": "Is shipping free?"}).status_code == 503


def test_chat_503_when_index_is_empty(client, fake, monkeypatch):
    from app.rag import store

    empty = new_collection()
    monkeypatch.setattr(store, "collection", lambda: empty)
    r = client.post("/chat", json={"message": "Is shipping free?"})
    assert r.status_code == 503 and "ingest" in r.json()["detail"]


def test_chat_stream(client, fake):
    fake.replies = ["Free above Rs 499 [1]."]
    r = client.post("/chat/stream", json={"message": "Is shipping free?"})
    assert r.status_code == 200 and "Sources:" in r.text
