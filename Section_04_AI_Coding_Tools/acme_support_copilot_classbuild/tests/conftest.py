"""Shared test fixtures."""

import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.seed import SEED_FILE, load_seed


@pytest.fixture(scope="session")
def seed() -> dict:
    with SEED_FILE.open(encoding="utf-8") as file:
        return json.load(file)


@pytest.fixture
def client() -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    testing_session_local = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db() -> Iterator[Session]:
        with testing_session_local() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    with testing_session_local() as db:
        load_seed(db, seed_file=SEED_FILE)

    test_client = TestClient(app)
    yield test_client
    app.dependency_overrides.clear()
    engine.dispose()
