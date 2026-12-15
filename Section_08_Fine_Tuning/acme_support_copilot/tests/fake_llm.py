"""A fake LLM for tests: replies come from a script, so tests are fast, free and repeatable."""

import re

import httpx
import openai

from app import llm


class FakeLLM:
    def __init__(self, replies):
        # replies: list of strings (the reply text) or exceptions (raised instead of replying)
        self.replies = list(replies)
        self.calls = []

    def chat(self, messages, model="fast", **kwargs):
        cfg = llm.resolve(model)
        self.calls.append({"model": cfg["model"], "messages": messages, "kwargs": kwargs})
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return llm.ChatResult(
            text=reply, model=cfg["model"], provider=cfg["provider"], input_tokens=1000, output_tokens=100
        )

    def stream_chat(self, messages, model="fast", **kwargs):
        self.calls.append({"model": llm.resolve(model)["model"], "messages": messages})
        yield from re.findall(r"\S+\s*", self.replies.pop(0))  # word by word, spaces kept


def rate_limit_error():
    request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    return openai.RateLimitError("rate limited", response=httpx.Response(429, request=request), body=None)
