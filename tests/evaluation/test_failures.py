from ai_act_assistant import config
from ai_act_assistant.evaluation.failures import causes_of, failure_table

GOOD = {
    "case": "a-1",
    "way": "app",
    "model": config.ANSWER_MODEL,
    "verdicts": ["stated"],
    "needed_found": 1.0,
    "unsupported": [],
    "misplaced": [],
    "refused": False,
}


def row(**changes):
    return GOOD | changes


def test_a_right_answer_has_no_cause():
    assert causes_of(GOOD) == []
    assert causes_of(row(needed_found=0.5)) == []


def test_a_missing_fact_is_blamed_on_the_search_only_when_the_search_missed_something():
    assert causes_of(row(verdicts=["missing"], needed_found=0.5)) == ["search"]
    assert causes_of(row(verdicts=["missing"])) == ["left_out"]
    # A question without an answer in the law needs no provision.
    assert causes_of(row(verdicts=["missing"], needed_found=None)) == ["left_out"]
    assert causes_of(row(verdicts=["missing"], needed_found=float("nan"))) == ["left_out"]


def test_one_answer_can_fail_in_several_ways():
    found = causes_of(row(verdicts=["contradicted"], unsupported=["x"], refused=True))

    assert found == ["misread", "wrong", "source"]


def test_the_table_counts_answers_and_puts_the_most_common_cause_first():
    rows = [
        GOOD,
        row(case="b-1", misplaced=[{}]),
        row(case="b-1", unsupported=["x"], misplaced=[{}]),
        row(case="c-1", verdicts=["contradicted"]),
        row(way="memory", verdicts=["contradicted"]),
        row(model="other", verdicts=["contradicted"]),
    ]

    table = failure_table(rows)

    assert table["cause"].tolist() == ["The source does not say it.", "A statement is wrong."]
    assert table["answers"].tolist() == [2, 1]
    assert table["share"].tolist() == [0.5, 0.25]
    assert table["questions"].tolist() == ["b-1", "c-1"]
