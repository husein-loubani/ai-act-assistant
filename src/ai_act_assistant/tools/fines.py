"""
The highest possible fine, computed from Article 99 and Article 101.

The law gives an amount and a share of the worldwide turnover, and says whether the higher or
the lower of the two is the limit. That depends on the size of the company, and since the
amendment of July 2026 also on the infringement, which is easy to get wrong in the head.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ai_act_assistant.tools.result import Fact, ToolResult

Infringement = Literal[
    "prohibited_practice", "operator_duty", "wrong_information", "model_provider"
]
CompanySize = Literal["large", "smc", "sme", "not_a_company", "unknown"]


@dataclass(frozen=True)
class FineRule:
    name: str
    amount: int
    percent: int
    reference: str
    # The rules that make the lower of the two values the limit, by company size.
    lower_for: dict[str, str]


SMALL, MIDDLE = "art_99.6", "art_99.6a"
FINE_RULES: dict[str, FineRule] = {
    "prohibited_practice": FineRule(
        "a prohibited practice", 35_000_000, 7, "art_99.3", {"sme": SMALL}
    ),
    "operator_duty": FineRule(
        "a breach of the duties of providers, deployers and other operators, or of the "
        "transparency rules",
        15_000_000,
        3,
        "art_99.4",
        {"sme": SMALL, "smc": MIDDLE},
    ),
    "wrong_information": FineRule(
        "wrong information to an authority",
        7_500_000,
        1,
        "art_99.5",
        {"sme": SMALL, "smc": MIDDLE},
    ),
    "model_provider": FineRule(
        "an infringement by the provider of a general-purpose AI model",
        15_000_000,
        3,
        "art_101.1",
        {},
    ),
}
LOWER_VALUE = {
    SMALL: "The lower one is the limit of a fine under Article 99 for an SME or start-up.",
    MIDDLE: "The lower one is the limit of a fine under Article 99(4) or (5) for a small mid-cap.",
}
SIZE_NAMES = {"sme": "an SME or start-up", "smc": "a small mid-cap", "large": "a larger company"}
TURNOVER_QUESTION = "What was the worldwide annual turnover in the last financial year?"
SIZE_QUESTION = "Is the company an SME, a small mid-cap or larger?"


def _euros(amount: float) -> str:
    return f"EUR {amount:,.0f}"


@dataclass(frozen=True)
class _Ceiling:
    value: str
    why: str
    references: list[str]


def _ceiling(rule: FineRule, size: CompanySize, turnover: float | None) -> _Ceiling:
    special = rule.lower_for.get(size)
    references = [rule.reference]
    which = "lower" if special else "higher"
    if size == "not_a_company":
        why = "The share of the turnover applies to companies only."
        return _Ceiling(_euros(rule.amount), why, references)
    if turnover is None:
        value = f"{_euros(rule.amount)} or {rule.percent}% of worldwide annual turnover"
        return _Ceiling(value, f"The {which} of the two is the limit.", references)
    share = turnover * rule.percent / 100
    why = (
        f"{rule.percent}% of {_euros(turnover)} is {_euros(share)}; the fixed amount is "
        f"{_euros(rule.amount)}; the {which} of the two is the limit."
    )
    value = _euros((min if special else max)(rule.amount, share))
    return _Ceiling(value, why, references)


def calculate_fine(
    infringement: Infringement | None,
    company_size: CompanySize,
    annual_turnover_eur: float | None,
) -> ToolResult:
    """The ceiling for one infringement, or for each of them when none is named."""
    if annual_turnover_eur is not None and annual_turnover_eur < 0:
        raise ValueError("The turnover cannot be negative.")
    rules = [FINE_RULES[infringement]] if infringement else list(FINE_RULES.values())
    ceilings = [_ceiling(rule, company_size, annual_turnover_eur) for rule in rules]
    who = f" for {SIZE_NAMES[company_size]}" if company_size in SIZE_NAMES else ""
    if infringement:
        summary = f"For {rules[0].name}{who}. {ceilings[0].why}"
        labels = ["Ceiling"]
    else:
        summary = f"It depends on the infringement{who}."
        labels = [rule.name[0].upper() + rule.name[1:] for rule in rules]
    if infringement and rules[0].lower_for.get(company_size) == SMALL:
        summary += " For an SME the lower value is the limit of every fine under Article 99."
    facts = [
        Fact(label=label, value=ceiling.value, references=ceiling.references)
        for label, ceiling in zip(labels, ceilings, strict=True)
    ]
    # The amount and the rule for small companies stand in different paragraphs.
    lower = {rule.lower_for[company_size] for rule in rules if company_size in rule.lower_for}
    facts += [
        Fact(label="Which of the two values", value=LOWER_VALUE[reference], references=[reference])
        for reference in sorted(lower)
    ]
    questions = []
    if annual_turnover_eur is None and company_size != "not_a_company":
        questions.append(TURNOVER_QUESTION)
    if company_size == "unknown" and any(rule.lower_for for rule in rules):
        questions.append(SIZE_QUESTION)
        summary += " For an SME the lower one would be the limit."
    return ToolResult(
        title="Highest possible fine",
        summary=f"{summary} An authority sets the actual fine case by case.",
        facts=facts,
        questions=questions,
    )
