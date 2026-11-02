"""Create tables and load data/seed.json into an empty database."""

import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Base
from app.models import Customer, Order, Ticket

SEED_FILE = Path(__file__).resolve().parent.parent / "data" / "seed.json"


def _parse_dates(row: dict) -> dict:
    return {**row, "created_at": datetime.fromisoformat(row["created_at"])}


def load_seed(db: Session, seed_file: Path = SEED_FILE) -> bool:
    """Insert seed rows if the customers table is empty. Returns True if it loaded data."""
    Base.metadata.create_all(db.get_bind())
    if db.scalar(select(Customer.id).limit(1)) is not None:
        return False

    data = json.loads(seed_file.read_text())
    db.add_all(Customer(**_parse_dates(c)) for c in data["customers"])
    db.flush()
    db.add_all(Order(**_parse_dates(o)) for o in data["orders"])
    db.flush()
    db.add_all(Ticket(**_parse_dates(t)) for t in data["tickets"])
    db.commit()
    return True
