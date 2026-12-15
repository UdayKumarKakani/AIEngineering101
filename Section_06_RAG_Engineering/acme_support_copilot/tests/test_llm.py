import pytest
from pydantic import BaseModel

from app import llm
from tests.fake_llm import FakeLLM, rate_limit_error


class Ticket(BaseModel):
    category: str
    priority: int


@pytest.fixture
def keys(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")


def use(monkeypatch, replies):
    fake = FakeLLM(replies)
    monkeypatch.setattr(llm, "chat", fake.chat)
    return fake


def test_resolve_alias_and_unknown():
    assert llm.resolve("fast")["provider"] == "groq"
    with pytest.raises(ValueError):
        llm.resolve("gpt-99")


def test_cost_is_per_million_tokens():
    price_in, price_out = llm.PRICES["openai/gpt-oss-120b"]
    assert llm.cost_usd("openai/gpt-oss-120b", 1_000_000, 1_000_000) == pytest.approx(price_in + price_out)
    assert llm.cost_usd("unknown-model", 1000, 1000) == 0


@pytest.mark.parametrize(
    "reply",
    ['{"category": "billing", "priority": 3}', '```json\n{"category": "billing", "priority": 3}\n```',
     'Sure! Here it is: {"category": "billing", "priority": 3} Hope that helps.'],
)  # fmt: skip
def test_extract_json_handles_fences_and_chatter(reply):
    assert Ticket.model_validate_json(llm.extract_json(reply)).priority == 3


def test_chat_json_retries_with_the_error(monkeypatch, keys):
    fake = use(monkeypatch, ["not json at all", '{"category": "billing", "priority": "high"}',
                             '{"category": "billing", "priority": 3}'])  # fmt: skip
    obj, result = llm.chat_json("Classify: double charge", Ticket, retries=2)
    assert obj == Ticket(category="billing", priority=3)
    assert len(fake.calls) == 3
    assert "invalid" in fake.calls[1]["messages"][-1]["content"]  # the error was sent back
    assert result.input_tokens == 3000  # cost covers every attempt


def test_chat_json_gives_up(monkeypatch, keys):
    use(monkeypatch, ["nope", "still nope"])
    with pytest.raises(llm.StructuredOutputError):
        llm.chat_json("Classify", Ticket, retries=1)


def test_cascade_escalates_to_strong_model(monkeypatch, keys):
    fake = use(monkeypatch, ["bad", "bad", '{"category": "billing", "priority": 2}'])
    obj, result, tried = llm.cascade_json("Classify", Ticket, models=("fast", "strong"), retries=1)
    assert tried == ["fast", "strong"]
    assert result.model == llm.MODELS["strong"]["model"]
    assert [c["model"] for c in fake.calls] == [llm.MODELS["fast"]["model"]] * 2 + [llm.MODELS["strong"]["model"]]


def test_failover_moves_on_after_rate_limit(monkeypatch, keys):
    use(monkeypatch, [rate_limit_error(), "hello from the strong model"])
    result = llm.chat_with_failover("Hi", models=("fast", "strong"))
    assert result.text == "hello from the strong model"


def test_failover_skips_models_without_a_key(monkeypatch, keys):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    use(monkeypatch, ["hi"])
    assert llm.chat_with_failover("Hi", models=("openai", "fast")).model == llm.MODELS["fast"]["model"]


def test_failover_raises_when_everything_fails(monkeypatch, keys):
    use(monkeypatch, [rate_limit_error(), rate_limit_error()])
    with pytest.raises(llm.LLMError):
        llm.chat_with_failover("Hi", models=("fast", "strong"))


def test_image_message_is_a_base64_data_url():
    message = llm.image_message("What is this?", b"\x89PNG fake bytes", "image/png")
    assert message["content"][0]["image_url"]["url"].startswith("data:image/png;base64,")
    assert message["content"][1] == {"type": "text", "text": "What is this?"}


def test_claude_message_conversion():
    msgs = [{"role": "system", "content": "Be brief"}, llm.image_message("Read it", b"abc", "image/png")]
    system, converted = llm._to_anthropic(msgs)
    assert system == "Be brief"
    assert converted[0]["content"][0]["source"] == {"type": "base64", "media_type": "image/png", "data": "YWJj"}


def test_hybrid_reasoning_flag_goes_in_extra_body():
    together_hybrid = {"provider": "together", "model": "Qwen/Qwen3.5-9B", "reasoning": False}
    params = llm._openai_params(together_hybrid, {"temperature": 0})
    assert params["extra_body"] == {"reasoning": {"enabled": False}}
    assert llm._openai_params(llm.MODELS["strong"], {})["reasoning_effort"] == "low"
