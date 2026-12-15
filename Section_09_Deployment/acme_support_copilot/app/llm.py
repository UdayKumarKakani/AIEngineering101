"""
One helper to call any LLM — Together AI, OpenAI, Groq, local Ollama or Claude.

Every provider except Claude speaks the OpenAI-compatible API, so one SDK covers them all:
only the base URL and the key change. Claude uses its own SDK.

What this module gives you:
    chat()                 one call, returns text + tokens + latency + cost
    stream_chat()          yields the reply piece by piece
    chat_json()            reply validated against a Pydantic model, retried with the error if invalid
    chat_with_failover()   try the next model when a provider is down or rate-limited
    cascade_json()         cheap model first, escalate to a stronger one when validation fails
    image_message()        build a user message with an image (invoices, screenshots)

Model IDs live in ONE place — the MODELS dict right below. Change a model there and every
notebook, script and endpoint picks it up.
"""

# ---------------------------------------------------------------------------
# Models — change model IDs here
# ---------------------------------------------------------------------------
MODELS = {
    # Groq (main course provider)
    "fast": {"provider": "groq", "model": "openai/gpt-oss-20b", "reasoning_effort": "low"},
    "strong": {"provider": "groq", "model": "openai/gpt-oss-120b", "reasoning_effort": "low"},
    "reasoning": {"provider": "groq", "model": "openai/gpt-oss-120b", "reasoning_effort": "high"},
    "vision": {"provider": "groq", "model": "qwen/qwen3.8-27b", "reasoning_effort": "none"},
    # Local, free, private (needs Ollama running: `ollama pull qwen3:4b-instruct` and `ollama pull qwen3:4b`)
    "local": {"provider": "ollama", "model": "qwen3:4b-instruct"},
    "local_reasoning": {"provider": "ollama", "model": "qwen3:4b"},  # always thinks before answering
    # Your fine-tuned intent classifier (Section 8): `ollama create acme-intent -f finetune/Modelfile`
    "finetuned": {"provider": "ollama", "model": "acme-intent"},
    # ...or the LoRA adapter served by vLLM on a GPU machine: `vllm serve Qwen/Qwen3-0.6B --enable-lora ...`
    "finetuned_vllm": {"provider": "vllm", "model": "acme-intent"},
    # Optional providers — used only if their key is in .env
    "groq": {"provider": "groq", "model": "openai/gpt-oss-20b"},
    "openai": {"provider": "openai", "model": "gpt-5-mini"},
    "claude": {"provider": "anthropic", "model": "claude-opus-5-5"},
}

# USD per 1 million tokens: (input, output). Check each provider's pricing page when you teach.
PRICES = {
    "Qwen/Qwen3.5-9B": (0.17, 0.25),
    "openai/gpt-oss-120b": (0.15, 0.60),
    "qwen/qwen3.8-27b": (0.80, 4.00),
    "qwen3:4b-instruct": (0.0, 0.0),
    "qwen3:4b": (0.0, 0.0),
    "acme-intent": (0.0, 0.0),  # self-hosted: no per-token price (you pay for the machine instead)
    "openai/gpt-oss-20b": (0.10, 0.50),
    "gpt-5-mini": (0.25, 2.00),
    "claude-opus-5-5": (4.00, 20.00),
}
USD_TO_INR = 88.0
TIMEOUT_SECONDS = 60
MAX_RETRIES = 2  # the SDK retries 429s, 5xx and connection errors with backoff
# ---------------------------------------------------------------------------

import base64
import json
import mimetypes
import os
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import anthropic
import openai
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

# Load keys from the .env at the repo root (searching upwards), without overriding real env vars.
for _folder in Path(__file__).resolve().parents:
    if (_folder / ".env").exists():
        load_dotenv(_folder / ".env")
        break

