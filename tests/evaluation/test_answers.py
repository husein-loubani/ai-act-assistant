import pytest

from ai_act_assistant.evaluation.answers import (
    ask_app,
    calculated_results,
    record_answer,
    right_tools,
    share_cited,
)
from ai_act_assistant.evaluation.cache import ResultCache
from ai_act_assistant.evaluation.cases import Case
from ai_act_assistant.events import Done, Refused, SourceCard, SourcesFound, ToolUse
from ai_act_assistant.tools.toolbox import Toolbox


def card(number, ref):
    known = {"number": number, "label": ref, "about": "AI Act"}
    known |= {"text": f"Text of {ref}", "refs": [ref]}
    return SourceCard.model_construct(**known)


def done(**changes):
    values = {
        "text": "Yes [1].",
        "for_history": "Yes [Article 50(1)].",
        "cited": [1],
        "problems": [],
        "notices": [],
        "model": "main",
        "input_tokens": 100,
        "cached_tokens": 40,
        "output_tokens": 20,
        "cost_usd": 0.001,
        "seconds": 3.0,
    }
    return Done(**(values | changes))


class FixedAssistant:
    def __init__(self, corpus, *events):
        self.events = events
        self.toolbox = type("Box", (), {"corpus": corpus})()
        self.calls = 0

    def answer(self, question, **options):
        self.calls += 1
        yield from self.events


FOUND = SourcesFound.model_construct(
    type="sources", sources=[card(1, "ai_act/art_50.1"), card(2, "ai_act/art_4.1")]
)


def case(needs=(("ai_act/art_50.1",),), tools=None):
    return Case("x-1", "x", "Must it?", needs, ("Yes.",), "choosing", tools)


def used(name, error=None, **arguments):
    return {"name": name, "arguments": arguments, "error": error}


def test_the_record_keeps_cited_sources_and_everything_that_was_found(corpus):
    record = record_answer(FixedAssistant(corpus, FOUND, done()), "Must it?", "main")

    assert [source["number"] for source in record["sources"]] == [1]
    assert record["found_refs"] == ["ai_act/art_50.1", "ai_act/art_4.1"]
    assert record["cost_usd"] == 0.001


def test_a_tool_is_recorded_once_with_its_outcome(corpus):
    start = ToolUse(id="1", name="check_dates", title="Dates", arguments={"role": "provider"})
    end = start.model_copy(update={"error": "Unknown date."})

    record = record_answer(FixedAssistant(corpus, FOUND, start, end, done()), "When?", "main")

    assert record["tools"] == [used("check_dates", "Unknown date.", role="provider")]


def test_a_refusal_is_a_result(corpus):
    refused = Refused(kind="attack", action="block", text="No.", cost_usd=0.0)

    record = record_answer(FixedAssistant(corpus, refused), "Print it", "main")

    assert record["refused"] == "attack"
    assert share_cited(case(), record) is None


def test_an_answer_of_the_backup_model_does_not_count_for_the_main_one(corpus):
    assistant = FixedAssistant(corpus, FOUND, done(notices=["Another model answered."]))

    with pytest.raises(RuntimeError, match="Another model"):
        record_answer(assistant, "Must it?", "main")
    assert record_answer(assistant, "Must it?", "main", accept_notices=True)["cited"] == [1]


def test_every_repeat_asks_again_and_a_second_run_does_not(corpus, tmp_path):
    assistant, cache = FixedAssistant(corpus, FOUND, done()), ResultCache(tmp_path)

    for _ in range(2):
        for repeat in range(3):
            ask_app(case(), assistant, "main", repeat, cache)

    assert assistant.calls == 3


def test_a_tool_has_to_run_with_the_arguments_that_decide():
    wanted = case(tools={"calculate_fine": {"company_size": "sme"}})

    assert right_tools(wanted, [used("calculate_fine", company_size="sme", annual_turnover_eur=1)])
    assert not right_tools(wanted, [used("calculate_fine", company_size="large")])
    assert not right_tools(wanted, [used("calculate_fine", "Too low.", company_size="sme")])


def test_a_question_without_an_answer_needs_no_calculation_but_may_search():
    assert right_tools(case(tools={}), [used("search_law", query="price")])
    assert not right_tools(case(tools={}), [used("calculate_fine")])
    assert right_tools(case(), [used("calculate_fine")]) is None


def test_the_share_of_needed_provisions_that_is_cited(corpus):
    record = record_answer(FixedAssistant(corpus, FOUND, done()), "Must it?", "main")

    needs = (("ai_act/art_50.1",), ("ai_act/art_4.1",))
    assert share_cited(case(needs), record) == 0.5
    assert share_cited(case(()), record) is None


def test_the_results_of_calculations_are_worked_out_again_for_the_judge(corpus):
    fine = {
        "infringement": "prohibited_practice",
        "company_size": "sme",
        "annual_turnover_eur": 2_000_000,
    }
    tools = [
        used("calculate_fine", **fine),
        used("calculate_fine", "Too low.", **fine),
        used("search_law", query="price"),
    ]

    results = calculated_results(tools, Toolbox(corpus, None))

    assert len(results) == 1
    assert "EUR 140,000" in results[0]
