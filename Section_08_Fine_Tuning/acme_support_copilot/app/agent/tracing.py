"""Tracing with Langfuse: every LLM call and tool call of a run, in one timeline.

Set LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY and LANGFUSE_HOST in .env (cloud.langfuse.com, or your own
self-hosted Langfuse). Without the keys, tracing is simply off.
"""

import os


def enabled() -> bool:
    return bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))


def callbacks() -> list:
    """LangChain/LangGraph callbacks to pass in the run config: {"callbacks": callbacks()}."""
    if not enabled():
        return []
    from langfuse.langchain import CallbackHandler  # Langfuse v3+ import path

    return [CallbackHandler()]
