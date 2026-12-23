import pytest

from ai_act_assistant.evaluation.ai_review import agreement, draw, load, save


def row(case, *verdicts):
    return {
        "case": case,
        "ask": f"Question {case}?",
        "answer": f"Answer {case}.",
        "facts": [f"Fact {number}." for number, _ in enumerate(verdicts)],
        "verdicts": list(verdicts),
    }


ROWS = [row(str(number), "stated", "stated") for number in range(20)]
ROWS += [row("bad", "missing", "contradicted")]


def test_half_of_the_sample_is_what_the_judge_did_not_find():
    sample = draw(ROWS, 4)

    assert sorted(item["judge"] for item in sample) == [
        "contradicted",
        "missing",
        "stated",
        "stated",
    ]


def test_a_sample_is_repeatable_and_has_no_question_twice_among_the_stated():
    sample = draw(ROWS, 12)

    assert draw(ROWS, 12) == sample
    stated = [item["case"] for item in sample if item["judge"] == "stated"]
    assert len(stated) == len(set(stated)) == 10


def test_the_reviewer_does_not_see_what_the_judge_said(tmp_path):
    save(draw(ROWS, 4), tmp_path)

    sheet = (tmp_path / "ai_review.yaml").read_text()

    assert "judge" not in sheet
    assert "No person has checked them" in sheet
    assert "contradicted" not in sheet.split("---")[-1]


def test_the_agreement_counts_only_checked_facts(tmp_path):
    save(draw(ROWS, 4), tmp_path)
    path = tmp_path / "ai_review.yaml"
    assert load(tmp_path) == []

    path.write_text(path.read_text().replace("verdict: ''", "verdict: stated"))
    result = agreement(load(tmp_path))

    assert result["verdicts"] == 4
    assert result["same"] == 0.5
    assert "Gemini" in result["reviewer"]


def test_a_typing_error_is_named(tmp_path):
    save(draw(ROWS, 4), tmp_path)
    path = tmp_path / "ai_review.yaml"
    path.write_text(path.read_text().replace("verdict: ''", "verdict: statd", 1))

    with pytest.raises(ValueError, match="statd"):
        load(tmp_path)
