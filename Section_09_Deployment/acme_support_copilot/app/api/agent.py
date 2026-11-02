"""Support agent endpoints: chat with the agent, approve or reject its risky actions, and manage memory."""

import openai
from fastapi import APIRouter, HTTPException

from app.agent import memory, service
from app.db import DbSession
from app.llm import LLMError
from app.models import Customer
from app.schemas import AgentChatRequest, AgentReply, Decision, MemoryOut, SessionSummary, ThreadId, ThreadOut

router = APIRouter(tags=["support agent"])

AI_ERRORS = (LLMError, openai.APIError)


def _call(fn, *args):
    try:
        return fn(*args)
    except service.ThreadError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    except AI_ERRORS as e:
        raise HTTPException(status_code=503, detail=f"AI agent unavailable: {e}") from e


@router.post("/agent/chat", response_model=AgentReply)
def agent_chat(body: AgentChatRequest, db: DbSession):
    if db.get(Customer, body.customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return _call(service.run_turn, body.customer_id, body.message, body.thread_id)


@router.post("/agent/threads/{thread_id}/decision", response_model=AgentReply)
def agent_decision(thread_id: ThreadId, body: Decision):
    """A human approves, rejects or edits the action the agent is waiting on."""
    return _call(service.decide, thread_id, body.decision, body.args)


@router.get("/agent/threads/{thread_id}", response_model=ThreadOut)
def agent_thread(thread_id: ThreadId):
    try:
        return service.thread_info(thread_id)
    except service.ThreadError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


@router.post("/agent/threads/{thread_id}/end", response_model=SessionSummary)
def agent_end_session(thread_id: ThreadId):
    """End a conversation: save durable facts and a session summary to the customer's long-term memory."""
    return _call(service.end_session, thread_id)


@router.get("/customers/{customer_id}/memories", response_model=list[MemoryOut])
def list_memories(customer_id: int):
    return memory.list_memories(customer_id)


@router.delete("/customers/{customer_id}/memories")
def forget_all(customer_id: int) -> dict:
    return {"deleted": memory.forget(customer_id)}


@router.delete("/customers/{customer_id}/memories/{memory_id}")
def forget_one(customer_id: int, memory_id: str) -> dict:
    deleted = memory.forget(customer_id, memory_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"deleted": deleted}
