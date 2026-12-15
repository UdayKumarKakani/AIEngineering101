"""Load the provided customer, order, and ticket seed data."""

import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import PROJECT_ROOT
from app.models import Customer, Order, Ticket

SEED_FILE = PROJECT_ROOT / "data" / "seed.json"


def load_seed(db: Session, seed_file: str | Path = SEED_FILE) -> bool:
    """Load seed rows once, returning whether any data was loaded."""
    if db.scalar(select(Customer.id).limit(1)) is not None:
        return False

    with Path(seed_file).open(encoding="utf-8") as file:
        seed_data = json.load(file)

    customers = [
        Customer(**{**row, "created_at": datetime.fromisoformat(row["created_at"])}) for row in seed_data["customers"]
    ]
    db.add_all(customers)
    db.flush()

    orders = [Order(**{**row, "created_at": datetime.fromisoformat(row["created_at"])}) for row in seed_data["orders"]]
    db.add_all(orders)
    db.flush()

    tickets = [
        Ticket(**{**row, "created_at": datetime.fromisoformat(row["created_at"])}) for row in seed_data["tickets"]
    ]
    db.add_all(tickets)
    db.commit()
    return True
