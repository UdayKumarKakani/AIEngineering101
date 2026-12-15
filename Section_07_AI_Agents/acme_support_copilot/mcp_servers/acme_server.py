"""Acme MCP server: the support tools, available to ANY MCP host — Claude Code, Claude Desktop, your own agent.

This server is for Acme SUPPORT STAFF (not customers), so search_kb also sees internal SOPs and order_status can
look up any order. The host (e.g. Claude Code) asks the human before each tool call that changes data.

    python mcp_servers/acme_server.py                       # stdio (how hosts start it)
    python mcp_servers/acme_server.py --http                # standalone: http://127.0.0.1:8001/mcp (API uses 8000)
    claude mcp add acme -- /ABS/PATH/.venv/bin/python /ABS/PATH/mcp_servers/acme_server.py
    claude mcp add --transport http acme http://127.0.0.1:8001/mcp
    npx @modelcontextprotocol/inspector /ABS/PATH/.venv/bin/python /ABS/PATH/mcp_servers/acme_server.py

Never print() in a stdio server: stdout carries the protocol. Log to stderr.
"""

import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Literal

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

from mcp.server.mcpserver import MCPServer  # noqa: E402  (after sys.path so `app` imports work)

from app.db import SessionLocal  # noqa: E402
from app.models import Customer, Order, Ticket  # noqa: E402
from app.rag import answer as rag  # noqa: E402
from app.rag import loaders, settings  # noqa: E402
from app.seed import load_seed  # noqa: E402

logging.basicConfig(stream=sys.stderr, level=logging.INFO)
log = logging.getLogger("acme-mcp")

mcp = MCPServer("acme", instructions="Tools for Acme customer-support staff: help documents, orders and tickets.")
SessionFactory = SessionLocal  # tests swap this for an in-memory database


@mcp.tool()
def search_kb(query: str, include_internal: bool = True) -> str:
    """Search Acme's help documents and (for staff) internal SOPs. Returns the top passages with their sources."""
    chunks = rag.context_for(query, audience="agent" if include_internal else "customer")
    log.info("search_kb %r → %d chunks", query, len(chunks))
    return "\n\n".join(f"[{c['meta']['source']}] {c['text']}" for c in chunks[:4]) or "No matching documents."


@mcp.tool()
def order_status(order_id: str) -> str:
    """Get any Acme order by id (like A-1042): customer, product, amount, payment method and status."""
    with SessionFactory() as db:
        order = db.get(Order, order_id.strip().upper())
        if order is None:
            return f"Order {order_id} not found."
        customer = db.get(Customer, order.customer_id)
        return (f"Order {order.id} for customer #{customer.id} {customer.name} ({customer.city}): {order.product} "
                f"x{order.quantity}, Rs {order.amount_inr:,.0f}, {order.payment_method}, status {order.status}, "
                f"ordered {order.created_at:%d %b %Y}")  # fmt: skip


@mcp.tool()
def create_ticket(
    customer_id: int, subject: str, message: str, priority: Literal["low", "medium", "high"] = "medium"
) -> str:
    """Create a support ticket for a customer. Changes data: the host should ask the user before calling it."""
    with SessionFactory() as db:
        if db.get(Customer, customer_id) is None:
            return f"Customer {customer_id} not found."
        ticket = Ticket(customer_id=customer_id, subject=subject[:200], message=message, channel="phone",
                        priority=priority, status="open", created_at=datetime.now())  # fmt: skip
        db.add(ticket)
        db.commit()
        log.info("created ticket %d", ticket.id)
        return f"Ticket #{ticket.id} created for customer {customer_id} with {priority} priority."


@mcp.resource("policy://returns")
def returns_policy() -> str:
    """The current Acme returns and refunds policy (text of returns_policy_2026.pdf)."""
    pages = loaders.load_pdf(settings.KB_DIR / "returns_policy_2026.pdf", ocr=False)
    return "\n\n".join(p["text"] for p in pages)


@mcp.prompt()
def draft_reply(ticket_id: int) -> str:
    """A ready-made prompt: draft a reply to a ticket, using the order facts and the help documents."""
    with SessionFactory() as db:
        t = db.get(Ticket, ticket_id)
        if t is None:
            return f"Ticket {ticket_id} does not exist."
        return (f"Draft a short, warm reply to Acme support ticket #{t.id}.\nSubject: {t.subject}\n"
                f"Message: {t.message}\nOrder: {t.order_id or 'none'}\n"
                "First use order_status and search_kb to check the facts. Never invent policies or dates.")  # fmt: skip


if __name__ == "__main__":
    with SessionLocal() as db:
        load_seed(db)  # creates acme.db on first run
    if "--http" in sys.argv:
        mcp.run(transport="streamable-http", host="127.0.0.1", port=8001)  # many clients, until Ctrl+C
    else:
        mcp.run()  # stdio by default
