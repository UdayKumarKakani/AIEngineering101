"""A scripted LangChain chat model for agent tests: it replies with the AIMessages you give it, in order.

Use `tool_call("order_status", order_id="A-1039")` to make it ask for a tool, and `say("text")` to answer.
"""

import itertools

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

_ids = itertools.count(1)
USAGE = {"input_tokens": 1000, "output_tokens": 50, "total_tokens": 1050}
META = {"model_name": "openai/gpt-oss-120b"}


def tool_call(name: str, **args) -> AIMessage:
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": f"call_{next(_ids)}"}],
                     usage_metadata=USAGE, response_metadata=META)  # fmt: skip


def say(text: str) -> AIMessage:
    return AIMessage(text, usage_metadata=USAGE, response_metadata=META)


class FakeChatModel(BaseChatModel):
    responses: list = Field(default_factory=list)
    prompts: list = Field(default_factory=list)  # every list of messages the model was called with

    @property
    def _llm_type(self) -> str:
        return "fake-scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        self.prompts.append(messages)
        return ChatResult(generations=[ChatGeneration(message=self.responses.pop(0))])
