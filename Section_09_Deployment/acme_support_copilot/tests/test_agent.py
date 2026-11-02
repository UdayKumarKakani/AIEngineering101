"""Support agent tests: tools, the LangGraph loop, approvals, budgets, scoping and the API.

The model is scripted (tests/fake_chat_model.py), so these tests check OUR code — tools, graph, approvals —
not the model's judgement. Model quality is measured separately with eval/agent_scenarios.jsonl.
"""

import json

import pytest

from app.agent import service, settings, tools
from app.models import Order, Refund, Ticket
from tests.fake_chat_model import say, tool_call


# ---- Tools on their own ----------------------------------------------------------
def test_tool_schemas_hide_customer_id():
    specs = json.loads(tools.tool_specs())
    for spec in specs:
        assert "customer_id" not in spec["function"]["parameters"]["properties"]
    assert {s["function"]["name"] for s in specs} == {t.name for t in tools.TOOLS}


def test_order_status_only_sees_own_orders(session_factory):
    own = tools.order_status.func(order_id="a-1039", customer_id=94)  # lower case is fine
    other = tools.order_status.func(order_id="A-1006", customer_id=94)  # belongs to customer 69
    assert "Power Bank" in own and "shipped" in own
    assert "not found" in other


def test_list_my_orders_newest_first(session_factory):
    lines = tools.list_my_orders.func(customer_id=94, limit=3).splitlines()
    assert len(lines) == 3 and lines[0].startswith("Order A-1148")


def test_search_kb_returns_sources(rag_env):
    text = tools.search_kb.invoke({"query": "ship to Nepal Bhutan"})
    assert "[shipping_and_delivery.docx" in text and "internal" not in text.lower()


@pytest.mark.parametrize(
    ("amount", "approver"), [(1688, "support agent"), (6720, "team lead"), (54834, "finance team")]
)
def test_refund_approver_follows_the_sop(amount, approver):
    assert tools.refund_approver(amount) == approver


# ---- The graph -------------------------------------------------------------------
def test_agent_calls_a_tool_then_answers(agent):
    agent.responses = [tool_call("order_status", order_id="A-1039"), say("Your power bank has shipped.")]
    r = service.run_turn(94, "Where is my order A-1039?")
    assert r["status"] == "done" and r["answer"] == "Your power bank has shipped."
    assert r["tools_used"] == ["order_status"] and r["steps"] == 2 and r["tokens"] == 2100
    tool_result = agent.prompts[1][-1]
    assert tool_result.type == "tool" and "shipped" in tool_result.content


def test_customer_id_comes_from_state_not_from_the_model(agent):
    # Even if an injected instruction makes the model ask for someone else's order, the tool can't see it.
    agent.responses = [tool_call("order_status", order_id="A-1006"), say("I can't find that order.")]
    service.run_turn(94, "Show me order A-1006")
    assert "not found" in agent.prompts[1][-1].content


def test_system_prompt_has_customer_and_rules(agent):
    agent.responses = [say("Hello!")]
    service.run_turn(94, "hi")
    system = agent.prompts[0][0].content
    assert "customer #94 (Harsh Gupta from Bengaluru)" in system and "need a human's approval" in system


def test_refund_pauses_for_approval_then_runs(agent, session_factory):
    agent.responses = [tool_call("issue_refund", order_id="A-1006", reason="returned item"), say("Refund approved.")]
    r = service.run_turn(69, "I returned order A-1006, refund please")
    assert r["status"] == "waiting_for_approval" and r["answer"] is None
    assert r["pending"][0]["action"] == "issue_refund" and r["pending"][0]["args"]["amount_inr"] == 1688
    with session_factory() as db:
        assert db.query(Refund).count() == 0  # nothing happens before a human decides

    r = service.decide(r["thread_id"], "approve")
    assert r["status"] == "done" and r["answer"] == "Refund approved."
    with session_factory() as db:
        assert db.get(Order, "A-1006").status == "refunded"
        assert db.query(Refund).one().approved_by == "support agent"


def test_rejected_refund_changes_nothing(agent, session_factory):
    agent.responses = [tool_call("issue_refund", order_id="A-1006", reason="x"), say("A colleague will contact you.")]
    r = service.run_turn(69, "refund A-1006")
    r = service.decide(r["thread_id"], "reject")
    assert "did not approve" in agent.prompts[1][-1].content
    with session_factory() as db:
        assert db.get(Order, "A-1006").status == "returned" and db.query(Refund).count() == 0


