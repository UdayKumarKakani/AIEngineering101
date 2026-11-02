"""Cheap triage: the fine-tuned intent model behind TRIAGE_BACKEND=finetuned, with the LLM as fallback."""

import json
import re
from pathlib import Path

import pytest

from app import intent_model, llm, triage
from finetune import data
from tests.fake_llm import FakeLLM, rate_limit_error

PROJECT = Path(__file__).resolve().parent.parent
GOOD_TRIAGE = json.dumps({"intent": "payment_issue", "priority": "high", "summary": "UPI charged twice."})
TICKET = {"subject": "Money deducted twice", "message": "Rs 2,499 debited twice through UPI for A-1090."}


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setenv("TOGETHER_API_KEY", "test-key")
    fake = FakeLLM([])
    monkeypatch.setattr(llm, "chat", fake.chat)
    return fake


@pytest.fixture
def finetuned(monkeypatch):
    monkeypatch.setattr(triage, "TRIAGE_BACKEND", "finetuned")


@pytest.mark.parametrize(
    ("reply", "label"),
    [("payment_issue", "payment_issue"), (" track_order\n", "track_order"),
     ("<think>\n\n</think>\n\nget_refund", "get_refund"), ("cancel_order.", "cancel_order")],
)  # fmt: skip
def test_parse_label(reply, label):
    assert intent_model.parse_label(reply) == label


@pytest.mark.parametrize("reply", ["cancel order", "The intent is cancel_order", "", "refund_please"])
def test_parse_label_rejects_anything_else(reply):
    with pytest.raises(intent_model.InvalidLabel):
        intent_model.parse_label(reply)


def test_classify_sends_the_training_prompt(fake):
    fake.replies = ["track_order"]
    label, result = intent_model.classify("where is my parcel")
    assert label == "track_order" and result.model == "acme-intent" and result.cost_inr == 0
    assert fake.calls[0]["messages"] == [
        {"role": "system", "content": "Classify the customer message. Reply with the intent label only."},
        {"role": "user", "content": "where is my parcel"},
    ]


def test_vllm_switches_thinking_off(fake):
    fake.replies = ["track_order"]
    intent_model.classify("where is my parcel", model="finetuned_vllm")
    assert fake.calls[0]["kwargs"]["extra_body"] == {"chat_template_kwargs": {"enable_thinking": False}}


def test_triage_api_uses_the_finetuned_model(client, fake, finetuned):
    fake.replies = ["payment_issue"]
    body = client.post("/tickets/triage", json=TICKET).json()
    assert body["intent"] == "payment_issue" and body["priority"] == "high"  # "twice" → urgent
    assert body["model"] == "acme-intent" and body["models_tried"] == ["finetuned"]
    assert body["summary"] == "Rs 2,499 debited twice through UPI for A-1090."
    assert len(fake.calls) == 1  # one tiny call, no big LLM


@pytest.mark.parametrize("failure", ["Sure! The intent is a payment problem.", rate_limit_error()])
def test_falls_back_to_the_llm_when_the_small_model_fails(client, fake, finetuned, failure):
    fake.replies = [failure, GOOD_TRIAGE]
    body = client.post("/tickets/triage", json=TICKET).json()
    assert body["models_tried"] == ["fast"] and body["model"] == llm.MODELS["fast"]["model"]


def test_llm_backend_is_still_the_default(client, fake):
    fake.replies = [GOOD_TRIAGE]
    assert client.post("/tickets/triage", json=TICKET).json()["models_tried"] == ["fast"]


@pytest.mark.parametrize(
    ("intent", "subject", "message", "priority"),
    [("track_order", "Where is it", "Order A-1201 is late", "medium"),
     ("newsletter_subscription", "Stop", "Too many emails", "low"),
     ("complaint", "Bad", "Not happy", "high"),
     ("check_refund_policy", "Return", "The jar arrived cracked", "high")],
)  # fmt: skip
def test_rule_priority(intent, subject, message, priority):
    assert triage.rule_priority(intent, subject, message) == priority


# ---- Training and serving must use the same prompt -----------------------------------
class StubTokenizer:
    eos_token = "<|im_end|>"

    def apply_chat_template(self, messages, **kwargs):
        self.kwargs = kwargs
        return " | ".join(m["content"] for m in messages)


def test_training_pairs_use_the_serving_prompt_with_thinking_off():
    tok = StubTokenizer()
    pair = data.to_pair(tok, "where is my parcel", "track_order")
    assert pair == {
        "prompt": f"{intent_model.SYSTEM_PROMPT} | where is my parcel",
        "completion": "track_order<|im_end|>",
    }
    assert tok.kwargs["enable_thinking"] is False and tok.kwargs["add_generation_prompt"] is True


def test_modelfile_matches_the_serving_prompt():
    modelfile = (PROJECT / "finetune" / "Modelfile").read_text()
    assert re.search(r'SYSTEM """(.*?)"""', modelfile).group(1) == intent_model.SYSTEM_PROMPT
    assert "<think>\n\n</think>" in modelfile  # thinking off, exactly like the training prompts


def test_finetuned_alias_points_at_the_ollama_model():
    assert llm.resolve("finetuned") == {"provider": "ollama", "model": "acme-intent"}
