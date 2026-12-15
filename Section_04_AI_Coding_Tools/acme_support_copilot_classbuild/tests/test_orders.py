"""Order endpoint tests."""

from datetime import datetime

import pytest

from app.api.orders import ALLOWED_TRANSITIONS


def _order_id_with_status(seed, status):
    return next(order["id"] for order in seed["orders"] if order["status"] == status)


def test_list_orders_is_paginated_and_newest_first(client):
    response = client.get("/orders", params={"page_size": 10})

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"items", "total", "page", "page_size"}
    assert body["total"] == 1_000
    assert body["page"] == 1
    assert body["page_size"] == 10
    order_keys = [(datetime.fromisoformat(item["created_at"]), item["id"]) for item in body["items"]]
    assert order_keys == sorted(order_keys, key=lambda item: (-item[0].timestamp(), item[1]))


def test_get_order_a_1001(client, seed):
    expected = next(order for order in seed["orders"] if order["id"] == "A-1001")

    response = client.get("/orders/A-1001")

    assert response.status_code == 200
    assert response.json()["id"] == expected["id"]
    assert response.json()["customer_id"] == expected["customer_id"]


def test_get_unknown_order_returns_404(client):
    response = client.get("/orders/A-9999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"


@pytest.mark.parametrize(
    ("current_status", "next_status"),
    [(current, next(iter(allowed))) for current, allowed in ALLOWED_TRANSITIONS.items() if allowed],
)
def test_every_valid_forward_transition_is_persisted(client, seed, current_status, next_status):
    order_id = _order_id_with_status(seed, current_status)

    response = client.patch(f"/orders/{order_id}/status", json={"status": next_status})

    assert response.status_code == 200
    assert response.json()["status"] == next_status
    persisted = client.get(f"/orders/{order_id}")
    assert persisted.status_code == 200
    assert persisted.json()["status"] == next_status


def test_skipping_order_status_step_returns_exact_conflict(client, seed):
    order_id = _order_id_with_status(seed, "placed")

    response = client.patch(f"/orders/{order_id}/status", json={"status": "delivered"})

    assert response.status_code == 409
    assert response.json()["detail"] == "Cannot change status from 'placed' to 'delivered'"


def test_moving_order_backwards_returns_conflict(client, seed):
    order_id = _order_id_with_status(seed, "shipped")

    response = client.patch(f"/orders/{order_id}/status", json={"status": "placed"})

    assert response.status_code == 409
    assert response.json()["detail"] == "Cannot change status from 'shipped' to 'placed'"


def test_same_order_status_returns_conflict(client, seed):
    order_id = _order_id_with_status(seed, "placed")

    response = client.patch(f"/orders/{order_id}/status", json={"status": "placed"})

    assert response.status_code == 409
    assert response.json()["detail"] == "Cannot change status from 'placed' to 'placed'"


def test_refunded_order_cannot_change_status(client, seed):
    order_id = _order_id_with_status(seed, "refunded")

    response = client.patch(f"/orders/{order_id}/status", json={"status": "placed"})

    assert response.status_code == 409
    assert response.json()["detail"] == "Cannot change status from 'refunded' to 'placed'"


def test_unknown_order_status_returns_422(client, seed):
    order_id = _order_id_with_status(seed, "placed")

    response = client.patch(f"/orders/{order_id}/status", json={"status": "cancelled"})

    assert response.status_code == 422


def test_update_unknown_order_returns_404(client):
    response = client.patch("/orders/A-9999/status", json={"status": "shipped"})

    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"
