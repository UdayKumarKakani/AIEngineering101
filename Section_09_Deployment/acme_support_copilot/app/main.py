"""Acme Support Copilot — FastAPI entry point.

Run from the acme_support_copilot folder:
    uvicorn app.main:app --reload
Then open http://127.0.0.1:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import agent, chat, customers, orders, runs, smart_inbox, tickets
from app.config import settings
from app.db import SessionLocal
from app.seed import load_seed


@asynccontextmanager
async def lifespan(app: FastAPI):
    with SessionLocal() as db:
        load_seed(db)
    yield


app = FastAPI(
    title="Acme Support Copilot",
    description="Customer-support backend for Acme, a fictional Indian online store.",
    version=settings.version,
    lifespan=lifespan,
)

app.include_router(agent.router)
app.include_router(chat.router)
app.include_router(customers.router)
app.include_router(orders.router)
app.include_router(runs.router)
app.include_router(smart_inbox.router)
app.include_router(tickets.router)


@app.get("/health", tags=["health"])
def health() -> dict:
    """Liveness + what is running: the platform's health check and the deploy smoke test call this."""
    return {
        "status": "ok",
        "version": settings.version,
        "commit": settings.git_sha,
        "environment": settings.environment,
        "triage": settings.triage_backend,
        "embeddings": settings.embeddings_backend,
    }
