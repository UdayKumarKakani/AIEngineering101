def test_list_customers_is_paginated(client, seed):
    body = client.get("/customers", params={"page_size": 5}).json()
    assert body["total"] == len(seed["customers"])
    assert len(body["items"]) == 5
    assert body["items"][0]["id"] == 1


def test_filter_customers_by_city(client, seed):
    expected = sum(1 for c in seed["customers"] if c["city"] == "Pune")
    body = client.get("/customers", params={"city": "Pune", "page_size": 100}).json()
    assert body["total"] == expected
    assert all(c["city"] == "Pune" for c in body["items"])


def test_get_customer(client, seed):
    first = seed["customers"][0]
    response = client.get("/customers/1")
    assert response.status_code == 200
    assert response.json()["name"] == first["name"]


def test_get_missing_customer_returns_404(client):
    assert client.get("/customers/99999").status_code == 404


def test_customer_orders(client, seed):
    expected = {o["id"] for o in seed["orders"] if o["customer_id"] == 7}
    response = client.get("/customers/7/orders")
    assert response.status_code == 200
    assert {o["id"] for o in response.json()} == expected


def test_customer_orders_for_missing_customer(client):
    assert client.get("/customers/99999/orders").status_code == 404
