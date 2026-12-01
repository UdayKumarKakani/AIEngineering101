"""Acme Support Desk — a Streamlit front end for the support team, with Ask Acme (answers from the help docs).

Start the API first, then the UI, from the acme_support_copilot folder:
    uvicorn app.main:app --reload
    streamlit run ui/streamlit_app.py
The UI never touches acme.db directly; every read and write goes through the API (ui/api_client.py).
"""

from datetime import date

import httpx
import streamlit as st
from api_client import API_URL, NEXT_ORDER_STATUS, AcmeClient, ApiError

ORDER_STATUSES = ["placed", "shipped", "delivered", "returned", "refunded"]
TICKET_STATUSES = ["open", "in_progress", "resolved", "closed"]
PRIORITIES = ["low", "medium", "high"]
CHANNELS = ["email", "chat", "whatsapp", "phone"]
ALL = "All"
EXAMPLE_QUESTIONS = [
    "Is shipping free?",
    "Can I return earbuds after two weeks?",
    "Do you ship to Nepal?",
    "How long does a UPI refund take?",
    "Who is the CEO of Acme?",
]

st.set_page_config(page_title="Acme Support Desk", page_icon="🛒", layout="wide")


@st.cache_resource
def get_client() -> AcmeClient:
    return AcmeClient()


api = get_client()


def call(fn, *args, **kwargs):
    """Run one API call; show API errors in the page instead of a stack trace."""
    try:
        return fn(*args, **kwargs)
    except ApiError as e:
        st.error(f"{e.status_code} — {e.detail}")
    except httpx.TimeoutException:
        st.error("The API took too long to answer. Try again in a moment.")
    except httpx.HTTPError:
        st.error(f"Cannot reach the API at {API_URL}. Start it with `uvicorn app.main:app --reload`.")
        st.stop()
    return None


def flash(message: str) -> None:
    """Rerun so the page shows fresh data, and keep the success message across that rerun."""
    st.session_state["flash"] = message
    st.rerun()


def none_if_all(value):
    return None if value == ALL else value


