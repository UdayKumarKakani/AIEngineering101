"""The Streamlit UI: its API client against the real app (fake LLM, scripted agent), and pages with the API down."""

import json
from collections import Counter

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from app.models import Ticket
from tests.conftest import new_collection
from tests.fake_chat_model import say, tool_call
from ui.api_client import MAX_HISTORY, NEXT_ORDER_STATUS, AcmeClient, ApiError


@pytest.fixture
def api(client):
    # TestClient is an httpx.Client, so the UI's client can call the app without a running server.
    return AcmeClient(http=client)


def test_ticket_counts_match_seed(api, seed):
    assert api.ticket_counts() == {
        s: Counter(t["status"] for t in seed["tickets"])[s] for s in ("open", "in_progress", "resolved", "closed")
    }


def test_empty_filters_are_not_sent(api):
    assert api.search_orders(status=None, customer_id=None)["total"] == 1000
    assert api.list_customers(city="")["total"] == 200


def test_customer_and_orders(api, seed):
    assert api.get_customer(1)["id"] == 1
    assert len(api.customer_orders(1)) == sum(o["customer_id"] == 1 for o in seed["orders"])


def test_order_moves_to_next_status(api, seed):
    order = next(o for o in seed["orders"] if o["status"] == "placed")
    assert api.update_order_status(order["id"], NEXT_ORDER_STATUS["placed"])["status"] == "shipped"


def test_api_errors_carry_the_detail(api):
    with pytest.raises(ApiError) as err:
        api.get_order("A-9999")
    assert (err.value.status_code, err.value.detail) == (404, "Order not found")


def test_validation_errors_are_readable(api):
    with pytest.raises(ApiError) as err:
        api.create_ticket(customer_id=1, subject="x", message="hello there")
    assert err.value.status_code == 422
    assert "subject" in err.value.detail


def test_create_and_close_ticket(api):
    ticket = api.create_ticket(customer_id=1, subject="Parcel late", message="Still not delivered to Pune.")
    assert api.update_ticket_status(ticket["id"], "closed")["status"] == "closed"
    with pytest.raises(ApiError) as err:
        api.update_ticket_status(ticket["id"], "open")
    assert err.value.status_code == 409


def test_page_shows_error_when_api_is_down(monkeypatch):
    monkeypatch.setenv("ACME_API_URL", "http://127.0.0.1:9")  # nothing listens on port 9
    at = AppTest.from_file("../ui/streamlit_app.py", default_timeout=30).run()
    assert not at.exception
    assert "Cannot reach the API" in at.error[0].value


# ---- Ask Acme (knowledge answers) ----------------------------------------------
def test_ask_returns_answer_and_citations(api, fake):
    fake.replies = ["Standard shipping is free on orders of Rs 499 and above [1]."]
    result = api.ask("Is shipping free?")
    assert result["refused"] is False and result["citations"][0]["n"] == 1
    assert {"question", "guardrail", "model", "models_tried", "latency_ms", "cost_inr"} <= result.keys()


