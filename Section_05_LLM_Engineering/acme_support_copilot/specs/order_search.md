# Spec: order search

## Goal
Add GET /orders/search with filters (status, customer_id, date range) and pagination,
so a support agent can answer "show me all refunded orders of customer 12 from March".

## Context
Orders live in the orders table (app/models.py). Existing list endpoint: GET /orders.
Pagination helper: app/api/pagination.py. Database dependency: `db: DbSession`.

## Acceptance criteria
- Returns 200 with {items, total, page, page_size}
- page_size defaults to 20, max 100; page starts at 1; invalid values return 422
- status must be one of placed, shipped, delivered, returned, refunded; otherwise 422
- date_from and date_to are YYYY-MM-DD and inclusive; date_from after date_to returns 422
- Filters can be combined; no filters returns everything
- Newest orders first
- Tests cover each filter, pagination edges and invalid input

## Constraints
- No new dependencies; follow existing router and schema patterns
- Must not break GET /orders/{order_id}

## Out of scope
- Full-text search, sorting options
