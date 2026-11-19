# Spec: Acme Support Desk (Streamlit UI)

## Goal
Give support agents a browser screen for the work they now do in /docs: see the ticket queue,
look up customers and orders, move an order to its next status, change a ticket's status and raise
a new ticket.

## Context
The API already exists (app/, see README endpoints table). The UI lives in ui/ and is started with
`streamlit run ui/streamlit_app.py` while `uvicorn app.main:app --reload` runs. The API address comes
from the `ACME_API_URL` environment variable, default http://127.0.0.1:8000.

## Acceptance criteria
- Sidebar navigation with four pages: Dashboard, Customers, Orders, Tickets
- Dashboard: ticket count per status (open, in_progress, resolved, closed) and the 10 newest open
  high-priority tickets
- Customers: filter by city, paginated table; customer details by id with their orders, newest first
- Orders: filters for status, customer id and date range, paginated table; order details by id with
  one button that moves it to the next allowed status (none for refunded)
- Tickets: queue with status / priority / customer filters, paginated; ticket details with a status
  change (hidden for closed tickets); a form to raise a ticket
- API errors (404, 409, 422) show the API's message in the page, never a stack trace
- If the API is not running, the page says how to start it
- Tests in tests/test_ui.py: the client against the app via TestClient, and an AppTest run of the
  page with the API down

## Constraints
- All HTTP calls go through ui/api_client.py (one `AcmeClient` class using httpx)
- The UI never imports from app/ and never opens acme.db — the API owns the business rules
- No new dependencies (streamlit and httpx are already in requirements.txt)

## Out of scope
- Login, user roles, styling beyond Streamlit defaults, charts, editing customers or orders
