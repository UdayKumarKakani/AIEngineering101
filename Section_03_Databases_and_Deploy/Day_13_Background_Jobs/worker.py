"""
Day 13 - The Celery worker
--------------------------
Tasks run here, in a separate process, not in the web server.

Start Redis, then the worker (from this folder):
    docker run -d --name redis -p 6379:6379 redis:7
    celery -A worker worker --loglevel=info          # Windows: add --pool=solo

Set CELERY_EAGER=1 to run tasks immediately in-process (no Redis, no worker); the tests do this.
"""

import logging
import os
import time
from email.message import EmailMessage

from celery import Celery

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
EAGER = os.getenv("CELERY_EAGER") == "1"

if EAGER:
    celery_app = Celery("day13", broker="memory://", backend="cache+memory://")
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_store_eager_result = True
else:
    celery_app = Celery("day13", broker=f"{REDIS_URL}/0", backend=f"{REDIS_URL}/1")

log = logging.getLogger("worker")
logging.basicConfig(level=logging.INFO)


def build_email(to: str, subject: str, body: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = "no-reply@acme.example"
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    return msg


def deliver(msg: EmailMessage) -> None:
    """Development mode: log the email instead of sending it.

    In production, send it with smtplib (credentials from env vars) or a provider's API.
    """
    log.info("EMAIL to=%s subject=%r", msg["To"], msg["Subject"])


@celery_app.task(autoretry_for=(ConnectionError,), retry_backoff=True, max_retries=5)
def send_order_confirmation(email: str, order_id: int) -> str:
    deliver(build_email(email, f"Order #{order_id} confirmed", "Thanks for shopping with Acme!"))
    return f"confirmation sent to {email}"


@celery_app.task
def generate_report(user_id: int) -> dict:
    time.sleep(0 if EAGER else 3)  # pretend this builds a big PDF
    return {"user_id": user_id, "url": f"/files/report-{user_id}.pdf"}
