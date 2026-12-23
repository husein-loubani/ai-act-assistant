"""
Sort the answers that went wrong by cause, with the causes of the page of kept answers.

This is the first pass of the error analysis, made from verdicts that exist already. It shows
where to read. What exactly went wrong in an answer still takes a reader.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import pandas as pd

from ai_act_assistant import config
from ai_act_assistant.evaluation.report import DIGITS


def causes_of(row: Mapping) -> list[str]:
    """The causes of one answer; an answer without a mistake has none."""
    causes = []
    if row["refused"]:
        causes.append("misread")
    if "missing" in row["verdicts"]:
        found = row["needed_found"]
        causes.append("search" if pd.notna(found) and found < 1 else "left_out")
    if "contradicted" in row["verdicts"]:
        causes.append("wrong")
    if row["unsupported"] or row["misplaced"]:
        causes.append("source")
    return causes


def failure_table(rows: Sequence[Mapping]) -> pd.DataFrame:
    """The answers of the shipped model per cause, the most common first."""
    answers = [row for row in rows if row["way"] == "app" and row["model"] == config.ANSWER_MODEL]
    found = [(cause, row["case"]) for row in answers for cause in causes_of(row)]
    lines = []
    for cause, name in config.KEPT_CAUSES.items():
        cases = [case for other, case in found if other == cause]
        if cases:
            lines.append(
                {
                    "cause": name,
                    "answers": len(cases),
                    "share": round(len(cases) / len(answers), DIGITS),
                    "questions": " ".join(sorted(set(cases))),
                }
            )
    return pd.DataFrame(lines).sort_values("answers", ascending=False, ignore_index=True)