def pager(key: str, total: int, page_size: int = 20) -> int:
    pages = max(1, -(-total // page_size))
    page = st.number_input(f"Page (of {pages})", min_value=1, max_value=pages, value=1, key=key)
    st.caption(f"{total} result(s)")
    return int(page)


def dashboard():
    st.header("Dashboard")
    counts = call(api.ticket_counts)
    if counts:
        cols = st.columns(4)
        for col, (status, n) in zip(cols, counts.items(), strict=True):
            col.metric(status.replace("_", " ").title(), n)

    st.subheader("Open high-priority tickets")
    urgent = call(api.list_tickets, status="open", priority="high", page_size=10)
    if urgent:
        st.dataframe(urgent["items"], hide_index=True)


def customers_page():
    st.header("Customers")
    city = st.text_input("City (exact, e.g. Pune) — leave empty for all")
    first = call(api.list_customers, city=city or None, page_size=1)
    if first:
        page = pager("customers_page", first["total"])
        result = call(api.list_customers, city=city or None, page=page)
        st.dataframe(result["items"], hide_index=True)

    st.subheader("Customer details")
    customer_id = st.number_input("Customer id", min_value=1, value=1, step=1)
    customer = call(api.get_customer, int(customer_id))
    if customer:
        st.write(f"**{customer['name']}** · {customer['email']} · {customer['phone']}")
        st.caption(f"{customer['city']}, {customer['state']}")
        orders = call(api.customer_orders, int(customer_id))
        st.caption(f"{len(orders)} order(s), newest first")
        st.dataframe(orders, hide_index=True)


def orders_page():
    st.header("Orders")
    c1, c2, c3, c4 = st.columns(4)
    status = c1.selectbox("Status", [ALL, *ORDER_STATUSES])
    customer_id = c2.number_input("Customer id (0 = any)", min_value=0, value=0, step=1)
    date_from = c3.date_input("From", value=None, min_value=date(2025, 1, 1))
    date_to = c4.date_input("To", value=None, min_value=date(2025, 1, 1))
    filters = {
        "status": none_if_all(status),
        "customer_id": int(customer_id) or None,
        "date_from": date_from.isoformat() if date_from else None,
        "date_to": date_to.isoformat() if date_to else None,
    }
    first = call(api.search_orders, page_size=1, **filters)
    if first:
        page = pager("orders_page", first["total"])
        result = call(api.search_orders, page=page, **filters)
        st.dataframe(result["items"], hide_index=True)

    st.subheader("Order details")
    order_id = st.text_input("Order id", value="A-1042").strip()
    order = call(api.get_order, order_id) if order_id else None
    if order:
        st.write(
            f"**{order['product']}** × {order['quantity']} · ₹{order['amount_inr']:,.2f} · {order['payment_method']}"
        )
        st.write(f"Status: `{order['status']}`")
        next_status = NEXT_ORDER_STATUS.get(order["status"])
        if next_status and st.button(f"Move to {next_status}"):
            if call(api.update_order_status, order_id, next_status):
                flash(f"{order_id} is now {next_status}")
        elif not next_status:
            st.info("Refunded orders are final.")


def tickets_page():
    st.header("Tickets")
    queue, detail, new = st.tabs(["Queue", "Ticket details", "Raise a ticket"])

    with queue:
        c1, c2, c3 = st.columns(3)
        filters = {
            "status": none_if_all(c1.selectbox("Status", [ALL, *TICKET_STATUSES])),
            "priority": none_if_all(c2.selectbox("Priority", [ALL, *PRIORITIES])),
            "customer_id": int(c3.number_input("Customer id (0 = any)", min_value=0, value=0, step=1)) or None,
        }
        first = call(api.list_tickets, page_size=1, **filters)
        if first:
            page = pager("tickets_page", first["total"])
            result = call(api.list_tickets, page=page, **filters)
            st.dataframe(result["items"], hide_index=True)

    with detail:
        ticket_id = st.number_input("Ticket id", min_value=1, value=1, step=1)
        ticket = call(api.get_ticket, int(ticket_id))
        if ticket:
            st.write(f"**{ticket['subject']}** · {ticket['channel']} · priority {ticket['priority']}")
            st.write(ticket["message"])
            if ticket["order_id"]:
                st.caption(f"About order {ticket['order_id']}")
            if ticket["status"] == "closed":
                st.info("Closed tickets cannot be reopened.")
            else:
                choice = st.selectbox("Status", TICKET_STATUSES, index=TICKET_STATUSES.index(ticket["status"]))
                if st.button("Update status") and call(api.update_ticket_status, int(ticket_id), choice):
                    flash(f"Ticket {ticket_id} is now {choice}")
            if st.button("Suggest a reply from help docs"):
                suggest_reply(ticket)

    with new, st.form("new_ticket", clear_on_submit=True):
        customer_id = st.number_input("Customer id", min_value=1, value=1, step=1)
        order_id = st.text_input("Order id (optional, must belong to this customer)")
        subject = st.text_input("Subject")
        message = st.text_area("Message")
        c1, c2 = st.columns(2)
        channel = c1.selectbox("Channel", CHANNELS)
        priority = c2.selectbox("Priority", PRIORITIES, index=1)
        if st.form_submit_button("Create ticket"):
            created = call(
                api.create_ticket,
                customer_id=int(customer_id),
                order_id=order_id.strip() or None,
                subject=subject,
                message=message,
                channel=channel,
                priority=priority,
            )
            if created:
                st.success(f"Ticket #{created['id']} created (status {created['status']})")


def show_citations(citations: list[dict]) -> None:
    for c in citations:
        page = f", page {c['page']}" if c["page"] > 0 else ""
        st.caption(f"[{c['n']}] {c['title']} — {c['source']}{page}")


def suggest_reply(ticket: dict) -> None:
    """A draft reply grounded in the help docs. Read-only: the ticket itself is not changed."""
    with st.spinner("Searching the help documents..."):
        result = call(api.ask, f"{ticket['subject']}\n\n{ticket['message']}")
    if not result:
        return
    if result["refused"]:
        st.info("The help documents don't cover this ticket.")
        return
    with st.container(border=True):
        st.caption("Draft — check it before you send it")
        st.write(result["answer"])
        show_citations(result["citations"])


def show_answer(turn: dict) -> None:
    """One assistant turn: the answer, its sources and how it was produced."""
    if turn.get("refused"):
        st.info(turn["content"])
    else:
        st.write(turn["content"])
    show_citations(turn.get("citations", []))
    if meta := turn.get("meta"):
        with st.expander("Details"):
            st.write(f"Searched: *{meta['question']}*")
            if meta["guardrail"]:
                st.write(f"Guardrail: {meta['guardrail']}")
            st.caption(
                f"{meta['model'] or 'no model'} (tried {', '.join(meta['models_tried']) or 'none'}) · "
                f"{meta['latency_ms']} ms · ₹{meta['cost_inr']:.4f}"
            )


def answer(question: str, history: list[dict], streaming: bool) -> dict | None:
    """Ask the API and draw the reply. Returns the turn to keep in the chat, or None on an error."""
    if streaming:
        text = call(st.write_stream, api.ask_stream(question, history))
        return {"role": "assistant", "content": text} if text else None
    with st.spinner("Searching the help documents..."):
        result = call(api.ask, question, history)
    if not result:
        return None
    turn = {
        "role": "assistant",
        "content": result["answer"],
        "refused": result["refused"],
        "citations": result["citations"],
        "meta": {k: result[k] for k in ("question", "guardrail", "model", "models_tried", "latency_ms", "cost_inr")},
    }
    show_answer(turn)
    return turn


def ask_acme_page():
    st.header("Ask Acme")
    st.caption("Answers come only from Acme's customer help documents, with sources. Internal SOPs are never used.")
    chat = st.session_state.setdefault("chat", [])
    streaming = st.sidebar.toggle("Stream answers", value=False)
    if chat and st.sidebar.button("New conversation"):
        chat.clear()
        st.session_state.pop("example", None)  # or the last example question would be asked again
        st.rerun()

    for turn in chat:
        with st.chat_message(turn["role"]):
            if turn["role"] == "assistant":
                show_answer(turn)
            else:
                st.write(turn["content"])

    question = st.chat_input("Ask about returns, shipping, payments…")
    if not chat and not question:
        question = st.pills("Try one of these", EXAMPLE_QUESTIONS, key="example")
    if not question:
        return

    history = [{"role": t["role"], "content": t["content"]} for t in chat]
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        turn = answer(question, history, streaming)
    if turn:  # keep the conversation only when the API answered
        chat += [{"role": "user", "content": question}, turn]


PAGES = {
    "Dashboard": dashboard,
    "Customers": customers_page,
    "Orders": orders_page,
    "Tickets": tickets_page,
    "Ask Acme": ask_acme_page,
}

st.sidebar.title("🛒 Acme Support Desk")
choice = st.sidebar.radio("Go to", list(PAGES))
st.sidebar.caption(f"API: {API_URL}")
if message := st.session_state.pop("flash", None):
    st.success(message)
PAGES[choice]()
