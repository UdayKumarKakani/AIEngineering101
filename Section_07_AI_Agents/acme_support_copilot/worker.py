"""Background agent runs with Celery and Redis.

Long agent runs should not block a web request. The API puts a job on a Redis queue and returns a run id
at once; this worker picks the job up, runs the agent and stores the result back in Redis.

    docker run -d -p 6379:6379 redis                    # Redis: the queue and the result store
    celery -A worker worker --loglevel=info              # Windows: add --pool=solo
"""

import openai
from celery import Celery

from app.agent import service, settings
from app.llm import LLMError

celery_app = Celery("acme", broker=settings.REDIS_URL, backend=settings.REDIS_URL)
celery_app.conf.update(
    task_track_started=True,  # report STARTED, not just PENDING → SUCCESS
    result_expires=24 * 3600,
    task_acks_late=True,  # a job is removed from the queue only after it finished (survives worker crashes)
    task_publish_retry_policy={"max_retries": 1},  # fail fast if Redis is down instead of hanging the API
    result_backend_transport_options={"retry_policy": {"max_retries": 1}},  # same for the result store (else ~20 s)
)


@celery_app.task(bind=True, max_retries=2, soft_time_limit=300,
                 autoretry_for=(openai.APIConnectionError, openai.RateLimitError), retry_backoff=True)  # fmt: skip
def run_agent_task(self, customer_id: int, message: str, thread_id: str | None = None) -> dict:
    try:
        return service.run_turn(customer_id, message, thread_id)
    except LLMError as e:  # no model available: retrying will not help
        raise RuntimeError(str(e)) from e


@celery_app.task
def end_session_task(thread_id: str) -> dict:
    return service.end_session(thread_id)
