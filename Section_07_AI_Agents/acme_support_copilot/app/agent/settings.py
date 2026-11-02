"""Agent settings — every knob in one place. LLM model IDs stay in app/llm.py (MODELS)."""

import os
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]

# Models: the first available one answers; the others are fallbacks when a provider fails
AGENT_MODELS = ("strong", "fast", "local")  # aliases from app/llm.py MODELS — all must support tool calling
MEMORY_MODEL = "fast"  # extracts facts and summarises sessions

# Budgets: a confused agent must not loop forever or burn money
MAX_STEPS = 8  # LLM calls per user turn
MAX_TOKENS_PER_TURN = 30_000  # input + output tokens per user turn
HISTORY_TOKEN_LIMIT = 6_000  # older messages are trimmed from the prompt (they stay in the checkpoint)

# Who must approve a refund (from the internal refund SOP)
TEAM_LEAD_ABOVE_INR = 5_000
FINANCE_ABOVE_INR = 25_000

# Storage
CHECKPOINT_DB = PROJECT_DIR / "agent_threads.sqlite"  # conversation state per thread (not in Git)
MEMORY_DIR = PROJECT_DIR / "chroma_data" / "memory"  # long-term memories (not in Git)
MEMORY_COLLECTION = "memories"

# Background jobs (Celery + Redis): docker run -p 6379:6379 redis
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
