"""Tests for loading the provided seed data."""

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.db import Base
from app.models import Customer, Order, Ticket
from app.seed import load_seed


def test_load_seed_counts_rows_and_only_loads_once():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(bind=engine)

    with Session(engine) as db:
        assert load_seed(db) is True
        assert db.scalar(select(func.count()).select_from(Customer)) == 200
        assert db.scalar(select(func.count()).select_from(Order)) == 1_000
        assert db.scalar(select(func.count()).select_from(Ticket)) == 300
        assert load_seed(db) is False

    engine.dispose()
