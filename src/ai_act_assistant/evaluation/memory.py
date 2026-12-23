"""
The baseline: a model that answers from what it learned in training, without sources and tools.

It has a module of its own, so a change to the app does not throw its saved answers away.
"""

from __future__ import annotations

from collections.abc import Callable

from langchain_core.language_models import BaseChatModel

from ai_act_assistant import config
from ai_act_assistant.corpus.timeline import format_date
from ai_act_assistant.evaluation.cache import ResultCache
from ai_act_assistant.evaluation.cases import Case
from ai_act_assistant.ledger import SpendLedger
from ai_act_assistant.texts import load_prompt, wrap_untrusted


def ask_from_memory(
    case: Case,
    build_model: Callable[[str], BaseChatModel],
    ledger: SpendLedger,
    model_id: str,
    repeat: int,
    cache: ResultCache,
) -> dict:
    """What the same model says without the app."""

    def run() -> dict:
        today = f"Today is {format_date(config.EVALUATION_DAY)}."
        question = f"{today}\n\n{wrap_untrusted('question', case.ask)}"
        with ledger.receipt() as receipt:
            message = build_model(model_id).invoke(
                [("system", load_prompt("evaluate_memory")), ("human", question)]
            )
        return {
            "refused": "",
            "text": message.text,
            "labeled": message.text,
            "cost_usd": receipt.cost_usd,
        }

    inputs = {"ask": case.ask, "model": model_id, "repeat": repeat, "day": config.EVALUATION_DAY}
    return cache.get_or_run("memory", __name__, inputs, run)
