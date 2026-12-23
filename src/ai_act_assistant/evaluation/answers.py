"""Ask the assistant a test question exactly as the app does, and keep what it reported."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from ai_act_assistant import config
from ai_act_assistant.assistant import Assistant
from ai_act_assistant.evaluation.cache import ResultCache
from ai_act_assistant.evaluation.cases import Case
from ai_act_assistant.evaluation.retrieval import is_found
from ai_act_assistant.events import Done, Refused, SourcesFound, ToolUse
from ai_act_assistant.query import Exchange
from ai_act_assistant.sources import SourceList
from ai_act_assistant.tools.toolbox import Toolbox

ANSWERING = "ai_act_assistant.assistant"


def record_answer(
    assistant: Assistant,
    ask: str,
    model_id: str,
    *,
    history: Sequence[Exchange] = (),
    description: str = "",
    accept_notices: bool = False,
) -> dict:
    """One turn as a plain record.

    A turn in which something was replaced, such as the model or the search by meaning, is an
    error here, because its numbers would describe the replacement.
    """
    tools: list[dict] = []
    sources: list[dict] = []
    for event in assistant.answer(ask, history=history, description=description, model_id=model_id):
        if isinstance(event, SourcesFound):
            sources = [
                {
                    "number": card.number,
                    "label": card.label,
                    "about": card.about,
                    "text": card.text,
                    "refs": card.refs,
                }
                for card in event.sources
            ]
        elif isinstance(event, ToolUse) and (event.result or event.error):
            tools.append({"name": event.name, "arguments": event.arguments, "error": event.error})
        elif isinstance(event, Refused):
            return {"refused": event.kind, "text": event.text, "cost_usd": event.cost_usd}
        elif isinstance(event, Done):
            if event.notices and not accept_notices:
                raise RuntimeError("; ".join(event.notices))
            return {
                "refused": "",
                "text": event.text,
                "labeled": event.for_history,
                "cited": event.cited,
                "sources": [source for source in sources if source["number"] in event.cited],
                "found_refs": [ref for source in sources for ref in source["refs"]],
                "tools": tools,
                "problems": event.problems,
                "input_tokens": event.input_tokens,
                "cached_tokens": event.cached_tokens,
                "output_tokens": event.output_tokens,
                "cost_usd": event.cost_usd,
                "seconds": event.seconds,
            }
    raise RuntimeError("The answer has no end.")


def ask_app(
    case: Case, assistant: Assistant, model_id: str, repeat: int, cache: ResultCache
) -> dict:
    inputs = {
        "ask": case.ask,
        "model": model_id,
        "repeat": repeat,
        "corpus": assistant.toolbox.corpus.version,
        "day": config.EVALUATION_DAY,
    }
    return cache.get_or_run(
        "answers", ANSWERING, inputs, lambda: record_answer(assistant, case.ask, model_id)
    )


def _matches(given: Mapping, expected: Mapping) -> bool:
    return all(given.get(name) == value for name, value in expected.items())


def right_tools(case: Case, tools: Sequence[Mapping]) -> bool | None:
    """Whether the tools fit the question; None when the question leaves them open."""
    if case.tools is None:
        return None
    used = [tool for tool in tools if not tool["error"]]
    if not case.tools:
        return not any(tool["name"] in config.CALCULATING_TOOLS for tool in used)
    return all(
        any(tool["name"] == name and _matches(tool["arguments"], wanted) for tool in used)
        for name, wanted in case.tools.items()
    )


def calculated_results(tools: Sequence[Mapping], toolbox: Toolbox) -> list[str]:
    """What the tools told the model, worked out again from the arguments it gave."""
    return [
        toolbox.run(tool["name"], tool["arguments"], SourceList(toolbox.corpus))[1].to_text()
        for tool in tools
        if tool["name"] in config.CALCULATING_TOOLS and not tool["error"]
    ]


def share_cited(case: Case, record: Mapping) -> float | None:
    """The share of the provisions a question needs that the answer really cites."""
    if not case.needs or record["refused"]:
        return None
    refs = [ref for source in record["sources"] for ref in source["refs"]]
    return sum(is_found(need, refs) for need in case.needs) / len(case.needs)
