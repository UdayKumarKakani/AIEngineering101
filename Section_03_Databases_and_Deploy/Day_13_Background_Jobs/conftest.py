import os

# Run Celery tasks in-process during tests: no Redis, no worker. Must be set before worker.py is imported.
os.environ["CELERY_EAGER"] = "1"
