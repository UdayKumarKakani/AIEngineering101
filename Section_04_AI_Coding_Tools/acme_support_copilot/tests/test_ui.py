"""The Streamlit UI: its API client against the real app, and the page itself with the API down."""

from collections import Counter

import pytest
from streamlit.testing.v1 import AppTest

from ui.api_client import NEXT_ORDER_STATUS, AcmeClient, ApiError


@pytest.fixture
def api(client):
    # TestClient is an httpx.Client, so the UI's client can call the app without a running server.
    return AcmeClient(http=client)


def test_ticket_counts_match_seed(api, seed):
    assert api.ticket_counts() == {
        s: Counter(t["status"] for t in seed["tickets"])[s] for s in ("open", "in_progress", "resolved", "closed")
    }


def test_empty_filters_are_not_sent(api):
    assert api.search_orders(status=None, customer_id=None)["total"] == 1000
    assert api.list_customers(city="")["total"] == 200


def test_customer_and_orders(api, seed):
    assert api.get_customer(1)["id"] == 1
    assert len(api.customer_orders(1)) == sum(o["customer_id"] == 1 for o in seed["orders"])


def test_order_moves_to_next_status(api, seed):
    order = next(o for o in seed["orders"] if o["status"] == "placed")
    assert api.update_order_status(order["id"], NEXT_ORDER_STATUS["placed"])["status"] == "shipped"


def test_api_errors_carry_the_detail(api):
    with pytest.raises(ApiError) as err:
        api.get_order("A-9999")
    assert (err.value.status_code, err.value.detail) == (404, "Order not found")


def test_validation_errors_are_readable(api):
    with pytest.raises(ApiError) as err:
        api.create_ticket(customer_id=1, subject="x", message="hello there")
    assert err.value.status_code == 422
    assert "subject" in err.value.detail


def test_create_and_close_ticket(api):
    ticket = api.create_ticket(customer_id=1, subject="Parcel late", message="Still not delivered to Pune.")
    assert api.update_ticket_status(ticket["id"], "closed")["status"] == "closed"
    with pytest.raises(ApiError) as err:
        api.update_ticket_status(ticket["id"], "open")
    assert err.value.status_code == 409


def test_page_shows_error_when_api_is_down(monkeypatch):
    monkeypatch.setenv("ACME_API_URL", "http://127.0.0.1:9")  # nothing listens on port 9
    at = AppTest.from_file("../ui/streamlit_app.py", default_timeout=30).run()
    assert not at.exception
    assert "Cannot reach the API" in at.error[0].value
