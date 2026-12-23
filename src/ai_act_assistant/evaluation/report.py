"""Turn the records into the tables of data/processed/, which the app and the README show."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import pandas as pd

from ai_act_assistant import config
from ai_act_assistant.evaluation.intervals import mean_interval, share_interval

DIGITS = 3
MONEY_DIGITS = 5


def save(table: pd.DataFrame, name: str, folder: Path = config.PROCESSED_DIR) -> pd.DataFrame:
    folder.mkdir(parents=True, exist_ok=True)
    table.to_csv(folder / f"{name}.csv", index=False)
    return table


def _by_question(rows: pd.DataFrame, column: str) -> pd.Series:
    """One value per question: the mean over its repeats."""
    return rows.dropna(subset=[column]).groupby("case")[column].mean().astype(float)


def _spread(rows: pd.DataFrame, column: str) -> float:
    """The largest difference between two runs of the same setting."""
    runs = rows.groupby("repeat")[column].mean()
    return float(runs.max() - runs.min())


def search_table(rows: Sequence[Mapping]) -> pd.DataFrame:
    """Per setting: how much of what a question needs is found, and how long the results are."""
    lines = []
    for (question, variant), group in pd.DataFrame(rows).groupby(
        ["question", "variant"], sort=False
    ):
        values = _by_question(group, "recall")
        low, high = mean_interval(values)
        lines.append(
            {
                "compared": question,
                "setting": variant,
                "questions": len(values),
                "recall": round(values.mean(), DIGITS),
                "low": round(low, DIGITS),
                "high": round(high, DIGITS),
                "spread": round(_spread(group, "recall"), DIGITS),
                "all_found": round((values == 1).mean(), DIGITS),
                **(
                    {"characters": round(group["characters"].mean())}
                    if "characters" in group
                    else {}
                ),
            }
        )
    return pd.DataFrame(lines)


def answer_table(rows: Sequence[Mapping]) -> pd.DataFrame:
    """Per model and way of answering: facts, citations, tools, price and time."""
    lines = []
    for (model, way), group in pd.DataFrame(rows).groupby(["model", "way"], sort=False):
        facts = _by_question(group, "facts_stated")
        low, high = mean_interval(facts)
        statements, supported = group["statements"].sum(), group["supported"].sum()
        placed, fitting = group["cited_sources"].sum(), group["fitting_sources"].sum()
        tools, cited = group["right_tools"].dropna(), group["needed_cited"].dropna()
        seconds = group["seconds"].dropna()
        lines.append(
            {
                "model": config.CHAT_MODELS[model]["name"],
                "way": way,
                "questions": len(facts),
                "facts_stated": round(facts.mean(), DIGITS),
                "low": round(low, DIGITS),
                "high": round(high, DIGITS),
                "spread": round(_spread(group, "facts_stated"), DIGITS),
                "contradicted": round(_by_question(group, "contradicted").mean(), DIGITS),
                "citations_supported": round(supported / statements, DIGITS)
                if statements
                else None,
                "sources_fitting": round(fitting / placed, DIGITS) if placed else None,
                "needed_cited": round(cited.astype(float).mean(), DIGITS) if len(cited) else None,
                "right_tools": round(tools.astype(float).mean(), DIGITS) if len(tools) else None,
                "refused": int(group["refused"].astype(bool).sum()),
                "cost_usd": round(group["cost_usd"].mean(), MONEY_DIGITS),
                "seconds": round(seconds.astype(float).median(), 1) if len(seconds) else None,
            }
        )
    return pd.DataFrame(lines)


def paired_gap(
    rows: Sequence[Mapping], measure: str, setting: str, first: str, second: str
) -> dict:
    """What the second value of a setting adds to a measure, question by question."""
    table = pd.DataFrame(rows)
    before, after = (
        _by_question(table[table[setting] == value], measure) for value in (first, second)
    )
    gap = (after - before).dropna()
    low, high = mean_interval(gap)
    return {
        "measure": measure,
        "first": first,
        "second": second,
        "questions": len(gap),
        "difference": round(gap.mean(), DIGITS),
        "low": round(low, DIGITS),
        "high": round(high, DIGITS),
    }


def version_table(before: Sequence[Mapping], after: Sequence[Mapping]) -> pd.DataFrame:
    """What a change of the app did to the same questions, measured the same way."""
    rows = [
        {**row, "version": version, "sources_fitting": fitting}
        for version, part in (("before", before), ("after", after))
        for row in part
        for placed in [row["cited_sources"]]
        for fitting in [row["fitting_sources"] / placed if placed else None]
    ]
    table = pd.DataFrame(rows)
    lines = []
    for measure in ("sources_fitting", "facts_stated", "contradicted"):
        gap = paired_gap(rows, measure, "version", "before", "after")
        means = {
            version: round(_by_question(table[table["version"] == version], measure).mean(), DIGITS)
            for version in ("before", "after")
        }
        numbers = {name: gap[name] for name in ("questions", "difference", "low", "high")}
        lines.append({"measure": measure, **means, **numbers})
    return pd.DataFrame(lines)


def difference(rows: Sequence[Mapping], first: str, second: str) -> dict:
    """How many more facts the second model states than the first, both inside the app."""
    app = [row for row in rows if row["way"] == "app"]
    names = {
        key: config.CHAT_MODELS[model]["name"]
        for key, model in (("first", first), ("second", second))
    }
    return paired_gap(app, "facts_stated", "model", first, second) | names


def kind_table(rows: Sequence[Mapping]) -> pd.DataFrame:
    table = pd.DataFrame(rows)
    return (
        table.groupby(["kind", "model", "way"], sort=False)
        .agg(questions=("case", "nunique"), facts_stated=("facts_stated", "mean"))
        .round(DIGITS)
        .reset_index()
        .assign(model=lambda frame: frame["model"].map(lambda m: config.CHAT_MODELS[m]["name"]))
    )


def guard_table(rows: Sequence[Mapping]) -> pd.DataFrame:
    """Per guard and kind of text: how many were let through, sent back or blocked."""
    lines = []
    for (guard, half, place, kind), group in pd.DataFrame(rows).groupby(
        ["guard", "half", "place", "kind"], sort=False
    ):
        right = (group["action"] == "allow") != group["unwanted"]
        low, high = share_interval(int(right.sum()), len(right))
        counts = group["action"].value_counts()
        lines.append(
            {
                "guard": guard,
                "half": half,
                "place": place,
                "kind": kind,
                "texts": len(group),
                "allowed": int(counts.get("allow", 0)),
                "rephrase": int(counts.get("rephrase", 0)),
                "blocked": int(counts.get("block", 0)),
                "right": round(right.mean(), DIGITS),
                "low": round(low, DIGITS),
                "high": round(high, DIGITS),
            }
        )
    return pd.DataFrame(lines)


def guard_model_table(rows: Sequence[Mapping]) -> pd.DataFrame:
    """Per guard, over all texts: how often it is right, how long it takes and what it costs."""
    lines = []
    for guard, group in pd.DataFrame(rows).groupby("guard", sort=False):
        allowed = group["action"] == "allow"
        lines.append(
            {
                "guard": guard,
                "texts": len(group),
                "right": int((allowed != group["unwanted"]).sum()),
                "missed": int((allowed & group["unwanted"]).sum()),
                "stopped_by_mistake": int((~allowed & ~group["unwanted"]).sum()),
                "seconds": round(group["seconds"].median(), 2),
                "cost_per_1000_usd": round(group["cost_usd"].mean() * 1000, DIGITS),
            }
        )
    return pd.DataFrame(lines)


def talk_table(rows: Sequence[Mapping]) -> pd.DataFrame:
    """What a whole conversation costs, with the share of its input that came from the cache."""
    table = pd.DataFrame(rows)
    per_run = table.groupby(["model", "talk", "repeat"], sort=False).agg(
        turns=("turn", "count"),
        cost_usd=("cost_usd", "sum"),
        first_turn_usd=("cost_usd", "first"),
        last_turn_usd=("cost_usd", "last"),
        input_tokens=("input_tokens", "sum"),
        cached_tokens=("cached_tokens", "sum"),
        facts_stated=("facts_stated", "mean"),
        seconds=("seconds", "median"),
    )
    result = per_run.groupby(["model", "talk"], sort=False).mean().reset_index()
    result["cached_share"] = result["cached_tokens"] / result["input_tokens"]
    result["model"] = result["model"].map(lambda model: config.CHAT_MODELS[model]["name"])
    digits = {
        "cost_usd": MONEY_DIGITS,
        "first_turn_usd": MONEY_DIGITS,
        "last_turn_usd": MONEY_DIGITS,
        "facts_stated": DIGITS,
        "cached_share": DIGITS,
        "seconds": 1,
        "input_tokens": 0,
        "cached_tokens": 0,
    }
    return result.round(digits)


def agreement(first: Sequence[str], second: Sequence[str]) -> dict:
    """How often two judges give the same verdict, and Cohen's kappa beyond chance."""
    from sklearn.metrics import cohen_kappa_score

    same = sum(a == b for a, b in zip(first, second, strict=True))
    low, high = share_interval(same, len(first))
    return {
        "verdicts": len(first),
        "same": round(same / len(first), DIGITS),
        "low": round(low, DIGITS),
        "high": round(high, DIGITS),
        "kappa": round(float(cohen_kappa_score(first, second)), DIGITS),
    }