PROVIDERS = {  # name: (base_url, env var holding the key)
    "together": ("https://api.together.xyz/v1", "TOGETHER_API_KEY"),
    "openai": (None, "OPENAI_API_KEY"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "ollama": ("http://localhost:11434/v1", None),
    "vllm": ("http://localhost:8000/v1", None),
    "anthropic": (None, "ANTHROPIC_API_KEY"),
}

# Errors worth trying another provider for: network, timeout, rate limit, server error.
RETRYABLE_ERRORS = (
    openai.APIConnectionError,
    openai.APITimeoutError,
    openai.RateLimitError,
    openai.InternalServerError,
    anthropic.APIConnectionError,
    anthropic.APITimeoutError,
    anthropic.RateLimitError,
    anthropic.InternalServerError,
)


class LLMError(Exception):
    """No model could produce a usable answer."""


@dataclass
class ChatResult:
    text: str
    model: str
    provider: str
    input_tokens: int = 0
    output_tokens: int = 0
    reasoning_tokens: int = 0
    latency_s: float = 0.0
    reasoning: str | None = None

    @property
    def cost_usd(self) -> float:
        return cost_usd(self.model, self.input_tokens, self.output_tokens)

    @property
    def cost_inr(self) -> float:
        return self.cost_usd * USD_TO_INR


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = PRICES.get(model, (0.0, 0.0))
    return input_tokens / 1e6 * price_in + output_tokens / 1e6 * price_out


def resolve(model: str | dict) -> dict:
    """Accept an alias from MODELS ("fast") or a full config dict."""
    if isinstance(model, dict):
        return model
    if model not in MODELS:
        raise ValueError(f"Unknown model alias '{model}'. Choose from: {', '.join(MODELS)}")
    return MODELS[model]


def is_available(model: str | dict) -> bool:
    """True if the provider's key is set (Ollama needs no key)."""
    _, key_env = PROVIDERS[resolve(model)["provider"]]
    return key_env is None or bool(os.getenv(key_env))


def _as_messages(messages: str | list[dict]) -> list[dict]:
    return [{"role": "user", "content": messages}] if isinstance(messages, str) else messages


@cache
def _openai_client(provider: str) -> openai.OpenAI:
    base_url, key_env = PROVIDERS[provider]
    if key_env and not os.getenv(key_env):
        raise LLMError(f"{key_env} is not set. Add it to the .env file at the repo root.")
    api_key = os.getenv(key_env) if key_env else "ollama"  # Ollama ignores the key
    return openai.OpenAI(base_url=base_url, api_key=api_key, timeout=TIMEOUT_SECONDS, max_retries=MAX_RETRIES)


@cache
def _anthropic_client() -> anthropic.Anthropic:
    return anthropic.Anthropic(timeout=TIMEOUT_SECONDS, max_retries=MAX_RETRIES)


def _openai_params(cfg: dict, kwargs: dict) -> dict:
    """Translate our model settings into request parameters for OpenAI-compatible APIs."""
    params = dict(kwargs)
    if "reasoning_effort" in cfg:
        params.setdefault("reasoning_effort", cfg["reasoning_effort"])
    if "reasoning" in cfg and cfg["provider"] == "together":  # hybrid models: thinking on/off
        extra = dict(params.pop("extra_body", {}) or {})
        extra.setdefault("reasoning", {"enabled": cfg["reasoning"]})
        params["extra_body"] = extra
    return params


def _to_anthropic(messages: list[dict]) -> tuple[str | None, list[dict]]:
    """Claude takes the system prompt separately and images in its own block format."""
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system") or None
    converted = []
    for m in messages:
        if m["role"] == "system":
            continue
        content = m["content"]
        if isinstance(content, list):
            blocks = []
            for part in content:
                if part["type"] == "image_url":
                    header, data = part["image_url"]["url"].split(",", 1)
                    media_type = header.removeprefix("data:").removesuffix(";base64")
                    blocks.append(
                        {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": data}}
                    )
                else:
                    blocks.append(part)
            content = blocks
        converted.append({"role": m["role"], "content": content})
    return system, converted


def chat(messages: str | list[dict], model: str | dict = "fast", **kwargs) -> ChatResult:
    """Send messages to a model and return its reply with tokens, latency and cost."""
    cfg = resolve(model)
    messages = _as_messages(messages)
    start = time.perf_counter()

    if cfg["provider"] == "anthropic":
        system, msgs = _to_anthropic(messages)
        params = {"max_tokens": kwargs.pop("max_tokens", 4096), **kwargs}
        if system:
            params["system"] = system
        r = _anthropic_client().messages.create(model=cfg["model"], messages=msgs, **params)
        return ChatResult(
            text="".join(b.text for b in r.content if b.type == "text"),
            reasoning="".join(b.thinking for b in r.content if b.type == "thinking") or None,
            model=cfg["model"],
            provider="anthropic",
            input_tokens=r.usage.input_tokens,
            output_tokens=r.usage.output_tokens,
            latency_s=time.perf_counter() - start,
        )

    client = _openai_client(cfg["provider"])
    r = client.chat.completions.create(model=cfg["model"], messages=messages, **_openai_params(cfg, kwargs))
    message = r.choices[0].message
    details = getattr(r.usage, "completion_tokens_details", None)
    return ChatResult(
        text=message.content or "",
        reasoning=getattr(message, "reasoning", None) or getattr(message, "reasoning_content", None),
        model=cfg["model"],
        provider=cfg["provider"],
        input_tokens=r.usage.prompt_tokens if r.usage else 0,
        output_tokens=r.usage.completion_tokens if r.usage else 0,
        reasoning_tokens=(getattr(details, "reasoning_tokens", 0) or 0) if details else 0,
        latency_s=time.perf_counter() - start,
    )


def stream_chat(messages: str | list[dict], model: str | dict = "fast", **kwargs) -> Iterator[str]:
    """Yield the reply text piece by piece as the model generates it."""
    cfg = resolve(model)
    messages = _as_messages(messages)

    if cfg["provider"] == "anthropic":
        system, msgs = _to_anthropic(messages)
        params = {"max_tokens": kwargs.pop("max_tokens", 4096), **kwargs}
        if system:
            params["system"] = system
        with _anthropic_client().messages.stream(model=cfg["model"], messages=msgs, **params) as stream:
            yield from stream.text_stream
        return

    client = _openai_client(cfg["provider"])
    stream = client.chat.completions.create(
        model=cfg["model"], messages=messages, stream=True, **_openai_params(cfg, kwargs)
    )
    for chunk in stream:
        if chunk.choices and chunk.choices[0].delta.content:  # some chunks carry only usage
            yield chunk.choices[0].delta.content


# ---------------------------------------------------------------------------
# Structured output: JSON that matches a Pydantic model
# ---------------------------------------------------------------------------
class StructuredOutputError(LLMError):
    def __init__(self, message: str, attempts: list[ChatResult]):
        super().__init__(message)
        self.attempts = attempts


def extract_json(text: str) -> str:
    """Pull the JSON object out of a reply that may have ```fences``` or extra words around it."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if start != -1 and end > start else text


def _merge(results: list[ChatResult]) -> ChatResult:
    """Combine retries into one result so cost and latency include every attempt."""
    last = results[-1]
    return ChatResult(
        text=last.text,
        model=last.model,
        provider=last.provider,
        reasoning=last.reasoning,
        input_tokens=sum(r.input_tokens for r in results),
        output_tokens=sum(r.output_tokens for r in results),
        reasoning_tokens=sum(r.reasoning_tokens for r in results),
        latency_s=sum(r.latency_s for r in results),
    )


def chat_json[T: BaseModel](
    messages: str | list[dict], schema: type[T], model: str | dict = "fast", retries: int = 2, **kwargs
) -> tuple[T, ChatResult]:
    """Ask for JSON matching `schema`; validate it; on failure, send the error back and retry."""
    cfg = resolve(model)
    messages = list(_as_messages(messages))
    schema_json = json.dumps(schema.model_json_schema())
    messages.append(
        {"role": "user", "content": f"Reply with ONLY a JSON object matching this JSON schema:\n{schema_json}"}
    )
    if cfg["provider"] in ("together", "openai"):  # these enforce the schema on the server too
        kwargs.setdefault(
            "response_format",
            {"type": "json_schema", "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema()}},
        )

    attempts: list[ChatResult] = []
    for _ in range(retries + 1):
        result = chat(messages, model=cfg, **kwargs)
        attempts.append(result)
        try:
            return schema.model_validate_json(extract_json(result.text)), _merge(attempts)
        except ValidationError as e:
            messages += [
                {"role": "assistant", "content": result.text},
                {"role": "user", "content": f"That JSON was invalid:\n{e}\nReturn corrected JSON only."},
            ]
    raise StructuredOutputError(f"{cfg['model']} never returned valid {schema.__name__} JSON", attempts)


# ---------------------------------------------------------------------------
# Several models: failover and cascades
# ---------------------------------------------------------------------------
def chat_with_failover(messages: str | list[dict], models: tuple = ("fast", "strong", "local"), **kwargs) -> ChatResult:
    """Try each model in order; move on when a provider is down, slow or rate-limiting us."""
    errors = []
    for m in models:
        if not is_available(m):
            errors.append(f"{m}: no API key")
            continue
        try:
            return chat(messages, model=m, **kwargs)
        except RETRYABLE_ERRORS as e:
            errors.append(f"{m}: {type(e).__name__}")
    raise LLMError("All models failed — " + "; ".join(errors))


def cascade_json[T: BaseModel](
    messages: str | list[dict], schema: type[T], models: tuple = ("fast", "strong"), retries: int = 1, **kwargs
) -> tuple[T, ChatResult, list[str]]:
    """Cheap model first; escalate to the next one if it fails validation or the provider errors.

    Returns (validated object, result of the model that answered, list of models tried).
    """
    tried, errors = [], []
    for m in models:
        if not is_available(m):
            errors.append(f"{m}: {PROVIDERS[resolve(m)['provider']][1]} not set")
            continue
        tried.append(m)
        try:
            obj, result = chat_json(messages, schema, model=m, retries=retries, **kwargs)
            return obj, result, tried
        except (StructuredOutputError, *RETRYABLE_ERRORS) as e:
            errors.append(f"{m}: {e}")
    raise LLMError("No model produced valid output — " + "; ".join(errors))


# ---------------------------------------------------------------------------
# Images
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Embeddings through an API (production: no PyTorch in the image)
# ---------------------------------------------------------------------------
def embed(texts: list[str], model: str, provider: str = "together", batch_size: int = 64) -> list[list[float]]:
    """Embed texts with an OpenAI-compatible embeddings endpoint, in batches."""
    client = _openai_client(provider)
    vectors = []
    for i in range(0, len(texts), batch_size):
        r = client.embeddings.create(model=model, input=texts[i : i + batch_size])
        vectors += [d.embedding for d in sorted(r.data, key=lambda d: d.index)]
    return vectors


def image_part(image: str | Path | bytes, mime_type: str | None = None) -> dict:
    """An image as an OpenAI-style content part (base64 data URL)."""
    if isinstance(image, (str, Path)):
        mime_type = mime_type or mimetypes.guess_type(str(image))[0] or "image/png"
        image = Path(image).read_bytes()
    data = base64.b64encode(image).decode()
    return {"type": "image_url", "image_url": {"url": f"data:{mime_type or 'image/png'};base64,{data}"}}


def image_message(text: str, image: str | Path | bytes, mime_type: str | None = None) -> dict:
    """A user message containing an image and a question about it."""
    return {"role": "user", "content": [image_part(image, mime_type), {"type": "text", "text": text}]}
