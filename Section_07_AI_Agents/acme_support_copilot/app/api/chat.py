"""Knowledge answers: customer questions answered from the Acme knowledge base, with citations."""

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app import llm
from app.llm import LLMError
from app.rag import answer as rag
from app.rag import settings
from app.schemas import ChatRequest, ChatResponse

router = APIRouter(tags=["knowledge answers"])


def _check_ready() -> None:
    if not rag.index_ready():
        raise HTTPException(status_code=503, detail="Knowledge base not indexed. Run: python -m app.rag.ingest")
    if not any(llm.is_available(m) for m in settings.ANSWER_MODELS):
        raise HTTPException(status_code=503, detail="AI answers unavailable: no model API key set")


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest):
    _check_ready()
    history = [t.model_dump() for t in body.history]
    try:
        result = rag.answer(body.message, history=history, audience="customer")
    except LLMError as e:
        raise HTTPException(status_code=503, detail=f"AI answers unavailable: {e}") from e
    return {
        "answer": result.answer,
        "citations": result.citations,
        "refused": result.refused,
        "question": result.question,
        "guardrail": result.guardrail,
        "model": result.model,
        "models_tried": result.tried,
        "latency_ms": round(result.latency_s * 1000),
        "cost_inr": round(result.cost_inr, 4),
    }


@router.post("/chat/stream")
def chat_stream(body: ChatRequest):
    # Check before streaming starts: once the 200 response begins, we can no longer return an error status.
    _check_ready()
    history = [t.model_dump() for t in body.history]
    return StreamingResponse(rag.stream_answer(body.message, history), media_type="text/plain; charset=utf-8")
