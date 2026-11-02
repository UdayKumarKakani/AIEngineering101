"""Order endpoints: list, search with filters, details, status changes."""

from datetime import date, datetime, time

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.pagination import PageParam, PageSizeParam, paginate
from app.db import DbSession
from app.models import Order
from app.schemas import OrderOut, OrderStatus, OrderStatusUpdate, Page

router = APIRouter(prefix="/orders", tags=["orders"])

# An order can only move forward along this path: placed -> shipped -> delivered -> returned -> refunded
ALLOWED_TRANSITIONS = {
    "placed": {"shipped"},
    "shipped": {"delivered"},
    "delivered": {"returned"},
    "returned": {"refunded"},
    "refunded": set(),
}


@router.get("", response_model=Page[OrderOut])
def list_orders(db: DbSession, page: PageParam = 1, page_size: PageSizeParam = 20):
    stmt = select(Order).order_by(Order.created_at.desc(), Order.id)
    return paginate(db, stmt, page, page_size)


# Declared before /{order_id} so "search" is not mistaken for an order id.
@router.get("/search", response_model=Page[OrderOut])
def search_orders(
    db: DbSession,
    status: OrderStatus | None = None,
    customer_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: PageParam = 1,
    page_size: PageSizeParam = 20,
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from must be on or before date_to")

    stmt = select(Order)
    if status:
        stmt = stmt.where(Order.status == status)
    if customer_id is not None:
        stmt = stmt.where(Order.customer_id == customer_id)
    if date_from:
        stmt = stmt.where(Order.created_at >= datetime.combine(date_from, time.min))
    if date_to:
        stmt = stmt.where(Order.created_at <= datetime.combine(date_to, time.max))
    stmt = stmt.order_by(Order.created_at.desc(), Order.id)
    return paginate(db, stmt, page, page_size)


@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: str, db: DbSession):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.patch("/{order_id}/status", response_model=OrderOut)
def update_order_status(order_id: str, body: OrderStatusUpdate, db: DbSession):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if body.status not in ALLOWED_TRANSITIONS[order.status]:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot change status from '{order.status}' to '{body.status}'",
        )
    order.status = body.status
    db.commit()
    return order
