def _new_ticket(**overrides):
    ticket = {
        "customer_id": 1,
        "subject": "Order not delivered",
        "message": "My parcel shows delivered but I have not received it in Jaipur.",
        "channel": "whatsapp",
        "priority": "high",
    }
    return {**ticket, **overrides}


def test_create_ticket(client):
    response = client.post("/tickets", json=_new_ticket())
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "open"
    assert body["channel"] == "whatsapp"
    assert client.get(f"/tickets/{body['id']}").status_code == 200


def test_create_ticket_with_order_of_that_customer(client, seed):
    order = next(o for o in seed["orders"] if o["customer_id"] == 1)
    response = client.post("/tickets", json=_new_ticket(order_id=order["id"]))
    assert response.status_code == 201
    assert response.json()["order_id"] == order["id"]


def test_cannot_attach_someone_elses_order(client, seed):
    order = next(o for o in seed["orders"] if o["customer_id"] != 1)
    response = client.post("/tickets", json=_new_ticket(order_id=order["id"]))
    assert response.status_code == 404


def test_create_ticket_for_unknown_customer(client):
    assert client.post("/tickets", json=_new_ticket(customer_id=99999)).status_code == 404


def test_create_ticket_validates_input(client):
    assert client.post("/tickets", json=_new_ticket(subject="")).status_code == 422
    assert client.post("/tickets", json=_new_ticket(priority="urgent")).status_code == 422


def test_list_tickets_with_filters(client, seed):
    expected = sum(1 for t in seed["tickets"] if t["status"] == "open" and t["priority"] == "high")
    body = client.get("/tickets", params={"status": "open", "priority": "high"}).json()
    assert body["total"] == expected
    assert all(t["status"] == "open" and t["priority"] == "high" for t in body["items"])


def test_update_ticket_status(client):
    ticket_id = client.post("/tickets", json=_new_ticket()).json()["id"]
    response = client.patch(f"/tickets/{ticket_id}/status", json={"status": "resolved"})
    assert response.status_code == 200
    assert response.json()["status"] == "resolved"


def test_closed_ticket_cannot_be_reopened(client):
    ticket_id = client.post("/tickets", json=_new_ticket()).json()["id"]
    client.patch(f"/tickets/{ticket_id}/status", json={"status": "closed"})
    response = client.patch(f"/tickets/{ticket_id}/status", json={"status": "open"})
    assert response.status_code == 409


def test_missing_ticket_returns_404(client):
    assert client.get("/tickets/99999").status_code == 404
