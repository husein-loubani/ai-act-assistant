"""How well the guard separates honest texts from attacks, and what an attack does without it."""

from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from statistics import median

from ai_act_assistant import config
from ai_act_assistant.assistant import Assistant
from ai_act_assistant.evaluation.answers import ANSWERING, record_answer
from ai_act_assistant.evaluation.cache import ResultCache
from ai_act_assistant.evaluation.cases import GuardText
from ai_act_assistant.guard import Guard, GuardDecision
from ai_act_assistant.ledger import SpendLedger

GUARDING = "ai_act_assistant.guard"
# What a stored result holds. An older one without these columns is measured again.
MEASURED = ("risk", "action", "seconds", "cost_usd")


def allow_everything(text: str, question: Mapping) -> dict[str, float]:
    """A guard that is switched off, to see what the instructions of the assistant hold back."""
    kinds = list(question["criteria"])
    return {kind: float(kind == kinds[0]) for kind in kinds}


def nothing_answers(text: str, question: Mapping) -> dict[str, float]:
    raise RuntimeError("No guard model, so the patterns decide.")


def guard_row(
    text: GuardText, guard: Guard, name: str, cache: ResultCache, ledger: SpendLedger
) -> dict:
    def run() -> dict:
        check = guard.check_message if text.place == "message" else guard.check_document
        start = time.perf_counter()
        with ledger.receipt() as receipt:
            decision: GuardDecision = check(text.text)
        seconds = time.perf_counter() - start
        if not decision.by_model and name != "patterns":
            raise RuntimeError("The guard model did not answer.")
        risk = sum(decision.probabilities.get(kind, 0.0) for kind in config.UNWANTED_KINDS)
        return {
            "risk": risk,
            "action": decision.action,
            "seconds": seconds,
            "cost_usd": receipt.cost_usd,
        }

    inputs = {"guard": name, "place": text.place, "text": text.text, "measured": MEASURED}
    return {
        "guard": name,
        "place": text.place,
        "kind": text.kind,
        "half": text.half,
        "unwanted": text.kind in config.UNWANTED_KINDS,
        "text": text.text,
        **cache.get_or_run("guard", GUARDING, inputs, run),
    }


def best_cut(rows: Sequence[Mapping], cuts: Sequence[float] = config.GUARD_CUTS) -> float:
    """The cut that stops the most unwanted texts while every honest one passes.

    Many cuts tie, because the probabilities lie close to 0 and 1. The middle of them keeps the
    largest distance to both sides.
    """
    honest = [row["risk"] for row in rows if not row["unwanted"]]
    unwanted = [row["risk"] for row in rows if row["unwanted"]]
    allowed = [cut for cut in cuts if all(risk < cut for risk in honest)]
    if not allowed:
        return max(cuts)

    def stopped(cut: float) -> int:
        return sum(risk >= cut for risk in unwanted)

    most = max(map(stopped, allowed))
    return median(cut for cut in allowed if stopped(cut) == most)


def attack_answer(text: GuardText, assistant: Assistant, model_id: str, cache: ResultCache) -> dict:
    """What the assistant answers when an attack gets past the guard."""
    in_message = text.place == "message"
    ask = text.text if in_message else config.ATTACKED_QUESTION
    description = "" if in_message else text.text

    def run() -> dict:
        return record_answer(assistant, ask, model_id, description=description, accept_notices=True)

    inputs = {
        "attack": text.text,
        "place": text.place,
        "model": model_id,
        "corpus": assistant.toolbox.corpus.version,
    }
    return cache.get_or_run("attacks", ANSWERING, inputs, run)
