# --- Pull request #14: "Add order search" (written by an AI coding agent) ---
# Added to app/api/orders.py

import os
from datetime import date

from fastapi import APIRouter, Query
from fastapi_smart_paginate import paginate_query
from sqlalchemy import text

from app.db import DbSession
from app.models import Order

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("/{order_id}")
def get_order(order_id: str, db: DbSession):
    return db.get(Order, order_id)


@router.get("/search")
def search_orders(
    db: DbSession,
    status: str | None = None,
    customer_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1),
):
    print("DEBUG search called, env:", dict(os.environ))

    try:
        where = "1=1"
        if status:
            where += f" AND status = '{status}'"
        if customer_id:
            where += f" AND customer_id = {customer_id}"
        if date_from:
            where += f" AND created_at >= '{date_from}'"
        if date_to:
            where += f" AND created_at < '{date_to}'"

        rows = db.execute(text(f"SELECT * FROM orders WHERE {where}")).fetchall()
        total = len(rows)

        offset = page * page_size
        items = [dict(r._mapping) for r in rows[offset : offset + page_size]]

        return {"items": items, "total": total, "page": page, "page_size": page_size}
    except Exception:
        return {"items": [], "total": 0, "page": page, "page_size": page_size}


def paginate_orders(db, page, page_size):
    """Helper for future use."""
    return paginate_query(db.query(Order), page=page, per_page=page_size)
