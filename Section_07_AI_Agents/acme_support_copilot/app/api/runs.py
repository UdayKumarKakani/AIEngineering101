"""Background agent runs: queue a job, then poll for its result."""

from celery.result import AsyncResult
from fastapi import APIRouter, HTTPException
from kombu.exceptions import OperationalError

import worker
from app.schemas import RunOut, RunRequest

router = APIRouter(prefix="/runs", tags=["background runs"])


@router.post("", response_model=RunOut, status_code=202)
def start_run(body: RunRequest):
    try:
        job = worker.run_agent_task.delay(body.customer_id, body.message)
    except (OperationalError, RuntimeError) as e:  # RuntimeError: Celery could not reach the Redis result store
        raise HTTPException(status_code=503, detail="Job queue unavailable: is Redis running?") from e
    return {"run_id": job.id, "status": "PENDING"}


@router.get("/{run_id}", response_model=RunOut)
def get_run(run_id: str):
    r = AsyncResult(run_id, app=worker.celery_app)
    if r.failed():
        return {"run_id": run_id, "status": r.status, "error": str(r.result)}
    return {"run_id": run_id, "status": r.status, "result": r.result if r.successful() else None}
