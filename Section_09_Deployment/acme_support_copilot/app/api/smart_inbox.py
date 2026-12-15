"""Smart inbox endpoints: AI triage and streamed draft replies."""

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app import llm, triage
from app.db import DbSession
from app.llm import LLMError
from app.models import Customer, Order, Ticket
from app.schemas import TriageRequest, TriageResponse

router = APIRouter(tags=["smart inbox"])

def _run_info(outcome: triage.Outcome) -> dict:
    return {
        "model": outcome.model,
        "models_tried": outcome.tried,
        "latency_ms": round(outcome.latency_s * 1000),
        "cost_inr": round(outcome.cost_inr, 4),
    }


@router.post("/tickets/triage", response_model=TriageResponse)
def triage_ticket(body: TriageRequest):
    try:
        outcome = triage.triage(body.subject, body.message)
    except LLMError as e:
        raise HTTPException(status_code=503, detail=f"AI triage unavailable: {e}") from e
    return {**outcome.result.model_dump(), **_run_info(outcome)}


@router.post("/tickets/{ticket_id}/draft-reply")
def draft_reply(ticket_id: int, db: DbSession):
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    # Check before streaming starts: once the 200 response begins, we can no longer return an error status.
    if not llm.is_available(triage.REPLY_MODEL):
        raise HTTPException(status_code=503, detail="AI replies unavailable: model API key not set")
    customer = db.get(Customer, ticket.customer_id)
    order = db.get(Order, ticket.order_id) if ticket.order_id else None

    def as_dict(row):
        return {c.name: getattr(row, c.name) for c in row.__table__.columns} if row else None

    stream = triage.stream_draft_reply(as_dict(ticket), as_dict(customer), as_dict(order))
    return StreamingResponse(stream, media_type="text/plain; charset=utf-8")
