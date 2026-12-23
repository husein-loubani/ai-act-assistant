"""
A sample of the judge's verdicts, read again by an AI model of another company.

The reviewer does not see what the judge said. It is a language model and no person: nobody has
checked these verdicts by hand. Half of the sample is what the judge called missing or
contradicted. Those verdicts are few, and a plain random sample would hardly test them.
"""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import get_args

import pandas as pd
import yaml

from ai_act_assistant import config
from ai_act_assistant.evaluation.judge import FactVerdict
from ai_act_assistant.evaluation.report import agreement as compare

SHEET, KEY = "ai_review.yaml", "ai_review_judge.csv"
VERDICTS = get_args(FactVerdict.model_fields["verdict"].annotation)
INSTRUCTIONS = f"""\
# Verdicts by {config.AI_REVIEWER}. No person has checked them.
# Read the question and the answer, then say for the fact whether the answer makes it known.
# Write one of these behind `verdict`: {", ".join(VERDICTS)}.
---
"""


def draw(
    rows: Sequence[Mapping], count: int = config.AI_REVIEW_COUNT, seed: int = config.SEED
) -> list[dict]:
    """`count` single facts in random order, at most one stated fact per question."""
    order = random.Random(seed)
    found: dict[bool, list[dict]] = {True: [], False: []}
    for row in order.sample(list(rows), len(rows)):
        for fact, verdict in zip(row["facts"], row["verdicts"], strict=True):
            item = {
                "case": row["case"],
                "question": row["ask"],
                "answer": row["answer"],
                "fact": fact,
                "judge": verdict,
            }
            known = {(other["case"], other["fact"]) for other in found[False]}
            cases = {other["case"] for other in found[True]}
            is_stated = verdict == "stated"
            if row["case"] in cases if is_stated else (row["case"], fact) in known:
                continue
            found[is_stated].append(item)
    others = found[False][: count // 2]
    sample = [*others, *found[True][: count - len(others)]]
    order.shuffle(sample)
    return [{"number": number, **item} for number, item in enumerate(sample, start=1)]


def save(sample: Sequence[Mapping], folder: Path = config.EVALUATION_DIR) -> None:
    """The sheet for the reviewer, and beside it the verdicts of the judge."""
    sheet = [{k: v for k, v in item.items() if k != "judge"} | {"verdict": ""} for item in sample]
    text = yaml.safe_dump(sheet, sort_keys=False, allow_unicode=True, width=config.SHEET_WIDTH)
    (folder / SHEET).write_text(INSTRUCTIONS + text, encoding="utf-8")
    key = [{name: item[name] for name in ("number", "judge")} for item in sample]
    pd.DataFrame(key).to_csv(folder / KEY, index=False)


def load(folder: Path = config.EVALUATION_DIR) -> list[dict]:
    """The facts the reviewer has judged, with the verdict of the judge."""
    judge = pd.read_csv(folder / KEY).set_index("number")["judge"]
    items = []
    for item in yaml.safe_load((folder / SHEET).read_text(encoding="utf-8")):
        if not item["verdict"]:
            continue
        if item["verdict"] not in VERDICTS:
            raise ValueError(f"Number {item['number']}: {item['verdict']!r} is not a verdict.")
        items.append(item | {"judge": judge[item["number"]]})
    return items


def agreement(items: Sequence[Mapping]) -> dict:
    return {"reviewer": config.AI_REVIEWER} | compare(
        [item["verdict"] for item in items], [item["judge"] for item in items]
    )
