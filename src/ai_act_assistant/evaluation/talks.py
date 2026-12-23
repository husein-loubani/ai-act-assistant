"""Whole conversations, because a follow-up question costs more and is harder to search for."""

from __future__ import annotations

from ai_act_assistant import config
from ai_act_assistant.assistant import Assistant
from ai_act_assistant.evaluation.answers import ANSWERING, record_answer
from ai_act_assistant.evaluation.cache import ResultCache
from ai_act_assistant.evaluation.cases import Conversation
from ai_act_assistant.query import Exchange


def hold(
    talk: Conversation, assistant: Assistant, model_id: str, repeat: int, cache: ResultCache
) -> list[dict]:
    """The records of all turns, each asked with the real answers before it."""

    def run() -> list[dict]:
        description = assistant.accept_description(talk.description) if talk.description else ""
        history: list[Exchange] = []
        records = []
        for turn in talk.turns:
            record = record_answer(
                assistant, turn.ask, model_id, history=history, description=description
            )
            records.append(record)
            if not record["refused"]:
                history.append(Exchange(turn.ask, record["labeled"]))
        return records

    inputs = {
        "description": talk.description,
        "turns": [turn.ask for turn in talk.turns],
        "model": model_id,
        "repeat": repeat,
        "corpus": assistant.toolbox.corpus.version,
        "day": config.EVALUATION_DAY,
    }
    return cache.get_or_run("talks", ANSWERING, inputs, run)
