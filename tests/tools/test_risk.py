import pytest
from pydantic import ValidationError

from ai_act_assistant.tools.risk import SystemFacts, classify_system

NOTHING = {
    "prohibited_practice": "none",
    "annex_iii_use": "none",
    "annex_i_section": "none",
    "talks_to_people": False,
    "generates_content": False,
    "makes_deep_fakes": False,
    "senses_emotions_or_categories": False,
    "general_purpose_model": False,
}


def classify(**facts):
    return classify_system(SystemFacts(**{**NOTHING, **facts}))


def classes(result) -> list[str]:
    return [fact.label for fact in result.facts]


def test_a_system_no_rule_names_is_minimal_risk():
    result = classify()

    assert classes(result) == ["Minimal risk"]
    assert result.references == ["art_4.1"]


def test_a_prohibited_practice_decides_alone():
    result = classify(prohibited_practice="emotions_at_work_or_school", annex_iii_use="4b")

    assert classes(result) == ["Prohibited"]
    assert result.references == ["art_5.1.f"]


def test_recruitment_software_is_high_risk():
    result = classify(annex_iii_use="4a", profiling=True)

    assert classes(result) == ["High-risk"]
    assert result.references == ["art_6.2", "anx_III.4.a"]


def test_profiling_takes_the_exemption_away():
    exempted = classify(annex_iii_use="4a", exemption="narrow_task", profiling=False)
    profiling = classify(annex_iii_use="4a", exemption="narrow_task", profiling=True)

    assert classes(exempted) == ["Not high-risk by exemption"]
    assert {"art_6.3", "art_6.4", "art_49.2"} <= set(exempted.references)
    assert classes(profiling) == ["High-risk"]


def test_an_exemption_with_unknown_profiling_stays_open():
    result = classify(annex_iii_use="4a", exemption="narrow_task")

    assert classes(result) == ["High-risk unless exempted"]
    assert any("profil" in question for question in result.questions)


def test_a_product_needs_both_conditions():
    both = classify(annex_i_section="A", safety_component=True, third_party_check=True)
    one = classify(annex_i_section="A", safety_component=True, third_party_check=False)
    unknown = classify(annex_i_section="A", safety_component=True)

    assert classes(both) == ["High-risk"]
    assert "art_6.1" in both.references
    assert classes(one) == ["Minimal risk"]
    assert classes(unknown) == ["High-risk if both conditions are met"]
    assert unknown.questions


def test_section_b_products_follow_their_own_laws():
    result = classify(annex_i_section="B", safety_component=True, third_party_check=True)

    assert "art_2.2" in result.references
    assert "Article 2(2)" in result.facts[0].value


def test_transparency_is_added_to_the_risk_class():
    result = classify(annex_iii_use="4a", profiling=True, talks_to_people=True)

    assert classes(result) == ["High-risk", "Transparency duties"]
    assert "art_50.1" in result.references


def test_a_large_general_purpose_model_has_systemic_risk():
    small = classify(general_purpose_model=True, training_flop=1e24)
    large = classify(general_purpose_model=True, training_flop=2e25)
    unknown = classify(general_purpose_model=True)

    assert classes(small) == ["General-purpose AI model"]
    assert classes(large) == ["General-purpose AI model with systemic risk"]
    assert any("10^25" in question for question in unknown.questions)


def test_a_missing_fact_is_a_question_and_not_a_guess():
    result = classify(prohibited_practice="unknown", annex_iii_use="unknown")

    assert classes(result) == ["Not decided yet"]
    assert len(result.questions) == 2


def test_an_invented_use_is_refused():
    with pytest.raises(ValidationError):
        classify(annex_iii_use="9z")
