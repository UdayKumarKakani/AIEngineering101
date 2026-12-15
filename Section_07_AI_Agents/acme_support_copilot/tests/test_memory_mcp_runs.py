"""Long-term memory, the MCP server and background runs."""

import asyncio
import json

import pytest
from mcp import Client

from app import llm
from app.agent import memory, service
from mcp_servers import acme_server
from tests.fake_chat_model import say
from tests.fake_llm import FakeLLM


# ---- Memory ---------------------------------------------------------------------
@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    fake = FakeLLM([])
    monkeypatch.setattr(llm, "chat", fake.chat)
    return fake


def test_remember_and_recall_facts(memory_col, fake):
    fake.replies = [json.dumps({"facts": ["Prefers replies in Hindi", "Lives in Pune"]})]
    assert memory.remember(94, "user: I live in Pune, please reply in Hindi") == ["Prefers replies in Hindi",
                                                                                 "Lives in Pune"]  # fmt: skip
    assert "Lives in Pune" in memory.recall(94, "where does the customer live")
    assert memory.recall(12, "where does the customer live") == []  # other customers see nothing


def test_new_fact_replaces_old_fact_on_the_same_topic(memory_col):
    memory.save_fact(94, "Customer lives in Pune city")
    memory.save_fact(94, "Customer lives in Hyderabad city")
    texts = [m["text"] for m in memory.list_memories(94)]
    assert texts == ["Customer lives in Hyderabad city"]


def test_episodes_and_forget(memory_col, fake):
    fake.replies = ["Asked about order A-1039; it had shipped."]
    memory.save_episode(94, "user: where is A-1039?")
    memory.save_fact(94, "Owns a power bank")
    assert memory.recent_episodes(94) == ["Asked about order A-1039; it had shipped."]
    one = memory.list_memories(94)[0]["id"]
    assert memory.forget(94, one) == 1 and len(memory.list_memories(94)) == 1
    assert memory.forget(94) == 1 and memory.list_memories(94) == []


def test_memories_reach_the_system_prompt(agent, memory_col):
    memory.save_fact(94, "Prefers replies in Hindi")
    agent.responses = [say("Namaste!")]
    service.run_turn(94, "hello, reply in my preferred language")
    assert "- Prefers replies in Hindi" in agent.prompts[0][0].content


def test_end_session_and_memory_api(client, agent, fake):
    agent.responses = [say("It has shipped.")]
    thread_id = service.run_turn(94, "I live in Pune. Where is A-1039?")["thread_id"]
    fake.replies = [json.dumps({"facts": ["Lives in Pune"]}), "Asked where A-1039 is; it had shipped."]
    r = client.post(f"/agent/threads/{thread_id}/end")
    assert r.status_code == 200 and r.json()["facts_saved"] == ["Lives in Pune"]
    memories = client.get("/customers/94/memories").json()
    assert {m["kind"] for m in memories} == {"fact", "episode"}
    assert client.delete(f"/customers/94/memories/{memories[0]['id']}").json() == {"deleted": 1}
    assert client.delete("/customers/94/memories").json() == {"deleted": 1}
    assert client.delete("/customers/94/memories/nope").status_code == 404


# ---- MCP server -----------------------------------------------------------------
def call_mcp(coro_fn):
    async def run():
        async with Client(acme_server.mcp) as c:  # in-process: no subprocess needed in tests
            return await coro_fn(c)

    return asyncio.run(run())


def test_mcp_lists_tools_resources_and_prompts():
    tools = call_mcp(lambda c: c.list_tools())
    assert {t.name for t in tools.tools} == {"search_kb", "order_status", "create_ticket"}
    order_tool = next(t for t in tools.tools if t.name == "order_status")
    assert order_tool.input_schema["required"] == ["order_id"]
    policy = call_mcp(lambda c: c.read_resource("policy://returns"))
    assert "30 days" in policy.contents[0].text


def test_mcp_tools_use_the_database(session_factory, monkeypatch):
    monkeypatch.setattr(acme_server, "SessionFactory", session_factory)
    r = call_mcp(lambda c: c.call_tool("order_status", {"order_id": "A-1042"}))
    assert "Silk Saree" in r.content[0].text and "Harsh Gupta" in r.content[0].text
    r = call_mcp(lambda c: c.call_tool("create_ticket", {"customer_id": 94, "subject": "Call back", "message": "Pls"}))
    assert r.content[0].text.startswith("Ticket #")
    prompt = call_mcp(lambda c: c.get_prompt("draft_reply", {"ticket_id": "1"}))
    assert "order_status" in prompt.messages[0].content.text


def test_mcp_staff_search_includes_internal_sops(rag_env):
    r = call_mcp(lambda c: c.call_tool("search_kb", {"query": "refund approval limits team lead finance"}))
    assert "internal_refund_approval_sop.md" in r.content[0].text


# ---- Background runs (Celery) ---------------------------------------------------
class FakeJob:
    id = "run-123"


def test_start_run_queues_a_job(client, monkeypatch):
    import worker

    queued = []
    monkeypatch.setattr(worker.run_agent_task, "delay", lambda *a: queued.append(a) or FakeJob())
    r = client.post("/runs", json={"customer_id": 94, "message": "Where is A-1039?"})
    assert r.status_code == 202 and r.json() == {"run_id": "run-123", "status": "PENDING", "result": None,
                                                 "error": None}  # fmt: skip
    assert queued == [(94, "Where is A-1039?")]


@pytest.mark.parametrize("error", ["broker", "result store"])
def test_run_503_when_redis_is_down(client, monkeypatch, error):
    from kombu.exceptions import OperationalError

    import worker

    def down(*args):
        # Celery raises OperationalError when the broker is down, RuntimeError when the result store is
        raise OperationalError("connection refused") if error == "broker" else RuntimeError("Retry limit exceeded")

    monkeypatch.setattr(worker.run_agent_task, "delay", down)
    assert client.post("/runs", json={"customer_id": 94, "message": "hello"}).status_code == 503


def test_worker_task_runs_the_agent(agent):
    import worker

    agent.responses = [say("Shipped!")]
    result = worker.run_agent_task.run(94, "Where is A-1039?")  # .run() executes the task body directly
    assert result["answer"] == "Shipped!"
