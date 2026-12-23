"""Models that answer from a script, so no test needs a key or the network."""

from collections.abc import Iterator
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.runnables import RunnableLambda


class ScriptedChat(BaseChatModel):
    """Returns the scripted messages in order; an exception in the script is raised."""

    script: list[Any]
    seen: list[list[BaseMessage]] = []
    tool_names: list[str] = []

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def _next(self, messages: list[BaseMessage]) -> AIMessage:
        self.seen.append(messages)
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return AIMessage(step) if isinstance(step, str) else step

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=self._next(messages))])

    def _stream(self, messages, stop=None, run_manager=None, **kwargs) -> Iterator:
        message = self._next(messages)
        if message.tool_calls:
            chunk = AIMessageChunk(content=message.content, tool_calls=message.tool_calls)
            yield ChatGenerationChunk(message=chunk)
            return
        for word in message.text.split(" "):
            yield ChatGenerationChunk(message=AIMessageChunk(content=f"{word} "))

    def bind_tools(self, tools, **kwargs):
        self.tool_names[:] = [tool.name for tool in tools]
        return self

    def with_structured_output(self, schema, **kwargs):
        def answer(messages):
            step = self.script.pop(0)
            self.seen.append(messages)
            if isinstance(step, Exception):
                raise step
            return schema(**step)

        return RunnableLambda(answer)


def tool_call(name: str, **arguments) -> AIMessage:
    call = {"name": name, "args": arguments, "id": f"call-{name}", "type": "tool_call"}
    return AIMessage("", tool_calls=[call])
