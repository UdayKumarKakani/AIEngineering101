"""
Day 13 - Background Jobs & Real-Time
------------------------------------
  - POST /signup            welcome email with FastAPI BackgroundTasks (runs after the response)
  - POST /orders            order confirmation email queued to Celery (worker.py)
  - POST /reports           long job queued to Celery; returns 202 + a status URL
  - GET  /reports/{task_id} poll the job's status
  - WS   /ws/notifications  live notifications over a WebSocket
  - POST /notify            broadcast a message to every connected WebSocket

Run (three terminals, from this folder):
    docker run -d --name redis -p 6379:6379 redis:7
    celery -A worker worker --loglevel=info
    uvicorn main:app --reload                 # http://127.0.0.1:8000/docs

Test (no Redis needed):
    pytest -v
"""

import logging

import uvicorn
from celery.result import AsyncResult
from fastapi import BackgroundTasks, FastAPI, WebSocket, WebSocketDisconnect

from worker import celery_app, generate_report, send_order_confirmation

log = logging.getLogger("api")
OUTBOX: list[str] = []  # dev-mode "sent" emails, so you can see them at GET /outbox

app = FastAPI(title="Day 13 - Background jobs & real-time")


def send_welcome_email(email: str) -> None:
    OUTBOX.append(f"Welcome to Acme, {email}!")
    log.info("welcome email sent to %s", email)


@app.post("/signup", status_code=201)
def signup(email: str, background_tasks: BackgroundTasks):
    background_tasks.add_task(send_welcome_email, email)
    return {"message": "Account created", "email": email}


@app.get("/outbox")
def outbox():
    return OUTBOX


@app.post("/orders", status_code=201)
def place_order(email: str, order_id: int):
    send_order_confirmation.delay(email, order_id)
    return {"order_id": order_id, "status": "placed"}


@app.post("/reports", status_code=202)
def request_report(user_id: int):
    task = generate_report.delay(user_id)
    return {"task_id": task.id, "status_url": f"/reports/{task.id}"}


@app.get("/reports/{task_id}")
def report_status(task_id: str):
    result = AsyncResult(task_id, app=celery_app)
    body = {"task_id": task_id, "status": result.status}
    if result.successful():
        body["result"] = result.result
    elif result.failed():
        body["error"] = str(result.result)
    return body


class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active.remove(websocket)

    async def broadcast(self, message: str):
        for ws in self.active:
            await ws.send_text(message)


manager = ConnectionManager()


@app.websocket("/ws/notifications")
async def notifications(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)


@app.post("/notify")
async def notify(message: str):
    await manager.broadcast(message)
    return {"sent_to": len(manager.active)}


if __name__ == "__main__":
    uvicorn.run(app)
