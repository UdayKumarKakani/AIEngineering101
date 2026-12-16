"""
Day 15 - Docker Compose & CI/CD
-------------------------------
Three services that Compose starts together (see docker-compose.yml):
  - api     this FastAPI app
  - worker  the Celery worker from worker.py (same image, different command)
  - redis   page-view counter + Celery's job queue

Endpoints:
  - GET  /health            is the API up, and can it reach Redis?
  - GET  /visits            a counter kept in Redis (shared by every API container)
  - POST /jobs?n=10         queue a slow sum on the worker; returns 202 + a status URL
  - GET  /jobs/{task_id}    the job's status and result

Run everything (from this folder):
    docker compose up --build
Test (no Docker, no Redis):
    pytest -v
"""

import os
import socket
from typing import Annotated

import redis
import uvicorn
from celery.result import AsyncResult
from fastapi import Depends, FastAPI

from worker import celery_app, slow_sum

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

app = FastAPI(title="Day 15 - Compose & CI/CD")
_redis = redis.Redis.from_url(f"{REDIS_URL}/2", decode_responses=True)


def get_redis() -> redis.Redis:
    return _redis


RedisDep = Annotated[redis.Redis, Depends(get_redis)]


@app.get("/health")
def health(cache: RedisDep):
    try:
        cache.ping()
        redis_ok = True
    except redis.exceptions.ConnectionError:
        redis_ok = False
    return {"status": "ok", "redis": redis_ok, "host": socket.gethostname()}


@app.get("/visits")
def visits(cache: RedisDep):
    return {"visits": cache.incr("visits")}


@app.post("/jobs", status_code=202)
def start_job(n: int):
    task = slow_sum.delay(n)
    return {"task_id": task.id, "status_url": f"/jobs/{task.id}"}


@app.get("/jobs/{task_id}")
def job_status(task_id: str):
    result = AsyncResult(task_id, app=celery_app)
    body = {"task_id": task_id, "status": result.status}
    if result.successful():
        body["result"] = result.result
    return body


if __name__ == "__main__":
    uvicorn.run(app)
