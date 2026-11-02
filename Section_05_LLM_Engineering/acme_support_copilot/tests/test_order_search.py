"""Tests written from specs/order_search.md — before the endpoint existed."""

from datetime import date


def _count(seed, **filters):
    def keep(o):
        day = date.fromisoformat(o["created_at"][:10])
        return (
            ("status" not in filters or o["status"] == filters["status"])
            and ("customer_id" not in filters or o["customer_id"] == filters["customer_id"])
            and ("date_from" not in filters or day >= filters["date_from"])
            and ("date_to" not in filters or day <= filters["date_to"])
        )

    return sum(1 for o in seed["orders"] if keep(o))


def test_no_filters_returns_everything(client, seed):
    body = client.get("/orders/search").json()
    assert set(body) == {"items", "total", "page", "page_size"}
    assert body["total"] == len(seed["orders"])
    assert body["page"] == 1 and body["page_size"] == 20


def test_filter_by_status(client, seed):
    body = client.get("/orders/search", params={"status": "refunded", "page_size": 100}).json()
    assert body["total"] == _count(seed, status="refunded")
    assert all(o["status"] == "refunded" for o in body["items"])


def test_filter_by_customer(client, seed):
    body = client.get("/orders/search", params={"customer_id": 12}).json()
    assert body["total"] == _count(seed, customer_id=12)
    assert all(o["customer_id"] == 12 for o in body["items"])


def test_filter_by_date_range_is_inclusive(client, seed):
    params = {"date_from": "2026-03-01", "date_to": "2026-03-31"}
    body = client.get("/orders/search", params=params).json()
    assert body["total"] == _count(seed, date_from=date(2026, 3, 1), date_to=date(2026, 3, 31))


def test_filters_combine(client, seed):
    params = {"status": "delivered", "date_from": "2026-02-01", "date_to": "2026-04-30"}
    body = client.get("/orders/search", params=params).json()
    expected = _count(seed, status="delivered", date_from=date(2026, 2, 1), date_to=date(2026, 4, 30))
    assert body["total"] == expected


def test_pagination_pages_do_not_overlap(client):
    page1 = client.get("/orders/search", params={"page": 1, "page_size": 10}).json()["items"]
    page2 = client.get("/orders/search", params={"page": 2, "page_size": 10}).json()["items"]
    assert len(page1) == len(page2) == 10
    assert not {o["id"] for o in page1} & {o["id"] for o in page2}


def test_page_past_the_end_is_empty(client, seed):
    body = client.get("/orders/search", params={"page": 999, "page_size": 100}).json()
    assert body["items"] == []
    assert body["total"] == len(seed["orders"])


def test_page_size_max_is_100(client):
    assert client.get("/orders/search", params={"page_size": 100}).status_code == 200
    assert client.get("/orders/search", params={"page_size": 101}).status_code == 422


def test_invalid_inputs_return_422(client):
    for params in ({"page": 0}, {"page_size": 0}, {"status": "lost"}, {"date_from": "15-10-2026"}):
        assert client.get("/orders/search", params=params).status_code == 422, params


def test_date_from_after_date_to_returns_422(client):
    params = {"date_from": "2026-05-01", "date_to": "2026-04-01"}
    assert client.get("/orders/search", params=params).status_code == 422
