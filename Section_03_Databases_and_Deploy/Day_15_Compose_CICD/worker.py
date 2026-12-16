"""Celery worker. In Compose it runs as the `worker` service: celery -A worker worker --loglevel=info"""

import os
import time

from celery import Celery

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

if os.getenv("CELERY_EAGER") == "1":  # tests: run tasks in-process, no Redis
    celery_app = Celery("day15", broker="memory://", backend="cache+memory://")
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_store_eager_result = True
else:
    celery_app = Celery("day15", broker=f"{REDIS_URL}/0", backend=f"{REDIS_URL}/1")


@celery_app.task
def slow_sum(n: int) -> int:
    time.sleep(0 if celery_app.conf.task_always_eager else 2)
    return sum(range(n + 1))
