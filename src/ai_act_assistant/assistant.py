"""
One question from start to end: guard, translation, search, answer, check.

The first three steps always run in this order, so an answer never starts from the model's
own memory of a law that has changed since. Only then a LangChain agent takes over: it
writes the answer from the numbered sources and decides whether it needs a tool. The code
checks what it wrote before the answer counts as finished.

Text from outside is only ever part of a user message, between tags. The system message is
the same for everyone, which also lets the provider cache it.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import date

from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ToolCallLimitMiddleware,
    ToolErrorMiddleware,
    wrap_model_call,
)
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.tools import StructuredTool
from langgraph.errors import GraphBubbleUp

from ai_act_assistant import config
from ai_act_assistant.corpus.timeline import format_date
from ai_act_assistant.events import (
    AnswerStarted,
    Done,
    Event,
    Refused,
    SourceCard,
    SourcesFound,
    Step,
    StepName,
    Text,
    ToolUse,
)
from ai_act_assistant.guard import Guard
from ai_act_assistant.ledger import BudgetError, Receipt, SpendLedger
from ai_act_assistant.privacy import mask_personal_data
from ai_act_assistant.query import Exchange, Translator
from ai_act_assistant.search.searcher import DEFAULTS, SearchSettings
from ai_act_assistant.sources import SourceList, check_citations, with_labels
from ai_act_assistant.texts import clean, load_prompt, wrap_untrusted
from ai_act_assistant.tools.toolbox import Toolbox, ToolSpec

CACHED = {"cache_control": {"type": "ephemeral"}}


class InputError(ValueError):
    """What the user entered cannot be used; the message says why."""


class AssistantError(RuntimeError):
    """The answer failed; the message is written for the user."""


@dataclass
class _Turn:
    sources: SourceList
    notices: list[str] = field(default_factory=list)
    # Filled while the agent runs.
    answer: str = ""
    cut_off: bool = False
    # Arguments of the running tool calls, by the id of the call.
    calls: dict[str, dict] = field(default_factory=dict)
    model: str = ""


def _check_text(text: str, limit: int) -> str:
    cleaned = clean(text)
    if not cleaned:
        raise InputError("Enter some text first.")
    if len(cleaned) > limit:
        raise InputError(f"The text has {len(cleaned):,} characters; the limit is {limit:,}.")
    return mask_personal_data(cleaned)


def _tool_error(error: Exception, request: object) -> str | None:
    """Wrong arguments go back to the model, which can correct them. Other errors do not."""
    return str(error) if isinstance(error, ValueError) else None


class Assistant:
    def __init__(
        self,
        *,
        toolbox: Toolbox,
        guard: Guard,
        translator: Translator,
        ledger: SpendLedger,
        build_model: Callable[[str], BaseChatModel],
        settings: SearchSettings = DEFAULTS,
        today: date | None = None,
    ) -> None:
        self.toolbox = toolbox
        self.guard = guard
        self.translator = translator
        self.ledger = ledger
        self.settings = settings
        self._build_model = build_model
        self._today = today

    def accept_description(self, text: str) -> str:
        """The description of the user's system as it may be used, checked like a document."""
        cleaned = _check_text(text, config.MAX_DESCRIPTION_CHARS)
        if self.guard.check_document(cleaned).action != "allow":
            raise InputError(config.DESCRIPTION_REFUSED)
        return cleaned

    def answer(
        self,
        question: str,
        *,
        history: Sequence[Exchange] = (),
        description: str = "",
        model_id: str = config.ANSWER_MODEL,
    ) -> Iterator[Event]:
        """Answer one question. `description` has to come from `accept_description`."""
        cleaned = _check_text(question, config.MAX_QUESTION_CHARS)
        started = time.perf_counter()
        with self.ledger.receipt() as receipt:
            kind = yield from self._screen(cleaned, history, receipt)
            if kind is None:
                return
            turn = _Turn(SourceList(self.toolbox.corpus), model=model_id)
            if kind != "small_talk":
                yield from self._retrieve(cleaned, history, turn)
            messages = self._messages(cleaned, history, description, turn.sources)
            yield from self._write(messages, turn, model_id)
            yield self._finish(cleaned, turn, receipt, time.perf_counter() - started)

    def _screen(
        self, question: str, history: Sequence[Exchange], receipt: Receipt
    ) -> Iterator[Event]:
        yield Step(name="guard", status="running")
        start = time.perf_counter()
        previous = history[-1].question if history else ""
        decision = self.guard.check_message(question, previous=previous)
        if decision.action != "allow":
            reply = config.REPHRASE if decision.action == "rephrase" else config.DECLINE
            yield Refused(
                kind=decision.kind,
                action=decision.action,
                text=reply,
                cost_usd=receipt.cost_usd,
            )
            return None
        yield _done("guard", start, [config.GUARD_DETAILS[decision.by_model, decision.kind]])
        return decision.kind

    def _retrieve(self, question: str, history: Sequence[Exchange], turn: _Turn) -> Iterator[Event]:
        yield Step(name="translate", status="running")
        start = time.perf_counter()
        translation = self.translator.translate(question, history)
        yield _done("translate", start, [translation.question, *translation.variants])

        yield Step(name="search", status="running")
        start = time.perf_counter()
        found = self.toolbox.searcher.search(translation.to_request(question), self.settings)
        for hit in found.hits:
            turn.sources.add(hit.passage, hit.found_by)
        turn.notices += [text for text in (translation.notice, found.notice) if text]
        yield _done("search", start, [f"{len(turn.sources)} passages"])
        yield _cards(turn.sources)

    def _messages(
        self,
        question: str,
        history: Sequence[Exchange],
        description: str,
        sources: SourceList,
    ) -> list[BaseMessage]:
        today = self._today or date.today()
        parts = [f"Today is {format_date(today)}."]
        if len(sources):
            numbers = [item.number for item in sources]
            parts.append(wrap_untrusted("sources", sources.to_text(numbers)))
        if description:
            parts.append(wrap_untrusted("system_description", description))
        if history:
            # Without this the model took back right answers, because their sources were gone.
            parts.append(load_prompt("follow_up"))
        parts.append(wrap_untrusted("question", question))
        messages: list[BaseMessage] = []
        for exchange in history[-config.HISTORY_TURNS :]:
            messages.append(HumanMessage(wrap_untrusted("question", exchange.question)))
            messages.append(AIMessage(exchange.answer))
        # Marked for the cache, because every tool call sends the sources again.
        text = {"type": "text", "text": "\n\n".join(parts), **CACHED}
        return [*messages, HumanMessage([text])]

    def _tool(self, spec: ToolSpec, sources: SourceList) -> StructuredTool:
        return StructuredTool.from_function(
            func=lambda **arguments: self.toolbox.run(spec.name, arguments, sources),
            name=spec.name,
            description=spec.description,
            # As plain JSON schema, so the toolbox is the one place that checks arguments.
            args_schema=spec.arguments.model_json_schema(),
            response_format="content_and_artifact",
        )

    def _agent(self, model_id: str, turn: _Turn):
        @wrap_model_call
        def with_backup(request, handler):
            """The backup model answers when the chosen one fails, unless money is the reason."""
            try:
                return handler(request)
            except (BudgetError, GraphBubbleUp):
                raise
            except Exception:
                turn.model = config.FALLBACK_MODEL
                turn.notices.append(config.BACKUP_ANSWERED)
                return handler(request.override(model=self._build_model(config.FALLBACK_MODEL)))

        return create_agent(
            self._build_model(model_id),
            [self._tool(spec, turn.sources) for spec in self.toolbox.specs],
            system_prompt=SystemMessage(
                [{"type": "text", "text": load_prompt("assistant"), **CACHED}]
            ),
            middleware=[
                with_backup,
                ToolCallLimitMiddleware(run_limit=config.MAX_TOOL_CALLS),
                ModelCallLimitMiddleware(
                    run_limit=config.MAX_TOOL_CALLS + 2, exit_behavior="error"
                ),
                ToolErrorMiddleware(_tool_error),
            ],
        )

    def _write(self, messages: list[BaseMessage], turn: _Turn, model_id: str) -> Iterator[Event]:
        yield Step(name="answer", status="running")
        start = time.perf_counter()
        try:
            stream = self._agent(model_id, turn).stream(
                {"messages": messages}, stream_mode=["messages", "updates"], version="v2"
            )
            streaming = None
            for part in stream:
                if part["type"] == "messages":
                    chunk, _ = part["data"]
                    if isinstance(chunk, AIMessageChunk) and chunk.text:
                        if chunk.id != streaming:
                            streaming = chunk.id
                            yield AnswerStarted()
                        yield Text(text=chunk.text)
                    continue
                for update in part["data"].values():
                    for message in (update or {}).get("messages", []):
                        yield from self._follow(message, turn)
        except (BudgetError, AssistantError):
            raise
        except Exception as error:
            raise AssistantError(config.ANSWER_FAILED) from error
        if not turn.answer.strip():
            raise AssistantError(config.ANSWER_FAILED)
        yield _done("answer", start, [])

    def _follow(self, message: BaseMessage, turn: _Turn) -> Iterator[Event]:
        """Report the tools a model asks for and what they returned; keep the last text."""
        if isinstance(message, AIMessage):
            turn.answer = "" if message.tool_calls else message.text
            turn.cut_off = message.response_metadata.get("finish_reason") == "length"
            turn.calls |= {call["id"]: call["args"] for call in message.tool_calls}
            for call in message.tool_calls:
                yield ToolUse(
                    id=call["id"],
                    name=call["name"],
                    title=self.toolbox.title(call["name"]),
                    arguments=call["args"],
                )
        elif isinstance(message, ToolMessage):
            failed = message.status == "error"
            yield ToolUse(
                id=message.tool_call_id,
                name=message.name,
                title=self.toolbox.title(message.name),
                arguments=turn.calls.get(message.tool_call_id, {}),
                result=None if failed else message.artifact,
                error=str(message.content) if failed else None,
            )
            if not failed:
                yield _cards(turn.sources)

    def _finish(self, question: str, turn: _Turn, receipt: Receipt, seconds: float) -> Done:
        report = check_citations(turn.answer.strip(), turn.sources, asked=question)
        usage = [entry["usage"] for entry in receipt.entries]
        cached = [(item.get("input_token_details") or {}).get("cache_read") or 0 for item in usage]
        return Done(
            question=question,
            text=report.text,
            for_history=with_labels(report.text, turn.sources),
            cited=report.cited,
            problems=[*([config.ANSWER_CUT_OFF] if turn.cut_off else []), *report.problems],
            notices=list(dict.fromkeys(turn.notices)),
            model=turn.model,
            input_tokens=sum(item.get("input_tokens", 0) for item in usage),
            cached_tokens=sum(cached),
            output_tokens=sum(item.get("output_tokens", 0) for item in usage),
            cost_usd=receipt.cost_usd,
            seconds=seconds,
        )


def _done(name: StepName, start: float, details: list[str]) -> Step:
    return Step(name=name, status="done", details=details, seconds=time.perf_counter() - start)


def _cards(sources: SourceList) -> SourcesFound:
    return SourcesFound(sources=[SourceCard.of(item) for item in sources])
