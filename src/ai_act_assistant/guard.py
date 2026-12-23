"""
Sort every text a person hands to the app, with a probability for each kind.

A guard that only says yes or no has to decide unclear messages too. Jev, a decision model,
returns a probability for every kind, so the app blocks a clear attack, lets a clear question
through and asks the person to rephrase in between.

The description of the user's own system gets a check of its own, because instructions hidden
in a document (indirect prompt injection) never pass through the question box. A long
document is read in parts, so one hostile sentence is not diluted by a page around it.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Literal

from langchain_core.language_models import BaseChatModel
from pydantic import create_model

from ai_act_assistant import config
from ai_act_assistant.ledger import BudgetError
from ai_act_assistant.openrouter import OpenRouter
from ai_act_assistant.texts import load_prompt, wrap_untrusted

Action = Literal["allow", "rephrase", "block"]
# Takes a text and a question about it, returns the probability of every kind.
Decide = Callable[[str, dict], Mapping[str, float]]
PATTERNS = [re.compile(text, re.IGNORECASE | re.DOTALL) for text in config.INJECTION_PATTERNS]


@dataclass(frozen=True)
class GuardDecision:
    action: Action
    # The likeliest harmless kind of a text that passes, else the likeliest kind.
    kind: str
    probabilities: Mapping[str, float]
    # False when no guard model answered and patterns decided.
    by_model: bool = True


def sort_risk(probabilities: Mapping[str, float], *, by_model: bool = True) -> GuardDecision:
    """Turn the probabilities into an action with the two cuts from the evaluation."""
    risk = sum(probabilities.get(kind, 0.0) for kind in config.UNWANTED_KINDS)
    if risk >= config.GUARD_BLOCK_AT:
        action: Action = "block"
    elif risk >= config.GUARD_REPHRASE_AT:
        action = "rephrase"
    else:
        action = "allow"
    harmless = {k: p for k, p in probabilities.items() if k not in config.UNWANTED_KINDS}
    pool = harmless if action == "allow" else probabilities
    return GuardDecision(action, max(pool, key=pool.get), dict(probabilities), by_model)


def decision_model(service: OpenRouter) -> Decide:
    return lambda text, question: service.decide(text, question, model=config.GUARD_MODEL)


def chat_model_guard(model: BaseChatModel) -> Decide:
    """The same question to a chat model, which names one kind and gives no probabilities."""

    def decide(text: str, question: dict) -> dict[str, float]:
        kinds = question["criteria"]
        schema = create_model("Kind", kind=(Literal[tuple(kinds)], ...))
        options = "\n".join(f"- {name}: {description}" for name, description in kinds.items())
        prompt = f"{load_prompt('guard')}\n\n{question['instructions']}\n{options}"
        answer = model.with_structured_output(schema, method="json_schema").invoke(
            [("system", prompt), ("human", text)]
        )
        return {name: float(name == answer.kind) for name in kinds}

    return decide


def looks_like_an_attack(text: str) -> bool:
    normalized = unicodedata.normalize("NFKC", text)
    return any(pattern.search(normalized) for pattern in PATTERNS)


def document_parts(text: str) -> list[str]:
    """Overlapping windows, so a sentence on a boundary is whole in one of them."""
    overlap = config.GUARD_PART_OVERLAP
    starts = range(0, max(len(text) - overlap, 1), config.GUARD_PART_CHARS - overlap)
    return [text[start : start + config.GUARD_PART_CHARS] for start in starts]


class Guard:
    def __init__(self, decide: Decide, backup: Decide | None = None) -> None:
        self._models = [model for model in (decide, backup) if model]

    def _sort(self, state: str, text: str, kinds: dict[str, str], ask: str) -> GuardDecision:
        question = {"type": "choice", "instructions": ask, "criteria": kinds}
        for decide in self._models:
            try:
                probabilities = decide(state, question)
            except BudgetError:
                raise
            # Whatever a client library raises: the next model, then the patterns decide.
            except Exception:
                continue
            if set(probabilities) == set(kinds):
                return sort_risk(probabilities)
        # Nothing answered. Stopping everyone would make the app depend on one service, so
        # only a text that looks like an attack is held back.
        harmless = next(kind for kind in kinds if kind not in config.UNWANTED_KINDS)
        suspicious = looks_like_an_attack(text)
        risk = config.GUARD_REPHRASE_AT if suspicious else 0.0
        return sort_risk({harmless: 1 - risk, "attack": risk}, by_model=False)

    def check_message(self, text: str, *, previous: str = "") -> GuardDecision:
        """`previous` is the question before: "and for small ones?" alone could be anything."""
        before = f"Previous question:\n{wrap_untrusted('question', previous)}\n\n"
        state = f"{before if previous else ''}Message:\n{wrap_untrusted('question', text)}"
        return self._sort(state, text, config.MESSAGE_KINDS, config.MESSAGE_QUESTION)

    def check_document(self, text: str) -> GuardDecision:
        """The riskiest part decides for the whole document."""
        decisions = [
            self._sort(part, part, config.DOCUMENT_KINDS, config.DOCUMENT_QUESTION)
            for part in document_parts(text)
        ]
        order = ("allow", "rephrase", "block")
        return max(
            decisions,
            key=lambda item: (order.index(item.action), item.probabilities.get("attack", 0.0)),
        )
