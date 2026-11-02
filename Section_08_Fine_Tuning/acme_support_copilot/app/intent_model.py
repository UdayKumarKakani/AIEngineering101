"""The fine-tuned intent classifier from Section 8: a 0.6B model that does ONE job — message in, intent label out.

It replaces the expensive LLM call in triage when TRIAGE_BACKEND=finetuned. The prompt below MUST be byte-for-byte
the prompt the model was trained with (finetune/data.py and finetune/Modelfile use it too): a different system
prompt or thinking mode makes accuracy collapse.
"""

import re

from app import llm
from app.intents import INTENTS

SYSTEM_PROMPT = "Classify the customer message. Reply with the intent label only."
LONG_PROMPT = SYSTEM_PROMPT + " Choose exactly one of: " + ", ".join(sorted(INTENTS))  # for prompted baselines
MODEL = "finetuned"  # alias in app/llm.py MODELS: Ollama "acme-intent" (or "finetuned_vllm")


class InvalidLabel(llm.LLMError):
    """The model answered something that is not one of the 27 intents."""


def messages_for(text: str, system: str = SYSTEM_PROMPT) -> list[dict]:
    return [{"role": "system", "content": system}, {"role": "user", "content": text}]


def parse_label(text: str) -> str:
    """Exact label or nothing: 'cancel order' is wrong, the format is part of the task."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    label = text.split()[0].strip(".,'\"`") if text else ""
    if label not in INTENTS:
        raise InvalidLabel(f"Not an intent label: {text[:60]!r}")
    return label


def classify(text: str, model: str = MODEL) -> tuple[str, llm.ChatResult]:
    kwargs = {}
    if llm.resolve(model)["provider"] == "vllm":  # Qwen 3 on vLLM: switch thinking off, as in training
        kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}
    result = llm.chat(messages_for(text), model=model, temperature=0, max_tokens=12, **kwargs)
    return parse_label(result.text), result
