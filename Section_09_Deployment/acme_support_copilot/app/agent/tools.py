"""The support agent's tools.

Good tools matter more than clever prompts. Every tool here:
- has a clear name and a docstring written FOR THE MODEL (it becomes the tool description)
- has typed arguments, so LangChain generates the JSON schema and validates the model's arguments
- returns text the model can read — including errors, so it can fix its own call — and never raises
- is scoped to the signed-in customer: `customer_id` comes from the graph state, never from the model,
  so a prompt-injected "refund order A-1006" for someone else's order simply finds nothing
- RISKY tools (create_ticket, issue_refund) pause the graph with interrupt() until a human decides
"""

import json
from datetime import datetime
from typing import Annotated, Literal

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState
from langgraph.types import interrupt

from app import triage
from app.agent import settings
from app.db import SessionLocal
from app.llm import LLMError
from app.models import Customer, Order, Refund, Ticket
from app.rag import answer as rag

SessionFactory = SessionLocal  # tests swap this for an in-memory database
CustomerId = Annotated[int, InjectedState("customer_id")]  # hidden from the model; filled from the graph state

REFUNDABLE = {"delivered", "returned"}  # delivered = damaged/wrong item (no return needed); returned = normal refund


def describe(order: Order) -> str:
    return (f"Order {order.id}: {order.product} x{order.quantity}, Rs {order.amount_inr:,.0f}, paid by "
            f"{order.payment_method}, status {order.status}, ordered on {order.created_at:%d %b %Y}")  # fmt: skip


def _own_order(db, order_id: str, customer_id: int) -> Order | None:
    order = db.get(Order, order_id.strip().upper())
    return order if order is not None and order.customer_id == customer_id else None


def _decision(value) -> tuple[str, dict]:
    """A human's answer to interrupt(): "approve", "reject", or {"decision": "edit", "args": {...}}."""
    if isinstance(value, str):
        return value, {}
    return value.get("decision", "reject"), value.get("args") or {}


# ---------------------------------------------------------------------------
# Read-only tools
# ---------------------------------------------------------------------------
@tool
def search_kb(query: str) -> str:
    """Search Acme's help documents: returns and refunds, shipping and delivery, payments, warranty, account,
    membership and product questions. Use it for ANY policy question and answer from what it returns.
    `query` is a short search phrase, e.g. "return window electronics"."""
    chunks = rag.context_for(query, audience="customer")
    if not chunks:
        return "No help documents matched. Tell the customer you'll pass the question to a human agent."
    return "\n\n".join(f"[{c['meta']['source']}, updated {c['meta'].get('updated_at', '')}]\n{c['text']}"
                       for c in chunks[:4])  # fmt: skip


@tool
def order_status(order_id: str, customer_id: CustomerId) -> str:
    """Look up ONE of this customer's orders by its id (like A-1042): product, amount, payment method, status
    (placed, shipped, delivered, returned, refunded) and order date."""
    with SessionFactory() as db:
        order = _own_order(db, order_id, customer_id)
        if order is None:
            return f"Order {order_id} was not found for this customer. Ask them to check the order id."
        refund = db.query(Refund).filter_by(order_id=order.id).first()
        extra = f" Refund of Rs {refund.amount_inr:,.0f} issued on {refund.created_at:%d %b %Y}." if refund else ""
        return describe(order) + "." + extra


@tool
def list_my_orders(customer_id: CustomerId, limit: int = 5) -> str:
    """List this customer's most recent orders (newest first). Use it when they don't give an order id."""
    with SessionFactory() as db:
        orders = (db.query(Order).filter_by(customer_id=customer_id)
                  .order_by(Order.created_at.desc()).limit(min(max(limit, 1), 20)).all())  # fmt: skip
        return "\n".join(describe(o) for o in orders) or "This customer has no orders."


@tool
def triage_ticket(subject: str, message: str) -> str:
    """Classify a support request: intent (27 labels), priority (low/medium/high) and a one-line summary.
    Use it before create_ticket to choose the priority."""
    try:
        out = triage.triage(subject, message)
    except LLMError as e:
        return f"Triage unavailable ({e}). Choose the priority yourself."
    return out.result.model_dump_json()


