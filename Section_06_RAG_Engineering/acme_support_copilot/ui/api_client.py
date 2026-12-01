"""Small HTTP client for the Acme API — the only place the Streamlit UI talks to the backend."""

import os
from collections.abc import Iterator

import httpx

API_URL = os.getenv("ACME_API_URL", "http://127.0.0.1:8000")
CHAT_TIMEOUT = 60  # seconds — an answer needs retrieval plus an LLM call, far slower than a database read
MAX_HISTORY = 20  # ChatRequest accepts at most 20 earlier turns

# Mirrors ALLOWED_TRANSITIONS in app/api/orders.py, so the UI only offers moves the API accepts.
NEXT_ORDER_STATUS = {"placed": "shipped", "shipped": "delivered", "delivered": "returned", "returned": "refunded"}


class ApiError(Exception):
    """The API answered with an error status; `detail` is FastAPI's error message."""

    def __init__(self, status_code: int, detail: str):
        super().__init__(f"{status_code}: {detail}")
        self.status_code = status_code
        self.detail = detail


def _raise_for_error(response: httpx.Response) -> None:
    """Turn an error response into ApiError with FastAPI's message. Call it after the body has been read."""
    if not response.is_error:
        return
    is_json = response.headers.get("content-type", "").startswith("application/json")
    detail = response.json().get("detail", response.text) if is_json else response.text[:200]
    if isinstance(detail, list):  # 422: FastAPI sends one entry per invalid field
        detail = "; ".join(f"{e['loc'][-1]}: {e['msg']}" for e in detail)
    raise ApiError(response.status_code, detail)


def _chat_body(message: str, history: list[dict] | None) -> dict:
    turns = [{"role": t["role"], "content": t["content"]} for t in (history or [])]
    return {"message": message, "history": turns[-MAX_HISTORY:]}


def _clean(params: dict) -> dict:
    # Drop empty filters so "All" in a dropdown means "no filter".
    return {k: v for k, v in params.items() if v not in (None, "")}


class AcmeClient:
    def __init__(self, http: httpx.Client | None = None):
        # Tests pass FastAPI's TestClient (an httpx.Client) to call the app without a server.
        self.http = http or httpx.Client(base_url=API_URL, timeout=10)

    def _send(self, method: str, path: str, **kwargs):
        response = self.http.request(method, path, **kwargs)
        _raise_for_error(response)
        return response.json()

    def health(self) -> dict:
        return self._send("GET", "/health")

    def list_customers(self, city: str | None = None, page: int = 1, page_size: int = 20) -> dict:
        return self._send("GET", "/customers", params=_clean({"city": city, "page": page, "page_size": page_size}))

    def get_customer(self, customer_id: int) -> dict:
        return self._send("GET", f"/customers/{customer_id}")

    def customer_orders(self, customer_id: int) -> list[dict]:
        return self._send("GET", f"/customers/{customer_id}/orders")

    def search_orders(self, page: int = 1, page_size: int = 20, **filters) -> dict:
        return self._send("GET", "/orders/search", params=_clean({**filters, "page": page, "page_size": page_size}))

    def get_order(self, order_id: str) -> dict:
        return self._send("GET", f"/orders/{order_id}")

    def update_order_status(self, order_id: str, status: str) -> dict:
        return self._send("PATCH", f"/orders/{order_id}/status", json={"status": status})

    def list_tickets(self, page: int = 1, page_size: int = 20, **filters) -> dict:
        return self._send("GET", "/tickets", params=_clean({**filters, "page": page, "page_size": page_size}))

    def get_ticket(self, ticket_id: int) -> dict:
        return self._send("GET", f"/tickets/{ticket_id}")

    def create_ticket(self, **ticket) -> dict:
        return self._send("POST", "/tickets", json=_clean(ticket))

    def update_ticket_status(self, ticket_id: int, status: str) -> dict:
        return self._send("PATCH", f"/tickets/{ticket_id}/status", json={"status": status})

    def ticket_counts(self) -> dict[str, int]:
        """Number of tickets per status — reads only `total`, so each call fetches one row."""
        return {
            s: self.list_tickets(status=s, page_size=1)["total"] for s in ("open", "in_progress", "resolved", "closed")
        }

    # ---- Knowledge answers (RAG) ----------------------------------------------
    def ask(self, message: str, history: list[dict] | None = None) -> dict:
        """Answer a customer question from the help documents: answer, citations, refused, model, cost..."""
        return self._send("POST", "/chat", json=_chat_body(message, history), timeout=CHAT_TIMEOUT)

    def ask_stream(self, message: str, history: list[dict] | None = None) -> Iterator[str]:
        """Yield the answer as it is written, then its "Sources:" lines."""
        with self.http.stream("POST", "/chat/stream", json=_chat_body(message, history), timeout=CHAT_TIMEOUT) as r:
            if r.is_error:
                r.read()  # a streamed response has no body until it is read
                _raise_for_error(r)
            yield from r.iter_text()
