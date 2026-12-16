import os

# Celery runs tasks in-process during tests (no Redis, no worker). Set before worker.py is imported.
os.environ["CELERY_EAGER"] = "1"
