"""Tests for main.py: fakeredis + in-memory SQLite. Run with: pytest -v"""

import fakeredis
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from main import Base, Product, app, get_db, get_redis


@pytest.fixture
def cache():
    return fakeredis.FakeRedis(decode_responses=True)


@pytest.fixture
def client(cache):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine)
    with TestingSession() as db:
        db.add(Product(name="Kurta", price=899))
        db.commit()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis] = lambda: cache
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_first_read_is_a_miss_second_is_a_hit(client):
    assert client.get("/products/1").json()["source"] == "database"
    assert client.get("/products/1").json()["source"] == "cache"
    assert client.get("/stats").json() == {"hits": 1, "misses": 1}


def test_cached_value_has_a_ttl(client, cache):
    client.get("/products/1")
    assert 0 < cache.ttl("product:1") <= 60


def test_update_invalidates_the_cache(client, cache):
    client.get("/products/1")
    client.patch("/products/1", json={"price": 749})
    assert cache.get("product:1") is None
    body = client.get("/products/1").json()
    assert body["price"] == 749
    assert body["source"] == "database"


def test_missing_product_is_not_cached(client, cache):
    assert client.get("/products/99").status_code == 404
    assert cache.get("product:99") is None
