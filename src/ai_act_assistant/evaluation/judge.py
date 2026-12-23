"""
Two narrow questions to a judge model: does the answer state this fact, and does this source
support that sentence?

The judge sees the facts a person can check against the law, never a request for a grade from
1 to 10. Such grades reward length and confidence; "stated or not" leaves little to taste.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from typing import Literal

from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel, Field

from ai_act_assistant import config
from ai_act_assistant.evaluation.cache import ResultCache
from ai_act_assistant.texts import load_prompt, wrap_untrusted

# An answer says "already applies" or "in 344 days", which nobody can judge without the date.
RUN_OF_NUMBERS = re.compile(r"(?:\[\d+\])+")
ASKED_ON = f"The question was asked on {config.EVALUATION_DAY:%d %B %Y}."


class FactVerdict(BaseModel):
    number: int
    # Written before the verdict, so the verdict rests on words that are there.
    quote: str = Field(description="The words of the answer that come closest to the fact.")
    verdict: Literal["stated", "missing", "contradicted"]


class FactReport(BaseModel):
    facts: list[FactVerdict]


class CitedStatement(BaseModel):
    statement: str = Field(description="The statement in a few words.")
    sources: list[int]
    verdict: Literal["supported", "unsupported"]


class CitationVerdicts(BaseModel):
    statements: list[CitedStatement]


class SourceVerdict(BaseModel):
    number: int
    verdict: Literal["supports", "unrelated"]


class SourceVerdicts(BaseModel):
    checks: list[SourceVerdict]


def _ask(judge: BaseChatModel, schema: type[BaseModel], prompt: str, text: str) -> BaseModel:
    model = judge.with_structured_output(schema, method="json_schema")
    return model.invoke([("system", prompt), ("human", text)])


def _majority(verdicts: Sequence[str]) -> str:
    verdict, votes = Counter(verdicts).most_common(1)[0]
    # Without a majority the judge could not tell, so the fact does not count as stated.
    return verdict if votes > len(verdicts) / 2 else "missing"


def judge_facts(
    ask: str,
    answer: str,
    facts: Sequence[str],
    judge: BaseChatModel,
    judge_id: str,
    cache: ResultCache,
) -> list[str]:
    """One verdict per fact, in the order of the facts: the majority of several readings."""
    if not facts:
        return []

    def run() -> list[str]:
        numbered = "\n".join(f"{number}. {fact}" for number, fact in enumerate(facts, start=1))
        text = "\n\n".join(
            [
                ASKED_ON,
                wrap_untrusted("question", ask),
                wrap_untrusted("answer", answer),
                f"Facts:\n{numbered}",
            ]
        )
        votes = []
        for _ in range(config.JUDGE_VOTES):
            report = _ask(judge, FactReport, load_prompt("evaluate_facts"), text)
            verdicts = {item.number: item.verdict for item in report.facts}
            if set(verdicts) != set(range(1, len(facts) + 1)):
                raise RuntimeError("The judge skipped a fact.")
            votes.append([verdicts[number] for number in sorted(verdicts)])
        return [_majority(of_one_fact) for of_one_fact in zip(*votes, strict=True)]

    inputs = {"ask": ask, "answer": answer, "facts": list(facts), "judge": judge_id}
    inputs["effort"] = config.JUDGE_EFFORT
    return cache.get_or_run("facts", __name__, inputs, run)


def cited_passages(answer: str) -> list[tuple[str, int]]:
    """Every source number with the text it stands behind.

    That is the text since the numbers before it on the same line, because a number at the end
    of two sentences often covers both.
    """
    pairs: list[tuple[str, int]] = []
    for line in answer.splitlines():
        start, passage = 0, ""
        for run in RUN_OF_NUMBERS.finditer(line):
            passage = line[start : run.start()].strip(" .,;-*") or passage
            pairs += [(passage, int(number)) for number in re.findall(r"\d+", run[0])]
            start = run.end()
    return pairs


def _shown(sources: Sequence[dict]) -> str:
    return "\n\n".join(f"[{s['number']}] {s['label']} ({s['about']})\n{s['text']}" for s in sources)


def _results(calculated: Sequence[str]) -> str:
    return "Results of calculations:\n" + ("\n\n".join(calculated) or "None.")


def _identity(sources: Sequence[dict]) -> list[list]:
    return [[source["number"], source["about"], source["text"]] for source in sources]


def judge_sources(
    answer: str,
    sources: Sequence[dict],
    judge: BaseChatModel,
    judge_id: str,
    cache: ResultCache,
    calculated: Sequence[str] = (),
) -> list[dict]:
    """A verdict for every single source, so a wrong one next to a right one is noticed."""
    labels = {source["number"]: source["label"] for source in sources}
    pairs = [(passage, number) for passage, number in cited_passages(answer) if number in labels]
    if not pairs:
        return []

    def run() -> list[dict]:
        checks = "\n".join(
            f"{index}. Source [{number}] behind: {passage}"
            for index, (passage, number) in enumerate(pairs, start=1)
        )
        text = "\n\n".join(
            [
                ASKED_ON,
                wrap_untrusted("answer", answer),
                wrap_untrusted("sources", _shown(sources)),
                _results(calculated),
                f"Checks:\n{checks}",
            ]
        )
        report = _ask(judge, SourceVerdicts, load_prompt("evaluate_sources"), text)
        verdicts = {item.number: item.verdict for item in report.checks}
        if set(verdicts) != set(range(1, len(pairs) + 1)):
            raise RuntimeError("The judge skipped a source.")
        return [
            {"passage": passage, "label": labels[number], "verdict": verdicts[index]}
            for index, (passage, number) in enumerate(pairs, start=1)
        ]

    inputs = {"answer": answer, "sources": _identity(sources), "judge": judge_id}
    inputs["calculated"] = list(calculated)
    inputs["effort"] = config.JUDGE_EFFORT
    return cache.get_or_run("sources", __name__, inputs, run)


def judge_citations(
    answer: str,
    sources: Sequence[dict],
    judge: BaseChatModel,
    judge_id: str,
    cache: ResultCache,
    calculated: Sequence[str] = (),
) -> list[dict]:
    """Every cited statement with a verdict on whether its sources say it.

    `calculated` holds the results of the tools, which the answer rests on as well.
    """
    if not sources:
        return []

    def run() -> list[dict]:
        text = "\n\n".join(
            [
                ASKED_ON,
                wrap_untrusted("answer", answer),
                wrap_untrusted("sources", _shown(sources)),
                _results(calculated),
            ]
        )
        report = _ask(judge, CitationVerdicts, load_prompt("evaluate_citations"), text)
        return [item.model_dump() for item in report.statements]

    inputs = {"answer": answer, "sources": _identity(sources), "judge": judge_id}
    inputs["calculated"] = list(calculated)
    inputs["effort"] = config.JUDGE_EFFORT
    return cache.get_or_run("citations", __name__, inputs, run)
