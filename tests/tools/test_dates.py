from datetime import date

from conftest import article

from ai_act_assistant.corpus import build_corpus
from ai_act_assistant.corpus.provisions import Line
from ai_act_assistant.tools.dates import check_dates

TODAY = date(2026, 12, 23)
CONFORMITY = "Chapter III: High-risk AI systems > Section 5: Conformity"


def values(result) -> dict[str, str]:
    return {fact.label: fact.value for fact in result.facts}


def test_a_provision_in_force_and_one_to_come(corpus):
    result = check_dates(["art_5.1.f", "art_50.1"], corpus, today=TODAY)

    assert values(result) == {
        "Article 5(1), point (f)": "applies since 2 February 2025",
        "Article 50(1)": "applies since 2 August 2026",
    }


def test_every_date_names_the_article_that_sets_it(corpus):
    result = check_dates(["art_5.1.f", "art_50.1"], corpus, today=TODAY)

    assert [fact.references[-1] for fact in result.facts] == ["art_113", "art_113"]


def test_the_days_until_a_date_are_counted(corpus):
    result = check_dates(["art_50.1"], corpus, today=date(2026, 7, 31))

    assert values(result) == {"Article 50(1)": "applies from 2 August 2026, in 2 days"}


def test_a_high_risk_rule_has_two_dates_and_annex_iii_the_first_of_them():
    from ai_act_assistant import config
    from ai_act_assistant.corpus import build_corpus
    from ai_act_assistant.corpus.provisions import Line, Provision

    division = ("Chapter III: High-risk AI systems", "Section 3: Obligations")
    small = build_corpus(
        [
            Provision(
                config.LAW, "art_26", "Article 26", "Deployers", division, (Line("x", "1."),)
            ),
            Provision(config.LAW, "anx_III", "Annex III", "Areas", (), (Line("x", "4.", 1),)),
        ]
    )

    result = check_dates(["art_26", "anx_III.4"], small, today=TODAY)

    assert values(result)["Article 26"] == (
        "applies from 2 December 2027 (systems of Annex III), in 344 days; "
        "applies from 2 August 2028 (products of Annex I), in 588 days"
    )
    assert values(result)["Annex III, point 4"] == (
        "applies from 2 December 2027 (systems of Annex III), in 344 days"
    )


def test_a_duty_that_waits_for_the_high_risk_rules_is_not_called_in_force():
    law = build_corpus([article("49", "Registration", CONFORMITY, Line("Register it.", "2."))])

    result = check_dates(["art_49.2"], law, today=TODAY)

    assert values(result)["Article 49(2)"] == (
        "matters from 2 December 2027 for systems of Annex III and 2 August 2028 for products of "
        "Annex I, because no system counts as high-risk before"
    )


def test_the_article_that_sets_the_dates_is_not_a_provision_to_ask_about(corpus):
    result = check_dates(["art_113.c.i", "art_50.1"], corpus, today=TODAY)

    assert list(values(result)) == ["Article 50(1)"]
    assert "Article 113 sets the dates" in result.summary


def test_an_unknown_provision_is_said_to_be_unknown(corpus):
    result = check_dates(["art_9.99", "nonsense"], corpus, today=TODAY)

    assert result.facts == []
    assert "art_9.99" in result.summary


def test_transitional_rules_come_with_the_articles_they_change(corpus):
    result = check_dates(["art_50.2"], corpus, today=TODAY)

    assert "art_111.4" in result.references
    assert any("2 December 2026" in fact.value for fact in result.facts)