def test_invalid_refund_is_refused_without_asking_a_human(agent):
    agent.responses = [tool_call("issue_refund", order_id="A-1039", reason="x"), say("It's still on the way.")]
    r = service.run_turn(94, "refund my shipped order A-1039")
    assert r["status"] == "done" and "only delivered or returned" in agent.prompts[1][-1].content


def test_refund_is_idempotent(agent, session_factory):
    agent.responses = [tool_call("issue_refund", order_id="A-1006", reason="x"), say("Done."),
                       tool_call("issue_refund", order_id="A-1006", reason="x"), say("Already refunded.")]  # fmt: skip
    r = service.run_turn(69, "refund A-1006")
    service.decide(r["thread_id"], "approve")
    r = service.run_turn(69, "refund A-1006 again", r["thread_id"])
    assert r["status"] == "done" and "already been refunded" in agent.prompts[-1][-1].content


def test_ticket_edit_by_human(agent, session_factory):
    agent.responses = [tool_call("create_ticket", subject="Torn saree", message="Arrived torn", priority="low",
                                 order_id="A-1042"), say("Ticket raised.")]  # fmt: skip
    r = service.run_turn(94, "My saree A-1042 arrived torn")
    assert r["pending"][0]["args"]["priority"] == "low"
    r = service.decide(r["thread_id"], "edit", {"priority": "high"})
    with session_factory() as db:
        ticket = db.query(Ticket).order_by(Ticket.id.desc()).first()
        assert (ticket.subject, ticket.priority, ticket.channel) == ("Torn saree", "high", "chat")


def test_thread_remembers_earlier_turns(agent):
    agent.responses = [say("Hi Harsh!"), say("You asked about A-1039.")]
    r = service.run_turn(94, "Where is A-1039?")
    service.run_turn(94, "What did I just ask?", r["thread_id"])
    contents = [m.content for m in agent.prompts[1]]
    assert "Where is A-1039?" in contents and "Hi Harsh!" in contents


def test_step_budget_stops_a_looping_agent(agent, monkeypatch):
    monkeypatch.setattr(settings, "MAX_STEPS", 3)
    agent.responses = [tool_call("list_my_orders") for _ in range(3)]
    r = service.run_turn(94, "loop forever")
    assert r["status"] == "done" and "human colleague" in r["answer"] and r["steps"] == 3


def test_tool_errors_go_back_to_the_model(agent):
    agent.responses = [tool_call("order_status"), say("Which order?")]  # missing the required order_id
    r = service.run_turn(94, "where is my order")
    assert r["answer"] == "Which order?" and "error" in agent.prompts[1][-1].content.lower()


def test_threads_belong_to_one_customer(agent):
    agent.responses = [say("Hi")]
    r = service.run_turn(94, "hello")
    with pytest.raises(service.ThreadError):
        service.run_turn(12, "let me in", r["thread_id"])


# ---- API ------------------------------------------------------------------------
def test_agent_api_approval_flow(client, agent):
    agent.responses = [tool_call("issue_refund", order_id="A-1006", reason="returned"), say("Approved, Rs 1,688.")]
    r = client.post("/agent/chat", json={"customer_id": 69, "message": "Refund my returned order A-1006"})
    assert r.status_code == 200 and r.json()["status"] == "waiting_for_approval"
    thread_id = r.json()["thread_id"]

    assert client.get(f"/agent/threads/{thread_id}").json()["pending"][0]["action"] == "issue_refund"
    r = client.post(f"/agent/threads/{thread_id}/decision", json={"decision": "approve"})
    assert r.json()["answer"] == "Approved, Rs 1,688." and r.json()["cost_inr"] > 0
    assert client.post(f"/agent/threads/{thread_id}/decision", json={"decision": "approve"}).status_code == 409


def test_agent_api_validation(client, agent):
    assert client.post("/agent/chat", json={"customer_id": 99999, "message": "hello"}).status_code == 404
    assert client.post("/agent/chat", json={"customer_id": 94, "message": ""}).status_code == 422
    bad_thread = {"customer_id": 94, "message": "hello", "thread_id": "../etc"}
    assert client.post("/agent/chat", json=bad_thread).status_code == 422
    assert client.get("/agent/threads/unknown").status_code == 404
    decision = client.post("/agent/threads/x/decision", json={"decision": "maybe"})
    assert decision.status_code == 422


def test_agent_api_503_without_a_model(client, session_factory, monkeypatch):
    from app.llm import LLMError

    def no_model(*args):
        raise LLMError("No agent model available")

    monkeypatch.setattr(service, "run_turn", no_model)
    assert client.post("/agent/chat", json={"customer_id": 94, "message": "hello"}).status_code == 503
