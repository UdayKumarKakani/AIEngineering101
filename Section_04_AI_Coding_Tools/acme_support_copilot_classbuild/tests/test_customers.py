"""Customer endpoint tests."""

from datetime import datetime


def test_list_customers_has_default_page_shape_and_total(client):
    response = client.get("/customers")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"items", "total", "page", "page_size"}
    assert body["total"] == 200
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert len(body["items"]) == 20


def test_list_customers_rejects_invalid_paging(client):
    for params in ({"page_size": 101}, {"page_size": 0}, {"page": 0}):
        response = client.get("/customers", params=params)
        assert response.status_code == 422


def test_list_customers_filters_by_city_from_seed(client, seed):
    city = seed["customers"][0]["city"]
    expected_count = sum(customer["city"] == city for customer in seed["customers"])

    response = client.get("/customers", params={"city": city, "page_size": 100})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == expected_count
    assert all(customer["city"] == city for customer in body["items"])


def test_get_customer(client, seed):
    expected = seed["customers"][0]

    response = client.get(f"/customers/{expected['id']}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == expected["id"]
    assert body["name"] == expected["name"]
    assert body["email"] == expected["email"]


def test_get_unknown_customer_returns_404(client):
    response = client.get("/customers/9999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Customer not found"


def test_customer_orders_are_newest_first_and_belong_to_customer(client, seed):
    customer_id = seed["orders"][0]["customer_id"]

    response = client.get(f"/customers/{customer_id}/orders")

    assert response.status_code == 200
    orders = response.json()
    created_at = [datetime.fromisoformat(order["created_at"]) for order in orders]
    assert created_at == sorted(created_at, reverse=True)
    assert all(order["customer_id"] == customer_id for order in orders)


def test_orders_of_unknown_customer_returns_404(client):
    response = client.get("/customers/9999/orders")

    assert response.status_code == 404
    assert response.json()["detail"] == "Customer not found"
