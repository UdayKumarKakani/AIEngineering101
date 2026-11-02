def _order_with_status(seed, status):
    return next(o for o in seed["orders"] if o["status"] == status)


def test_list_orders(client, seed):
    body = client.get("/orders").json()
    assert body["total"] == len(seed["orders"])
    assert body["page_size"] == 20
    assert len(body["items"]) == 20


def test_get_order(client):
    response = client.get("/orders/A-1001")
    assert response.status_code == 200
    assert response.json()["id"] == "A-1001"


def test_get_missing_order_returns_404(client):
    assert client.get("/orders/A-0000").status_code == 404


def test_valid_status_change(client, seed):
    order = _order_with_status(seed, "placed")
    response = client.patch(f"/orders/{order['id']}/status", json={"status": "shipped"})
    assert response.status_code == 200
    assert response.json()["status"] == "shipped"
    assert client.get(f"/orders/{order['id']}").json()["status"] == "shipped"


def test_cannot_skip_a_status(client, seed):
    order = _order_with_status(seed, "placed")
    response = client.patch(f"/orders/{order['id']}/status", json={"status": "delivered"})
    assert response.status_code == 409


def test_cannot_go_backwards(client, seed):
    order = _order_with_status(seed, "delivered")
    response = client.patch(f"/orders/{order['id']}/status", json={"status": "placed"})
    assert response.status_code == 409


def test_unknown_status_is_rejected(client):
    response = client.patch("/orders/A-1001/status", json={"status": "lost"})
    assert response.status_code == 422
