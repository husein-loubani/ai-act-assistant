from ai_act_assistant.events import Done, Refused
from ai_act_assistant.monitor import TurnLog


def done(**changes) -> Done:
    values = {
        "text": "A secret answer [1].",
        "for_history": "",
        "cited": [1],
        "problems": [],
        "notices": [],
        "model": "m",
        "input_tokens": 100,
        "cached_tokens": 40,
        "output_tokens": 10,
        "cost_usd": 0.002,
        "seconds": 4.0,
    }
    return Done(**{**values, **changes})


def test_the_log_holds_measurements_and_no_text(tmp_path):
    log = TurnLog(tmp_path / "turns.jsonl")

    log.answered("t1", done(), tools=["check_dates"])

    content = (tmp_path / "turns.jsonl").read_text()
    assert "secret" not in content
    assert "check_dates" in content


def test_the_summary_counts_outcomes_times_and_costs(tmp_path):
    log = TurnLog(tmp_path / "turns.jsonl")
    log.answered("t1", done(seconds=2.0), tools=["check_dates", "check_dates"])
    log.answered("t2", done(seconds=6.0, problems=["x"], cost_usd=0.004), tools=[])
    log.refused("t3", Refused(kind="attack", action="block", text="no", cost_usd=0.0))
    log.failed("t4")
    log.feedback("t1", helpful=True)
    log.feedback("t2", helpful=True)
    log.feedback("t2", helpful=False)

    summary = log.summary()

    assert summary["answered"] == 2
    assert (summary["refused"], summary["failed"]) == (1, 1)
    assert summary["median_seconds"] == 4.0
    assert summary["cost_per_answer_usd"] == 0.003
    assert summary["with_problems"] == 1
    assert summary["tools"] == {"check_dates": 2}
    # The last vote on an answer counts.
    assert (summary["helpful"], summary["not_helpful"]) == (1, 1)


def test_an_empty_log_has_a_summary_too(tmp_path):
    summary = TurnLog(tmp_path / "none.jsonl").summary()

    assert summary["answered"] == 0
    assert summary["median_seconds"] is None
