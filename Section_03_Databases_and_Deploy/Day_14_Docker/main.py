"""
Day 14 - Docker for Backend
---------------------------
A small quotes API on SQLite, ready to run in a container:
  - the database path comes from the DATABASE_URL environment variable
  - in the container it points at /data, a volume, so quotes survive restarts
  - GET /health for Docker's HEALTHCHECK

Run without Docker:
    uvicorn main:app --reload

Run with Docker (from this folder):
    docker build -t quotes-api .
    docker run -d --name quotes -p 8000:8000 -v quotes-data:/data quotes-api
    open http://localhost:8000/docs
"""

import os
import socket
from contextlib import asynccontextmanager

import uvicorn
from fastapi import Depends, FastAPI
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./day14_quotes.db")
APP_ENV = os.getenv("APP_ENV", "development")

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


class Quote(Base):
    __tablename__ = "quotes"
    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str]
    author: Mapped[str]


class QuoteIn(BaseModel):
    text: str = Field(min_length=1)
    author: str = "Unknown"


class QuoteOut(QuoteIn):
    id: int


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Day 14 - Quotes API in Docker", lifespan=lifespan)


@app.get("/health")
def health():
    # hostname = the container id when running in Docker: handy to see *which* container answered
    return {"status": "ok", "env": APP_ENV, "host": socket.gethostname()}


@app.post("/quotes", response_model=QuoteOut, status_code=201)
def add_quote(payload: QuoteIn, db: Session = Depends(get_db)):
    quote = Quote(**payload.model_dump())
    db.add(quote)
    db.commit()
    db.refresh(quote)
    return quote


@app.get("/quotes", response_model=list[QuoteOut])
def list_quotes(db: Session = Depends(get_db)):
    return db.scalars(select(Quote).order_by(Quote.id)).all()


@app.get("/quotes/random", response_model=QuoteOut | None)
def random_quote(db: Session = Depends(get_db)):
    return db.scalar(select(Quote).order_by(func.random()).limit(1))


if __name__ == "__main__":
    uvicorn.run(app)
