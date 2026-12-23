"""From when a provision applies, seen from today, with the rules for what is already in use."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from ai_act_assistant import config
from ai_act_assistant.corpus import Corpus
from ai_act_assistant.corpus.names import provision_name
from ai_act_assistant.corpus.passages import covers
from ai_act_assistant.corpus.timeline import (
    HIGH_RISK,
    WAITS,
    Milestone,
    application,
    format_date,
    waits_for_high_risk,
)
from ai_act_assistant.tools.result import Fact, ToolResult

WITH_ITS_ARTICLE = "applies together with the article that uses it"
# These two annexes say which systems are high-risk, so they matter from the day those rules
# start.
ANNEX_DATES = {"anx_III": HIGH_RISK[:1], "anx_I": HIGH_RISK[1:]}


@dataclass(frozen=True)
class Transition:
    label: str
    rule: str
    reference: str
    # The provisions the rule changes, by key or by chapter.
    keys: tuple[str, ...] = ()
    chapter: str = ""


TRANSITIONS = (
    Transition(
        "Generative systems on the market before 2 August 2026",
        "providers comply with Article 50(2) by 2 December 2026",
        "art_111.4",
        keys=("art_50.2",),
    ),
    Transition(
        "General-purpose models on the market before 2 August 2025",
        "providers comply by 2 August 2027",
        "art_111.3",
        chapter="Chapter V:",
    ),
    Transition(
        "High-risk systems already in use on the start date",
        "covered only after a significant change of their design; systems for public authorities "
        "comply by 2 August 2030",
        "art_111.2",
        chapter="Chapter III:",
    ),
)


def describe(milestone: Milestone, today: date) -> str:
    if milestone.day <= today:
        return f"applies since {milestone}"
    return f"applies from {milestone}, in {(milestone.day - today).days} days"


def _transitions(reference: str, division: tuple[str, ...]) -> list[Transition]:
    chapter = division[0] if division else ""
    return [
        rule
        for rule in TRANSITIONS
        if any(covers(key, reference) for key in rule.keys)
        or (rule.chapter and chapter.startswith(rule.chapter))
    ]


def check_dates(references: Sequence[str], corpus: Corpus, *, today: date) -> ToolResult:
    facts: list[Fact] = []
    unknown = []
    own_article = False
    transitions: dict[str, Transition] = {}
    for reference in dict.fromkeys(references):
        whole = reference.partition(".")[0]
        if whole == config.TIMELINE_ARTICLE:
            own_article = True
            continue
        if not corpus.has(reference):
            unknown.append(reference)
            continue
        division = corpus.provision(config.LAW, whole).division
        milestones = ANNEX_DATES.get(whole) or application(reference, division)
        value = "; ".join(describe(item, today) for item in milestones) or WITH_ITS_ARTICLE
        if waits_for_high_risk(reference):
            value = WAITS
        name = provision_name(reference)
        # Article 113 stands behind every date, or the model cites the provision alone for it.
        sources = [reference, config.TIMELINE_ARTICLE]
        facts.append(Fact(label=name, value=value, references=sources))
        transitions |= {rule.label: rule for rule in _transitions(reference, division)}
    facts += [
        Fact(label=rule.label, value=rule.rule, references=[rule.reference])
        for rule in transitions.values()
    ]
    summary = f"Seen from {format_date(today)}, under Article 113 as amended in July 2026."
    if own_article:
        summary += " Article 113 sets the dates; ask for the provisions whose start matters."
    if unknown:
        summary += f" The AI Act has no provision {', '.join(unknown)}."
    return ToolResult(title="Dates of application", summary=summary, facts=facts)