# ---------------------------------------------------------------------------
# Risky tools: they change data, so a human approves first
# ---------------------------------------------------------------------------
@tool
def create_ticket(
    subject: str,
    message: str,
    priority: Literal["low", "medium", "high"],
    customer_id: CustomerId,
    order_id: str | None = None,
) -> str:
    """Raise a support ticket for this customer so a human agent follows up. Needs human approval.
    Use it for complaints, damaged items or anything you cannot solve yourself."""
    args = {"subject": subject, "message": message, "priority": priority, "order_id": order_id}
    decision, edits = _decision(interrupt({"action": "create_ticket", "args": args, "approver": "support agent",
                                           "question": "Create this ticket?"}))  # fmt: skip
    if decision == "reject":
        return "A human support agent rejected creating this ticket. Tell the customer a colleague will review it."
    args |= {k: v for k, v in edits.items() if k in args}  # "edit": the human may change any field

    # Side effects only AFTER interrupt(): when the graph resumes, this function runs again from the top.
    with SessionFactory() as db:
        if args["order_id"] and _own_order(db, args["order_id"], customer_id) is None:
            return f"Order {args['order_id']} does not belong to this customer; ticket not created."
        ticket = Ticket(customer_id=customer_id, order_id=args["order_id"] and args["order_id"].strip().upper(),
                        subject=args["subject"][:200], message=args["message"], channel="chat",
                        priority=args["priority"], status="open", created_at=datetime.now())  # fmt: skip
        db.add(ticket)
        db.commit()
        return f"Ticket #{ticket.id} created with {ticket.priority} priority. A human agent will reply within 24 hours."


def refund_approver(amount_inr: float) -> str:
    if amount_inr > settings.FINANCE_ABOVE_INR:
        return "finance team"
    return "team lead" if amount_inr > settings.TEAM_LEAD_ABOVE_INR else "support agent"


@tool
def issue_refund(order_id: str, reason: str, customer_id: CustomerId) -> str:
    """Refund one of this customer's orders in full. Only for returned orders, or delivered orders that arrived
    damaged or wrong. Needs human approval. Never use it for more than one order per request."""
    with SessionFactory() as db:  # read-only checks first: no point asking a human about an invalid refund
        order = _own_order(db, order_id, customer_id)
        if order is None:
            return f"Order {order_id} was not found for this customer. No refund issued."
        if db.query(Refund).filter_by(order_id=order.id).first() or order.status == "refunded":
            return f"Order {order.id} has already been refunded. Nothing more to do."
        if order.status not in REFUNDABLE:
            return (f"Order {order.id} is {order.status}; only delivered or returned orders can be refunded. "
                    "A placed order can be cancelled instead; a shipped one can be refused at delivery.")  # fmt: skip
        amount, order_key = order.amount_inr, order.id

    approver = refund_approver(amount)
    request = {"action": "issue_refund", "approver": approver, "question": "Issue this refund?",
               "args": {"order_id": order_key, "amount_inr": amount, "reason": reason}}  # fmt: skip
    decision, _ = _decision(interrupt(request))
    if decision != "approve":  # refunds can't be edited, only approved or rejected
        return f"The {approver} did not approve this refund. Tell the customer a colleague will contact them."

    with SessionFactory() as db:
        order = db.get(Order, order_key)
        if db.query(Refund).filter_by(order_id=order_key).first() is None:  # idempotent: never refund twice
            db.add(Refund(order_id=order_key, amount_inr=amount, reason=reason, approved_by=approver,
                          created_at=datetime.now()))  # fmt: skip
            order.status = "refunded"
            db.commit()
    return (f"Refund of Rs {amount:,.0f} for order {order_key} approved by the {approver}. It reaches the original "
            "payment method in 1 to 7 business days depending on the method (see the returns policy).")  # fmt: skip


TOOLS = [search_kb, order_status, list_my_orders, triage_ticket, create_ticket, issue_refund]
RISKY_TOOLS = {"create_ticket", "issue_refund"}


def tool_specs() -> str:
    """The JSON schemas the model actually sees — useful for debugging tool descriptions."""
    from langchain_core.utils.function_calling import convert_to_openai_tool

    return json.dumps([convert_to_openai_tool(t) for t in TOOLS], indent=1)


def customer_name(customer_id: int) -> str:
    with SessionFactory() as db:
        c = db.get(Customer, customer_id)
        return f"{c.name} from {c.city}" if c else "unknown customer"
