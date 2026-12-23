"""
Let GEPA look for better instructions on how to word the searches.

GEPA (Agrawal et al., 2025) searches over prompts. It tries the present instructions on a few
questions, shows a stronger model which provisions the searches missed and what those say, and
asks it for better instructions. New ones that beat their parent on these questions are scored
on other questions, and the search goes on from every prompt that is the best on at least one
of them, so a prompt that alone solves a hard question stays a starting point.

The task model is the small one the app uses, the writer a stronger one. The score is the
recall of the whole search as shipped, which needs no judge. Only the wording changes: what is
data and what is an instruction stays fixed. The sealed questions are asked once, at the end,
with the present prompt and the one that was found.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

import gepa
import pandas as pd
from gepa.core.adapter import EvaluationBatch

from ai_act_assistant import config
from ai_act_assistant.evaluation import retrieval
from ai_act_assistant.evaluation.cache import ResultCache
from ai_act_assistant.evaluation.cases import Case
from ai_act_assistant.ledger import SpendLedger
from ai_act_assistant.query import Translator
from ai_act_assistant.search.searcher import Searcher
from ai_act_assistant.texts import load_prompt

COMPONENT = "guidance"
ALL_FOUND = "Every provision that was needed is among the results."
LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class Attempt:
    case: Case
    searches: tuple[str, ...]
    found: tuple[str, ...]
    refs: tuple[str, ...]
    recall: float


def divide(cases: Sequence[Case]) -> tuple[list[Case], list[Case]]:
    """Open questions with provisions to find: every other one to learn from, the rest to choose."""
    usable = [case for case in cases if case.half == config.CHOOSING and case.needs]
    return usable[::2], usable[1::2]


class SearchAdapter:
    """Runs a prompt through the search of the app and tells GEPA what came of it."""

    propose_new_texts = None

    def __init__(
        self,
        searcher: Searcher,
        build_translator: Callable[[str], Translator],
        cache: ResultCache,
        workers: int = config.EVALUATION_WORKERS,
    ) -> None:
        self.searcher = searcher
        self.build_translator = build_translator
        self.cache = cache
        self.workers = workers

    def _attempt(self, case: Case, translator: Translator, guidance: str, repeat: int) -> Attempt:
        def run() -> dict:
            found = translator.translate(case.ask)
            if found.notice:
                raise RuntimeError(found.notice)
            result = self.searcher.search(found.to_request(case.ask))
            if result.notice:
                raise RuntimeError(result.notice)
            passages = [hit.passage for hit in result.hits]
            return {
                "searches": list(dict.fromkeys([found.question, *found.variants])),
                "found": [passage.label for passage in passages],
                "refs": [ref for passage in passages for ref in passage.refs],
                "recall": retrieval.recall(case, passages),
            }

        inputs = {
            "ask": case.ask,
            "needs": case.needs,
            "guidance": guidance,
            "repeat": repeat,
            "corpus": self.searcher.corpus.version,
        }
        row = self.cache.get_or_run("prompt_search", __name__, inputs, run)
        return Attempt(
            case, tuple(row["searches"]), tuple(row["found"]), tuple(row["refs"]), row["recall"]
        )

    def attempts(self, cases: Sequence[Case], guidance: str, repeat: int = 0) -> list[Attempt]:
        translator = self.build_translator(guidance)
        with ThreadPoolExecutor(self.workers) as pool:
            return list(
                pool.map(lambda case: self._attempt(case, translator, guidance, repeat), cases)
            )

    def evaluate(
        self, batch: list[Case], candidate: dict[str, str], capture_traces: bool = False
    ) -> EvaluationBatch:
        attempts = self.attempts(batch, candidate[COMPONENT])
        return EvaluationBatch(
            outputs=[attempt.searches for attempt in attempts],
            scores=[attempt.recall for attempt in attempts],
            trajectories=attempts if capture_traces else None,
        )

    def feedback(self, attempt: Attempt) -> str:
        missing = [n for n in attempt.case.needs if not retrieval.is_found(n, attempt.refs)]
        if not missing:
            return ALL_FOUND
        passages = self.searcher.corpus.passages
        texts = [
            next(item.content for item in passages if retrieval.is_found(need, item.refs))
            for need in missing
        ]
        quotes = [text[: config.PROMPT_QUOTE_CHARS] for text in texts]
        return "\n".join(f"Needed and not found: {quote}" for quote in quotes)

    def make_reflective_dataset(
        self, candidate: dict[str, str], eval_batch: EvaluationBatch, components: list[str]
    ) -> dict[str, list[dict[str, str]]]:
        records = [
            {
                "Question": attempt.case.ask,
                "Searches written": "\n".join(attempt.searches[1:]),
                "Found": ", ".join(dict.fromkeys(attempt.found)),
                "Feedback": self.feedback(attempt),
            }
            for attempt in eval_batch.trajectories or []
        ]
        return dict.fromkeys(components, records)


class SpendingStop:
    """Ends the search when one of the two accounts has paid its share."""

    def __init__(
        self, ledger: SpendLedger, limits: Mapping[bool, float] = config.PROMPT_SEARCH_LIMITS
    ) -> None:
        self.ledger = ledger
        self.ends = {byok: ledger.spent(byok=byok) + limit for byok, limit in limits.items()}

    def __call__(self, state: Any) -> bool:
        return any(self.ledger.spent(byok=byok) >= end for byok, end in self.ends.items())


def writer(model: Any, cache: ResultCache) -> Callable[[str], str]:
    """The stronger model that writes the next instructions, as GEPA calls it."""

    def write(prompt: str) -> str:
        return cache.get_or_run(
            "prompt_writer", __name__, {"prompt": prompt}, lambda: model.invoke(prompt).text
        )

    return write


class _Log:
    def log(self, message: str) -> None:
        LOG.info(message)


def search(
    cases: Sequence[Case],
    adapter: SearchAdapter,
    write: Callable[[str], str],
    *,
    seed: str,
    stop: Callable[[Any], bool],
) -> Any:
    """The GEPA run. Everything is cached, so a second run repeats it without a call."""
    learn, choose = divide(cases)
    return gepa.optimize(
        seed_candidate={COMPONENT: seed},
        trainset=learn,
        valset=choose,
        adapter=adapter,
        reflection_lm=write,
        reflection_prompt_template=load_prompt("improve_guidance"),
        reflection_minibatch_size=config.PROMPT_SEARCH_BATCH,
        max_metric_calls=config.PROMPT_SEARCH_QUESTIONS,
        stop_callbacks=[stop],
        logger=_Log(),
        seed=config.SEED,
    )


def candidates_table(result: Any) -> pd.DataFrame:
    """Every prompt that was scored on the questions for choosing."""
    return pd.DataFrame(
        {
            "prompt": range(len(result.candidates)),
            "parent": [parents[0] if parents else None for parents in result.parents],
            "characters": [len(candidate[COMPONENT]) for candidate in result.candidates],
            "recall": [round(score, 3) for score in result.val_aggregate_scores],
            "chosen": [index == result.best_idx for index in range(len(result.candidates))],
        }
    )


def compare(
    cases: Sequence[Case], adapter: SearchAdapter, prompts: Mapping[str, str]
) -> list[dict]:
    """One row per prompt, question and repeat."""
    return [
        {
            "question": "Prompt",
            "variant": name,
            "case": attempt.case.id,
            "repeat": repeat,
            "recall": attempt.recall,
            "searches": attempt.searches,
            "found": attempt.found,
        }
        for name, guidance in prompts.items()
        for repeat in range(config.EVALUATION_REPEATS)
        for attempt in adapter.attempts(cases, guidance, repeat)
    ]
