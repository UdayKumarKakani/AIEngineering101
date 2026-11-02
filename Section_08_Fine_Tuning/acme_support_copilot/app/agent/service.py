"""Run the agent: one user turn, a human decision on a paused action, or the end of a session.

Used by the API (app/api/agent.py) and the background worker (worker.py), so both behave the same.
"""

import sqlite3
import time
import uuid
from functools import cache

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from app import llm
from app.agent import memory, settings, tracing
from app.agent.graph import build_graph


class ThreadError(Exception):
    """The thread does not exist, belongs to someone else, or is in the wrong state."""


@cache
def graph():
    """The compiled agent, with conversation state saved to SQLite so threads survive restarts."""
    connection = sqlite3.connect(str(settings.CHECKPOINT_DB), check_same_thread=False)
    return build_graph(checkpointer=SqliteSaver(connection))


def _config(thread_id: str) -> dict:
    # recursion_limit: a hard stop for LangGraph itself, above our own MAX_STEPS budget
    return {"configurable": {"thread_id": thread_id}, "callbacks": tracing.callbacks(),
            "recursion_limit": 4 * settings.MAX_STEPS}  # fmt: skip


def _cost_inr(messages) -> float:
    total = 0.0
    for m in messages:
        if isinstance(m, AIMessage) and m.usage_metadata:
            model = m.response_metadata.get("model_name", "")
            total += llm.cost_usd(model, m.usage_metadata["input_tokens"], m.usage_metadata["output_tokens"])
    return total * llm.USD_TO_INR


def _reply(thread_id: str, before: int, start: float) -> dict:
    state = graph().get_state(_config(thread_id))
    new = state.values["messages"][before:]
    pending = [i.value for i in state.interrupts]
    last = state.values["messages"][-1]
    return {
        "thread_id": thread_id,
        "status": "waiting_for_approval" if pending else "done",
        "answer": None if pending or not isinstance(last, AIMessage) else last.content,
        "pending": pending,
        "tools_used": [c["name"] for m in new if isinstance(m, AIMessage) for c in m.tool_calls],
        "steps": state.values.get("steps", 0),
        "tokens": state.values.get("tokens", 0),
        "cost_inr": round(_cost_inr(new), 4),
        "latency_ms": round((time.perf_counter() - start) * 1000),
    }


def run_turn(customer_id: int, message: str, thread_id: str | None = None) -> dict:
    """Send one customer message to the agent and run it until it answers or pauses for approval."""
    thread_id = thread_id or f"c{customer_id}-{uuid.uuid4().hex[:10]}"
    config = _config(thread_id)
    state = graph().get_state(config)
    if state.values and state.values.get("customer_id") != customer_id:
        raise ThreadError("This conversation belongs to another customer.")
    if state.interrupts:
        raise ThreadError("This conversation is waiting for a human decision.")
    before, start = len(state.values.get("messages", [])), time.perf_counter()
    # steps and tokens reset every turn: the budget is per user message
    graph().invoke({"messages": [HumanMessage(message)], "customer_id": customer_id, "steps": 0, "tokens": 0}, config)
    return _reply(thread_id, before, start)


def decide(thread_id: str, decision: str, args: dict | None = None) -> dict:
    """Resume a paused run with a human decision: "approve", "reject" or "edit" (with changed args)."""
    config = _config(thread_id)
    state = graph().get_state(config)
    if not state.interrupts:
        raise ThreadError("Nothing is waiting for approval in this conversation.")
    before, start = len(state.values["messages"]), time.perf_counter()
    value = {"decision": decision, "args": args or {}}
    graph().invoke(Command(resume={i.id: value for i in state.interrupts}), config)
    return _reply(thread_id, before, start)


def transcript(thread_id: str) -> list[dict]:
    state = graph().get_state(_config(thread_id))
    if not state.values:
        raise ThreadError("Unknown conversation.")
    rows = []
    for m in state.values["messages"]:
        role = {HumanMessage: "user", AIMessage: "assistant", ToolMessage: "tool"}.get(type(m), "other")
        rows.append({"role": role, "content": m.content if isinstance(m.content, str) else str(m.content),
                     "tool_calls": [c["name"] for c in getattr(m, "tool_calls", [])]})  # fmt: skip
    return rows


def thread_info(thread_id: str) -> dict:
    state = graph().get_state(_config(thread_id))
    if not state.values:
        raise ThreadError("Unknown conversation.")
    return {"thread_id": thread_id, "customer_id": state.values["customer_id"], "messages": transcript(thread_id),
            "pending": [i.value for i in state.interrupts]}  # fmt: skip


def end_session(thread_id: str) -> dict:
    """Write long-term memory from a finished conversation: durable facts + a one-line episode summary."""
    info = thread_info(thread_id)
    text = "\n".join(f"{m['role']}: {m['content']}" for m in info["messages"] if m["role"] in ("user", "assistant"))
    facts = memory.remember(info["customer_id"], text)
    episode = memory.save_episode(info["customer_id"], text)
    return {"thread_id": thread_id, "facts_saved": facts, "episode": episode}
