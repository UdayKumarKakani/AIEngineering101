"""Shared pagination: page/page_size query params and a paginate() helper."""

from typing import Annotated

from fastapi import Query
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

PageParam = Annotated[int, Query(ge=1, description="Page number, starting at 1")]
PageSizeParam = Annotated[int, Query(ge=1, le=100, description="Items per page (max 100)")]


def paginate(db: Session, stmt: Select, page: int, page_size: int) -> dict:
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": items, "total": total, "page": page, "page_size": page_size}
