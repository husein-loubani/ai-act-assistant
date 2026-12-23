"""
From when each provision applies, as Article 113 sets it after the amendment of July 2026.

The dates are written here as a table instead of being read by a model, because an answer
about a deadline must not depend on one. `check_timeline` compares the table with the text of
Article 113 whenever the law is loaded, so a new amendment cannot leave it silently wrong.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Milestone:
    day: date
    # Which systems or rules the date is for, when a provision has more than one.
    scope: str = ""

    def __str__(self) -> str:
        return format_date(self.day) + (f" ({self.scope})" if self.scope else "")


def format_date(day: date) -> str:
    return f"{day.day} {day:%B %Y}"


GENERAL = Milestone(date(2026, 8, 2))
FIRST_CHAPTERS = Milestone(date(2025, 2, 2))
NEW_PROHIBITIONS = Milestone(date(2026, 12, 2))
MODELS_AND_PENALTIES = Milestone(date(2025, 8, 2))
OTHER_LAWS = Milestone(date(2026, 7, 27))
HIGH_RISK = (
    Milestone(date(2027, 12, 2), "systems of Annex III"),
    Milestone(date(2028, 8, 2), "products of Annex I"),
)

# The first rule that matches a reference or its chapter and section decides.
_BY_REFERENCE = (
    (re.compile(r"art_5\.(1\.(ba|bb)|1a|1b)(\.|$)"), (NEW_PROHIBITIONS,)),
    (re.compile(r"art_6\.5(\.|$)"), (GENERAL,)),
    (re.compile(r"art_78(\.|$)"), (MODELS_AND_PENALTIES,)),
    (re.compile(r"art_101(\.|$)"), (GENERAL,)),
    (re.compile(r"art_(10[2-9]|110)(\.|$)"), (OTHER_LAWS,)),
)
_BY_DIVISION = (
    (re.compile(r"Chapter (I|II):"), (FIRST_CHAPTERS,)),
    (re.compile(r"Chapter III:.* > Section [123]:"), HIGH_RISK),
    (re.compile(r"Chapter III:.* > Section 4:"), (MODELS_AND_PENALTIES,)),
    (re.compile(r"Chapter (V|VII|XII):"), (MODELS_AND_PENALTIES,)),
)


def application(ref: str, division: tuple[str, ...]) -> tuple[Milestone, ...]:
    """The dates for a reference such as "art_5.1.ba"; an annex has none of its own."""
    if not ref.startswith("art_"):
        return ()
    for pattern, milestones in _BY_REFERENCE:
        if pattern.match(ref):
            return milestones
    path = " > ".join(division)
    for pattern, milestones in _BY_DIVISION:
        if pattern.match(path):
            return milestones
    return (GENERAL,)


def check_timeline(article_113: str) -> list[str]:
    """Dates of the table that the text of Article 113 no longer names."""
    known = {
        GENERAL,
        FIRST_CHAPTERS,
        NEW_PROHIBITIONS,
        MODELS_AND_PENALTIES,
        OTHER_LAWS,
        *HIGH_RISK,
    }
    days = sorted({milestone.day for milestone in known})
    return [format_date(day) for day in days if format_date(day) not in article_113]
