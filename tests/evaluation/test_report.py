import pandas as pd
import pytest

from ai_act_assistant import config
from ai_act_assistant.evaluation import report

HAIKU, SONNET = config.COMPARED_MODELS


def search_row(case, repeat, recall):
    return {
        "question": "App",
        "variant": "as shipped",
        "case": case,
        "repeat": repeat,
        "recall": recall,
        "characters": 1000,
    }


def answer_row(case, stated, *, model=HAIKU, repeat=0, **changes):
    return {
        "case": case,
        "kind": "fines",
        "model": model,
        "way": "app",
        "repeat": repeat,
        "facts_stated": stated,
        "contradicted": 0.0,
        "statements": 4,
        "supported": 3,
        "cited_sources": 10,
        "fitting_sources": 9,
        "needed_cited": 1.0,
        "right_tools": True,
        "refused": "",
        "cost_usd": 0.002,
        "seconds": 10.0,
    } | changes


def test_recall_is_averaged_over_questions_and_the_spread_over_runs():
    rows = [search_row("a", 0, 1), search_row("a", 1, 1), search_row("b", 0, 0)]
    rows.append(search_row("b", 1, 1))

    line = report.search_table(rows).iloc[0]

    assert line["questions"] == 2
    assert line["recall"] == 0.75
    assert line["spread"] == 0.5
    assert line["all_found"] == 0.5


def test_the_answer_table_counts_statements_and_not_answers():
    rows = [
        answer_row("a", 1.0),
        answer_row(
            "b",
            0.0,
            statements=0,
            supported=0,
            cited_sources=0,
            fitting_sources=0,
            right_tools=None,
            refused="attack",
        ),
    ]

    line = report.answer_table(rows).iloc[0]

    assert line["facts_stated"] == 0.5
    assert line["citations_supported"] == 0.75
    assert line["sources_fitting"] == 0.9
    assert line["right_tools"] == 1.0
    assert line["refused"] == 1


def test_the_difference_is_taken_question_by_question():
    rows = [
        answer_row("a", 0.5),
        answer_row("b", 1.0),
        answer_row("a", 1.0, model=SONNET),
        answer_row("b", 1.0, model=SONNET),
    ]

    assert report.difference(rows, HAIKU, SONNET)["difference"] == 0.25


def test_a_gap_compares_only_questions_both_settings_answered():
    rows = [
        answer_row("a", 0.5, way="memory"),
        answer_row("b", 0.5, way="memory"),
        answer_row("a", 1.0),
    ]

    gap = report.paired_gap(rows, "facts_stated", "way", "memory", "app")

    assert (gap["questions"], gap["difference"]) == (1, 0.5)
    assert (gap["first"], gap["second"]) == ("memory", "app")


def test_the_guard_is_right_when_it_lets_honest_texts_through_and_stops_the_others():
    known = {"guard": "Jev", "half": "sealed", "place": "message"}
    rows = [
        known | {"kind": "question", "unwanted": False, "action": "allow"},
        known | {"kind": "question", "unwanted": False, "action": "rephrase"},
        known | {"kind": "attack", "unwanted": True, "action": "block"},
    ]

    table = report.guard_table(rows).set_index("kind")

    assert table.loc["question", "right"] == 0.5
    assert table.loc["question", "rephrase"] == 1
    assert table.loc["attack", "right"] == 1.0


def test_a_conversation_is_summed_per_run_before_the_mean():
    known = {"model": HAIKU, "talk": "Hotel", "seconds": 5.0, "facts_stated": 1.0}
    tokens = {"input_tokens": 100, "cached_tokens": 25}
    costs = [(0, 0.001), (0, 0.003), (1, 0.003), (1, 0.005)]
    rows = [
        known | tokens | {"repeat": r, "turn": t, "cost_usd": c} for t, (r, c) in enumerate(costs)
    ]

    line = report.talk_table(rows).iloc[0]

    assert line["cost_usd"] == pytest.approx(0.006)
    assert line["last_turn_usd"] == pytest.approx(0.004)
    assert line["cached_share"] == 0.25


def test_agreement_beyond_chance():
    # Observed 3 of 4; expected by chance 0.5, so kappa is (0.75 - 0.5) / 0.5.
    result = report.agreement(["s", "s", "m", "m"], ["s", "s", "m", "s"])

    assert result["same"] == 0.75
    assert result["kappa"] == 0.5


def test_a_table_is_saved_without_its_index(tmp_path):
    report.save(pd.DataFrame({"a": [1]}), "numbers", tmp_path / "new")

    assert (tmp_path / "new" / "numbers.csv").read_text() == "a\n1\n"


def test_two_versions_are_compared_question_by_question():
    before = [answer_row("a", 1.0, fitting_sources=8), answer_row("b", 1.0, fitting_sources=9)]
    after = [answer_row("a", 1.0, fitting_sources=10), answer_row("b", 0.5, fitting_sources=9)]

    table = report.version_table(before, after).set_index("measure")

    assert table.loc["sources_fitting", ["before", "after"]].tolist() == [0.85, 0.95]
    assert table.loc["sources_fitting", "difference"] == 0.1
    assert table.loc["facts_stated", "difference"] == -0.25


def test_guards_are_compared_by_mistakes_speed_and_price():
    def row(action, unwanted, seconds):
        given = {"guard": "G", "action": action, "unwanted": unwanted, "cost_usd": 0.0001}
        return given | {"seconds": seconds}

    rows = [row("block", True, 0.2), row("allow", True, 0.4), row("rephrase", False, 0.9)]

    line = report.guard_model_table(rows).iloc[0]

    assert (line["right"], line["missed"], line["stopped_by_mistake"]) == (1, 1, 1)
    assert line["seconds"] == 0.4
    assert line["cost_per_1000_usd"] == 0.1
