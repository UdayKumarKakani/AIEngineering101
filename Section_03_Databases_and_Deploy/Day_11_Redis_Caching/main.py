"""
Day 11 - Introduction to Redis: Caching
---------------------------------------
A products API on SQLite with a Redis cache in front of it:
  - GET    /products/{id}   cache-aside: Redis first, SQLite on a miss (TTL 60 s)
  - PATCH  /products/{id}   updates SQLite, then deletes the cache key (invalidation)
  - GET    /stats           cache hits / misses, kept in Redis counters

Start Redis first (Day 14 explains Docker):
    docker run -d --name redis -p 6379:6379 redis:7

Run:
    uvicorn main:app --reload        # http://127.0.0.1:8000/docs
Test:
    pytest -v                        # uses fakeredis, no server needed

Without a Redis server the app falls back to fakeredis, so it still runs (the cache then lives in the app's memory).
"""

import json
import os
import time
from contextlib import asynccontextmanager

import redis
import uvicorn
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CACHE_TTL = 60  # seconds

engine = create_engine("sqlite:///./day11_shop.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    price: Mapped[float]


class ProductOut(BaseModel):
    id: int
    name: str
    price: float
    source: str  # "cache" or "database"


class PriceUpdate(BaseModel):
    price: float = Field(gt=0)


def connect_redis() -> redis.Redis:
    client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    try:
        client.ping()
        return client
    except redis.exceptions.ConnectionError:
        import fakeredis

        print(f"Redis not reachable at {REDIS_URL}; using fakeredis")
        return fakeredis.FakeRedis(decode_responses=True)


_redis: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _redis
    if _redis is None:
        _redis = connect_redis()
    return _redis


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def cache_key(product_id: int) -> str:
    return f"product:{product_id}"


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(Product).limit(1)) is None:
            db.add_all([Product(name="Kurta", price=899), Product(name="Saree", price=2499)])
            db.commit()
    yield


app = FastAPI(title="Day 11 - Redis cache", lifespan=lifespan)


@app.get("/products/{product_id}", response_model=ProductOut)
def read_product(product_id: int, db: Session = Depends(get_db), cache=Depends(get_redis)):
    if (cached := cache.get(cache_key(product_id))) is not None:
        cache.incr("stats:hits")
        return {**json.loads(cached), "source": "cache"}

    cache.incr("stats:misses")
    time.sleep(0.2)  # pretend the query is slow
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    data = {"id": product.id, "name": product.name, "price": product.price}
    cache.set(cache_key(product_id), json.dumps(data), ex=CACHE_TTL)
    return {**data, "source": "database"}


@app.patch("/products/{product_id}", response_model=ProductOut)
def update_price(
    product_id: int,
    payload: PriceUpdate,
    db: Session = Depends(get_db),
    cache=Depends(get_redis),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    product.price = payload.price
    db.commit()
    cache.delete(cache_key(product_id))  # invalidate: the next read refills the cache
    return {"id": product.id, "name": product.name, "price": product.price, "source": "database"}


@app.get("/stats")
def stats(cache=Depends(get_redis)):
    return {"hits": int(cache.get("stats:hits") or 0), "misses": int(cache.get("stats:misses") or 0)}


if __name__ == "__main__":
    uvicorn.run(app)
