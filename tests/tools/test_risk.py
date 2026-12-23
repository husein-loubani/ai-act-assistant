import pytest
from pydantic import ValidationError

from ai_act_assistant.tools.risk import ANNEX_III, SystemFacts, annex_key, classify_system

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

    assert classes(result) == ["Minimal risk", "Duty that remains"]
    assert [fact.references for fact in result.facts] == [["art_6.1", "art_6.2"], ["art_4.1"]]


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

    assert classes(exempted) == ["Not high-risk by exemption", "Still required"]
    assert {"art_6.3.a", "art_6.4", "art_49.2"} <= set(exempted.references)
    assert classes(profiling) == ["High-risk", "No exemption"]


def test_an_exemption_with_unknown_profiling_stays_open():
    result = classify(annex_iii_use="4a", exemption="narrow_task")

    assert classes(result)[0] == "High-risk unless exempted"
    assert any("profil" in question for question in result.questions)


def test_a_product_needs_both_conditions():
    both = classify(annex_i_section="A", safety_component=True, third_party_check=True)
    one = classify(annex_i_section="A", safety_component=True, third_party_check=False)
    unknown = classify(annex_i_section="A", safety_component=True)

    assert classes(both) == ["High-risk"]
    assert "art_6.1" in both.references
    assert classes(one)[0] == "Minimal risk"
    assert classes(unknown) == ["High-risk if both conditions are met"]
    assert unknown.questions


def test_section_b_products_follow_their_own_laws():
    result = classify(annex_i_section="B", safety_component=True, third_party_check=True)

    assert "art_2.2" in result.references
    assert "Article 2(2)" in result.facts[1].value


def test_transparency_is_added_to_the_risk_class():
    result = classify(annex_iii_use="4a", profiling=True, talks_to_people=True)

    assert classes(result) == ["High-risk", "Transparency duty"]
    assert "art_50.1" in result.references


def test_a_large_general_purpose_model_has_systemic_risk():
    small = classify(general_purpose_model=True, training_flop=1e24)
    large = classify(general_purpose_model=True, training_flop=2e25)
    unknown = classify(general_purpose_model=True)

    assert classes(small) == ["General-purpose AI model"]
    assert classes(large)[0] == "General-purpose AI model with systemic risk"
    assert any("10^25" in question for question in unknown.questions)


def test_a_missing_fact_is_a_question_and_not_a_guess():
    result = classify(prohibited_practice="unknown", annex_iii_use="unknown")

    assert classes(result) == ["Not decided yet"]
    assert len(result.questions) == 2


def test_an_invented_use_is_refused():
    with pytest.raises(ValidationError):
        classify(annex_iii_use="9z")


def test_an_unknown_exemption_and_profiling_are_both_asked():
    open_case = classify(annex_iii_use="4a", talks_to_people=True)
    decided = classify(annex_iii_use="4a", exemption="none")

    assert classes(open_case)[0] == "High-risk"
    assert [("narrow" in q, "profile" in q) for q in open_case.questions] == [
        (True, False),
        (False, True),
    ]
    assert decided.questions == []


def test_a_refused_exemption_says_why():
    refused = classify(annex_iii_use="4a", exemption="narrow_task", profiling=True)
    plain = classify(annex_iii_use="4a", exemption="none", profiling=True)

    assert classes(refused) == ["High-risk", "No exemption"]
    assert "profiles people" in refused.facts[1].value
    assert refused.facts[1].references == ["art_6.3"]
    assert classes(plain) == ["High-risk"]


@pytest.mark.parametrize(
    ("fact", "reference", "text"),
    [
        ("talks_to_people", "art_50.1", "People are told that they deal with an AI system."),
        ("generates_content", "art_50.2", "Its content is marked as made by AI."),
        ("senses_emotions_or_categories", "art_50.3", "People are told that it recognizes"),
        ("makes_deep_fakes", "art_50.4", "Deep fakes are disclosed."),
    ],
)
def test_each_kind_of_transparency_names_its_paragraph(fact, reference, text):
    duties = classify(**{fact: True}).facts[-1]

    assert duties.references == [reference]
    assert duties.value.startswith(text)


def test_systemic_risk_starts_above_the_threshold():
    assert classes(classify(general_purpose_model=True, training_flop=1e25)) == [
        "General-purpose AI model"
    ]


@pytest.mark.parametrize(
    ("use", "key"), [("4a", "anx_III.4.a"), ("2", "anx_III.2"), ("5c", "anx_III.5.c")]
)
def test_the_short_name_of_a_use_becomes_its_reference(use, key):
    assert annex_key(use) == key
    assert use in ANNEX_III


def test_an_open_exemption_keeps_the_use_and_adds_its_condition():
    facts = classify(annex_iii_use="4a", exemption="narrow_task").facts

    assert [(fact.value, fact.references) for fact in facts] == [
        (
            "Annex III lists this use: recruitment and selection of people.",
            ["art_6.2", "anx_III.4.a"],
        ),
        (
            "It may be exempt because it performs a narrow procedural task, but never if it "
            "profiles people.",
            ["art_6.3.a"],
        ),
        (
            "Whoever relies on the exemption documents the assessment and registers the system "
            "before it goes on the market.",
            ["art_6.4", "art_49.2"],
        ),
    ]


def test_an_exemption_names_the_use_and_the_paperwork():
    use, paperwork = classify(annex_iii_use="4a", exemption="narrow_task", profiling=False).facts

    assert "recruitment and selection of people" in use.value
    assert use.references == ["anx_III.4.a", "art_6.3.a"]
    assert "documents the assessment and registers the system before" in paperwork.value
    assert paperwork.references == ["art_6.4", "art_49.2"]


def test_an_unknown_product_is_asked_about():
    result = classify(annex_i_section="unknown")

    assert classes(result) == ["Not decided yet"]
    assert "third party" in result.questions[0]


def test_a_section_b_product_says_why_it_is_high_risk_first():
    high, own_law = classify(
        annex_i_section="B", safety_component=True, third_party_check=True
    ).facts

    assert high.value.startswith("It is a product, or a safety component of one")
    assert high.references == ["art_6.1", "anx_I.B"]
    assert own_law.references == ["art_2.2"]


def test_a_general_purpose_model_names_the_articles_of_its_duties():
    small = classify(general_purpose_model=True, training_flop=1e24)
    large = classify(general_purpose_model=True, training_flop=2e25)

    assert small.references == ["art_53.1"]
    assert "Article 53" in small.facts[0].value
    assert [fact.references for fact in large.facts] == [
        ["art_51.1", "art_51.2"],
        ["art_52.1"],
        ["art_53.1", "art_55.1"],
    ]
    assert "Commission" in large.facts[1].value
