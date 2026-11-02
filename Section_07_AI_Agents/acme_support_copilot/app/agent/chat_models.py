"""LangChain chat models built from the MODELS dict in app/llm.py — one source of truth for model IDs.

Every provider we use speaks the OpenAI-compatible API, so ChatOpenAI covers Together AI, OpenAI, Groq
and Ollama; only the base URL and key change (the same idea as app/llm.py in Section 5).
"""

import os

import openai
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI

from app import llm
from app.agent import settings

# Errors that make us switch to the fallback model
FALLBACK_ERRORS = (openai.APIConnectionError, openai.APITimeoutError, openai.RateLimitError, openai.InternalServerError)


def chat_model(alias: str) -> BaseChatModel:
    cfg = llm.resolve(alias)
    if cfg["provider"] == "anthropic":
        raise ValueError("Use an OpenAI-compatible provider for the agent (or install langchain-anthropic).")
    base_url, key_env = llm.PROVIDERS[cfg["provider"]]
    kwargs = {}
    if "reasoning_effort" in cfg:
        kwargs["reasoning_effort"] = cfg["reasoning_effort"]
    if "reasoning" in cfg and cfg["provider"] == "together":
        kwargs["extra_body"] = {"reasoning": {"enabled": cfg["reasoning"]}}
    return ChatOpenAI(
        model=cfg["model"],
        base_url=base_url,
        api_key=os.getenv(key_env) if key_env else "ollama",
        temperature=0,
        timeout=llm.TIMEOUT_SECONDS,
        max_retries=llm.MAX_RETRIES,
        **kwargs,
    )


def agent_model(tools: list, aliases: tuple[str, ...] | None = None):
    """The first available model with tools bound, falling back to the next ones on provider errors."""
    available = [a for a in aliases or settings.AGENT_MODELS if llm.is_available(a)]
    if not available:
        raise llm.LLMError("No agent model available: set TOGETHER_API_KEY in .env or run Ollama")
    bound = [chat_model(a).bind_tools(tools) for a in available]
    return bound[0].with_fallbacks(bound[1:], exceptions_to_handle=FALLBACK_ERRORS) if len(bound) > 1 else bound[0]
