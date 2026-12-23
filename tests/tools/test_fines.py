import pytest
from hypothesis import given
from hypothesis import strategies as st

from ai_act_assistant.tools.fines import FINE_RULES, calculate_fine


@pytest.mark.parametrize(
    ("infringement", "size", "turnover", "ceiling"),
    [
        # 7 % of 1 billion is 70 million, more than the fixed 35 million.
        ("prohibited_practice", "large", 1_000_000_000, 70_000_000),
        ("prohibited_practice", "large", 100_000_000, 35_000_000),
        # A small company has the lower of the two: 7 % of 2 million.
        ("prohibited_practice", "sme", 2_000_000, 140_000),
        # The rule for mid-caps names paragraphs 4 and 5 only, not prohibited practices.
        ("prohibited_practice", "smc", 100_000_000, 35_000_000),
        ("operator_duty", "smc", 100_000_000, 3_000_000),
        ("operator_duty", "large", 100_000_000, 15_000_000),
        ("wrong_information", "sme", 5_000_000, 50_000),
        ("wrong_information", "large", 900_000_000, 9_000_000),
        # Article 101 has no lower ceiling for small companies.
        ("model_provider", "sme", 10_000_000, 15_000_000),
    ],
)
def test_the_ceiling_of_a_fine(infringement, size, turnover, ceiling):
    result = calculate_fine(infringement, size, turnover)

    assert result.facts[0].value == f"EUR {ceiling:,}"


def test_without_a_turnover_the_rule_is_stated_and_the_turnover_asked_for():
    result = calculate_fine("operator_duty", "sme", None)

    assert result.facts[0].value == "EUR 15,000,000 or 3% of worldwide annual turnover"
    assert "lower" in result.summary
    assert result.questions == [
        "What was the worldwide annual turnover in the last financial year?"
    ]


def test_without_an_infringement_every_kind_has_its_ceiling():
    result = calculate_fine(None, "sme", 2_000_000)

    assert [fact.value for fact in result.facts[:4]] == [
        "EUR 140,000",
        "EUR 60,000",
        "EUR 20,000",
        "EUR 15,000,000",
    ]


def test_who_is_not_a_company_has_the_fixed_amount():
    result = calculate_fine("prohibited_practice", "not_a_company", None)

    assert result.facts[0].value == "EUR 35,000,000"
    assert result.questions == []


def test_the_sources_name_the_rule_that_changed_the_ceiling():
    assert calculate_fine("operator_duty", "sme", 1.0).references == ["art_99.4", "art_99.6"]
    assert calculate_fine("operator_duty", "smc", 1.0).references == ["art_99.4", "art_99.6a"]
    assert calculate_fine("operator_duty", "large", 1.0).references == ["art_99.4"]


def test_the_amount_and_the_rule_for_small_companies_have_their_own_sources():
    small = calculate_fine("operator_duty", "sme", 2_000_000).facts
    middle = calculate_fine(None, "smc", 2_000_000).facts

    assert [fact.references for fact in small] == [["art_99.4"], ["art_99.6"]]
    assert "SME" in small[1].value
    assert middle[-1].references == ["art_99.6a"]


def test_a_negative_turnover_is_refused():
    with pytest.raises(ValueError, match="turnover"):
        calculate_fine("operator_duty", "sme", -1)


def test_the_calculation_is_shown_in_words():
    small = calculate_fine("operator_duty", "sme", 2_000_000).summary
    large = calculate_fine("prohibited_practice", "large", 1_000_000_000).summary
    person = calculate_fine("prohibited_practice", "not_a_company", None).summary
    ending = " An authority sets the actual fine case by case."

    assert small == (
        "For a breach of the duties of providers, deployers and other operators, or of the "
        "transparency rules for an SME or start-up. 3% of EUR 2,000,000 is EUR 60,000; the fixed "
        "amount is EUR 15,000,000; the lower of the two is the limit. For an SME the lower value "
        "is the limit of every fine under Article 99." + ending
    )
    assert "7% of EUR 1,000,000,000 is EUR 70,000,000" in large
    assert "the higher of the two is the limit." in large
    assert person == (
        "For a prohibited practice. The share of the turnover applies to companies only." + ending
    )


def test_without_an_infringement_every_ceiling_is_labeled():
    result = calculate_fine(None, "sme", 2_000_000)

    assert result.summary.startswith("It depends on the infringement for an SME or start-up.")
    assert [fact.label.split()[0:2] for fact in result.facts] == [
        ["A", "prohibited"],
        ["A", "breach"],
        ["Wrong", "information"],
        ["An", "infringement"],
        ["Which", "of"],
    ]


def test_an_unknown_size_is_asked_for_when_it_changes_the_ceiling():
    matters = calculate_fine("operator_duty", "unknown", 1_000_000)
    does_not = calculate_fine("model_provider", "unknown", 1_000_000)

    assert matters.questions == ["Is the company an SME, a small mid-cap or larger?"]
    assert "the higher of the two is the limit. For an SME the lower one" in matters.summary
    assert does_not.questions == []


@given(
    infringement=st.sampled_from(sorted(FINE_RULES)),
    size=st.sampled_from(["large", "smc", "sme"]),
    turnover=st.integers(0, 10**12),
)
def test_the_ceiling_is_one_of_the_two_values_and_never_higher_for_a_smaller_company(
    infringement, size, turnover
):
    def ceiling(company_size):
        fact = calculate_fine(infringement, company_size, turnover).facts[0]
        return int(fact.value.removeprefix("EUR ").replace(",", ""))

    rule = FINE_RULES[infringement]
    share = round(turnover * rule.percent / 100)

    assert min(abs(ceiling(size) - value) for value in (rule.amount, share)) <= 1
    assert ceiling("sme") <= ceiling("smc") <= ceiling("large")


def test_a_small_company_hears_that_the_lower_value_counts_for_the_other_fines_too():
    rule = "For an SME the lower value is the limit of every fine under Article 99."

    assert rule in calculate_fine("operator_duty", "sme", 2_000_000).summary
    assert rule not in calculate_fine("operator_duty", "smc", 2_000_000).summary
    assert rule not in calculate_fine("model_provider", "sme", 2_000_000).summary
