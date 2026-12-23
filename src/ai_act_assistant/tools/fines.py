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
SIZE_NAMES = {"sme": "an SME or start-up", "smc": "a small mid-cap", "large": "a larger company"}
TURNOVER_QUESTION = "What was the worldwide annual turnover in the last financial year?"
SIZE_QUESTION = "Is the company an SME, a small mid-cap or larger?"


def _euros(amount: float) -> str:
    return f"EUR {amount:,.0f}"


def calculate_fine(
    infringement: Infringement, company_size: CompanySize, annual_turnover_eur: float | None
) -> ToolResult:
    if annual_turnover_eur is not None and annual_turnover_eur < 0:
        raise ValueError("The turnover cannot be negative.")
    rule = FINE_RULES[infringement]
    special = rule.lower_for.get(company_size)
    references = [rule.reference, *([special] if special else [])]
    which = "lower" if special else "higher"
    questions = []
    if company_size == "not_a_company":
        ceiling = _euros(rule.amount)
        why = "The share of the turnover applies to companies only."
    elif annual_turnover_eur is None:
        ceiling = f"{_euros(rule.amount)} or {rule.percent}% of worldwide annual turnover"
        why = f"The {which} of the two is the limit."
        questions.append(TURNOVER_QUESTION)
    else:
        share = annual_turnover_eur * rule.percent / 100
        ceiling = _euros((min if special else max)(rule.amount, share))
        why = (
            f"{rule.percent}% of {_euros(annual_turnover_eur)} is {_euros(share)}; the fixed "
            f"amount is {_euros(rule.amount)}; the {which} of the two is the limit."
        )
    if company_size == "unknown" and rule.lower_for:
        questions.append(SIZE_QUESTION)
        why += " For an SME the lower one would be the limit."
    who = f" for {SIZE_NAMES[company_size]}" if company_size in SIZE_NAMES else ""
    return ToolResult(
        title="Highest possible fine",
        summary=f"For {rule.name}{who}. {why} An authority sets the actual fine case by case.",
        facts=[Fact(label="Ceiling", value=ceiling, references=references)],
        questions=questions,
    )