def test_ask_sends_only_the_last_turns():
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"answer": "ok"})

    api = AcmeClient(http=httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test"))
    history = [{"role": ("user", "assistant")[i % 2], "content": f"turn {i}", "citations": []} for i in range(25)]
    api.ask("and Bhutan?", history)
    turns = sent[0]["history"]
    assert len(turns) == MAX_HISTORY and turns[-1] == {"role": "user", "content": "turn 24"}  # UI-only keys dropped


def test_ask_with_history_returns_the_standalone_question(api, fake):
    fake.replies = ["Do you ship to Bhutan?", "Yes [1]."]
    history = [{"role": "user", "content": "Do you ship to Nepal?"}, {"role": "assistant", "content": "Yes [1]."}]
    assert api.ask("and Bhutan?", history)["question"] == "Do you ship to Bhutan?"


def test_ask_503_carries_the_detail(api, fake, monkeypatch):
    from app.rag import store

    empty = new_collection()
    monkeypatch.setattr(store, "collection", lambda: empty)
    with pytest.raises(ApiError) as err:
        api.ask("Is shipping free?")
    assert err.value.status_code == 503 and "ingest" in err.value.detail
    with pytest.raises(ApiError):
        list(api.ask_stream("Is shipping free?"))


def test_ask_stream_ends_with_sources(api, fake):
    fake.replies = ["Free above Rs 499 [1]."]
    assert "Sources:" in "".join(api.ask_stream("Is shipping free?"))


def test_ask_acme_page_shows_error_when_api_is_down(monkeypatch):
    monkeypatch.setenv("ACME_API_URL", "http://127.0.0.1:9")
    at = AppTest.from_file("../ui/streamlit_app.py", default_timeout=30).run()
    at.sidebar.radio[0].set_value("Ask Acme").run()
    assert not at.exception and not at.error  # the chat page makes no call until a question is asked
    at.chat_input[0].set_value("Is shipping free?").run()
    assert not at.exception
    assert "Cannot reach the API" in at.error[0].value


# ---- Support agent ---------------------------------------------------------------
def test_agent_approval_flow_through_the_client(api, agent):
    agent.responses = [tool_call("issue_refund", order_id="A-1006", reason="returned"), say("Refunded Rs 1,688.")]
    reply = api.agent_chat(69, "I returned order A-1006, refund please")
    assert reply["status"] == "waiting_for_approval" and reply["pending"][0]["approver"] == "support agent"
    assert api.get_thread(reply["thread_id"])["pending"][0]["action"] == "issue_refund"
    done = api.decide(reply["thread_id"], "approve")
    assert done["status"] == "done" and done["answer"] == "Refunded Rs 1,688."
    with pytest.raises(ApiError) as err:
        api.decide(reply["thread_id"], "approve")
    assert err.value.status_code == 409 and "Nothing is waiting" in err.value.detail


def test_agent_ticket_edit_through_the_client(api, agent, session_factory):
    agent.responses = [tool_call("create_ticket", subject="Torn saree", message="Arrived torn", priority="low",
                                 order_id="A-1042"), say("Ticket raised.")]  # fmt: skip
    reply = api.agent_chat(94, "My saree A-1042 arrived torn")
    api.decide(reply["thread_id"], "edit", {"priority": "high"})
    with session_factory() as db:
        assert db.query(Ticket).order_by(Ticket.id.desc()).first().priority == "high"


def test_agent_errors_carry_the_detail(api, agent):
    with pytest.raises(ApiError) as err:
        api.get_thread("unknown")
    assert err.value.status_code == 404
    with pytest.raises(ApiError) as err:
        api.agent_chat(99999, "hello")
    assert (err.value.status_code, err.value.detail) == (404, "Customer not found")


def test_end_session_and_memories_through_the_client(api, agent, fake):
    agent.responses = [say("It has shipped.")]
    thread_id = api.agent_chat(94, "I live in Pune. Where is A-1039?")["thread_id"]
    fake.replies = [json.dumps({"facts": ["Lives in Pune"]}), "Asked where A-1039 is; it had shipped."]
    assert api.end_session(thread_id)["facts_saved"] == ["Lives in Pune"]
    memories = api.list_memories(94)
    assert {m["kind"] for m in memories} == {"fact", "episode"}
    assert api.forget(94, memories[0]["id"]) == {"deleted": 1}
    assert api.forget(94) == {"deleted": 1} and api.list_memories(94) == []


def test_background_run_503_when_redis_is_down(api, monkeypatch):
    from kombu.exceptions import OperationalError

    import worker

    def down(*args):
        raise OperationalError("connection refused")

    monkeypatch.setattr(worker.run_agent_task, "delay", down)
    with pytest.raises(ApiError) as err:
        api.start_run(94, "Where is A-1039?")
    assert err.value.status_code == 503 and "Redis" in err.value.detail


def test_agent_page_shows_error_when_api_is_down(monkeypatch):
    monkeypatch.setenv("ACME_API_URL", "http://127.0.0.1:9")
    at = AppTest.from_file("../ui/streamlit_app.py", default_timeout=30).run()
    at.sidebar.radio[0].set_value("Support Agent").run()
    assert not at.exception
    assert "Cannot reach the API" in at.error[0].value
