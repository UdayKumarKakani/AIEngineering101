"""Order listing, lookup, and status transition endpoints."""

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.pagination import PageParam, PageSizeParam, paginate
from app.db import DbSession
from app.models import ORDER_STATUSES, Order
from app.schemas import OrderOut, OrderStatusUpdate, Page

router = APIRouter(prefix="/orders", tags=["orders"])

ALLOWED_TRANSITIONS = {
    "placed": {"shipped"},
    "shipped": {"delivered"},
    "delivered": {"returned"},
    "returned": {"refunded"},
    "refunded": set(),
}


@router.get("", response_model=Page[OrderOut])
def list_orders(
    db: DbSession,
    page: PageParam = 1,
    page_size: PageSizeParam = 20,
) -> dict:
    stmt = select(Order).order_by(Order.created_at.desc(), Order.id)
    return paginate(db, stmt, page, page_size)


@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: str, db: DbSession) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.patch("/{order_id}/status", response_model=OrderOut)
def update_order_status(order_id: str, update: OrderStatusUpdate, db: DbSession) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    if update.status not in ORDER_STATUSES:
        raise HTTPException(status_code=422, detail="Invalid order status")
    if update.status not in ALLOWED_TRANSITIONS[order.status]:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot change status from '{order.status}' to '{update.status}'",
        )

    order.status = update.status
    db.commit()
    db.refresh(order)
    return order
