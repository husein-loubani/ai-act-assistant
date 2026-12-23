from dataclasses import replace

import pytest

from ai_act_assistant import config
from ai_act_assistant.corpus import build_corpus
from ai_act_assistant.corpus.provisions import Line, Provision
from ai_act_assistant.sources import SourceList, check_citations, describe, with_labels


def passage(corpus, reference):
    return corpus.holding(reference)[0]


def test_a_passage_keeps_the_number_it_got_first(corpus):
    sources = SourceList(corpus)

    first = sources.add(passage(corpus, "art_5.1.f"))
    second = sources.add(passage(corpus, "art_50.1"))

    assert (first, second) == (1, 2)
    assert sources.add(passage(corpus, "art_5.1.f")) == 1
    assert [item.number for item in sources] == [1, 2]


def test_a_reference_of_a_tool_becomes_a_source(corpus):
    sources = SourceList(corpus)

    assert sources.add_reference("art_99.3") == [1]
    assert sources.add_reference("art_77") == []


def test_the_text_for_the_model_names_document_date_and_amendment(corpus):
    sources = SourceList(corpus)
    sources.add(passage(corpus, "art_50.1"))

    text = sources.to_text([1])

    assert text.startswith("[1] Article 50(1) (AI Act")
    assert "applies from 2 August 2026" in text
    assert "talk to a chatbot" in text


def check(corpus, text, *references):
    sources = SourceList(corpus)
    for reference in references:
        sources.add_reference(reference)
    return check_citations(text, sources)


def test_the_cited_numbers_are_collected_once(corpus):
    report = check(corpus, "Providers say so [1]. Fines follow [2][1].", "art_50.1", "art_99.3")

    assert report.cited == [1, 2]
    assert report.problems == []


def test_a_number_without_a_source_is_removed_and_reported(corpus):
    report = check(corpus, "Providers say so [1]. It is free [9].", "art_50.1")

    assert report.text == "Providers say so [1]. It is free."
    assert report.unknown == [9]


def test_several_numbers_in_one_pair_of_brackets_are_separated(corpus):
    report = check(corpus, "Both apply [1, 2].", "art_50.1", "art_99.3")

    assert report.text == "Both apply [1][2]."
    assert report.cited == [1, 2]


def test_an_article_that_was_not_among_the_sources_is_reported(corpus):
    report = check(corpus, "Article 50(1) applies [1], and Article 4 too.", "art_50.1")

    assert report.unread == ["Article 4"]


def test_an_article_named_inside_a_source_has_been_read(corpus):
    sources = SourceList(corpus)
    sources.add(passage(corpus, "art_5.1.f"))

    assert check_citations("Article 5 prohibits it [1].", sources).unread == []


def test_a_quote_has_to_stand_in_a_source_word_for_word(corpus):
    right = 'It covers "providers tell people that they talk to a chatbot" [1].'
    wrong = 'It covers "providers must always tell every person about chatbots" [1].'

    assert check(corpus, right, "art_50.1").misquoted == []
    assert len(check(corpus, wrong, "art_50.1").misquoted) == 1


def test_a_long_answer_without_any_source_is_reported(corpus):
    assert check(corpus, "Providers have to do many things. " * 10, "art_50.1").uncited
    assert not check(corpus, "I can only help with the AI Act.", "art_50.1").uncited


def test_an_article_the_law_does_not_have_is_reported_as_invented(corpus):
    report = check(corpus, "Article 50(1) and Article 120 apply [1].", "art_50.1")

    assert report.invented == ["Article 120"]
    assert report.problems == ["The AI Act has no Article 120."]


def test_an_article_the_user_asked_about_is_not_an_invention(corpus):
    report = check_citations(
        "The AI Act has no Article 120.", SourceList(corpus), asked="What does Article 120 say?"
    )

    assert report.invented == []


def test_a_high_article_of_another_law_is_left_alone(corpus):
    assert check(corpus, "See Article 267 TFEU [1].", "art_50.1").invented == []


def test_the_later_turns_see_names_instead_of_numbers(corpus):
    sources = SourceList(corpus)
    sources.add(passage(corpus, "art_50.1"))

    assert with_labels("People are told [1].", sources) == "People are told (Article 50(1))."


def test_a_source_says_how_much_it_counts_and_whether_it_changed(corpus):
    law = passage(corpus, "art_50.1")
    guideline = next(item for item in corpus.passages if item.document == "prohibited")

    assert describe(law) == "AI Act, applies from 2 August 2026"
    assert describe(replace(law, amended=True)).endswith(", changed or added in July 2026")
    assert describe(guideline) == "Guidelines on prohibited practices, guideline"


def test_a_source_remembers_how_it_was_found(corpus):
    sources = SourceList(corpus)
    sources.add(passage(corpus, "art_50.1"), ["meaning", "words"])
    sources.add_reference("art_99.3", ["fine_ceiling"])

    assert [item.found_by for item in sources] == [("meaning", "words"), ("fine_ceiling",)]
    assert sources.get(2).passage.id == passage(corpus, "art_99.3").id
    assert sources.get(3) is None


def test_quotes_are_checked_from_five_words_on_and_reported_as_written(corpus):
    four, five = '"never say one word"', '"never say one single word"'

    assert check(corpus, four, "art_50.1").misquoted == []
    assert check(corpus, five, "art_50.1").misquoted == ["never say one single word"]


def test_the_last_article_exists_and_the_next_one_does_not(corpus):
    last, beyond = config.LAST_ARTICLE, config.LAST_ARTICLE + 1
    report = check(corpus, f"Article {beyond} follows [1].", "art_50.1")

    assert report.invented == [f"Article {beyond}"]
    assert check(corpus, f"Article {last} [1].", "art_50.1").invented == [f"Article {last}"]


def test_an_invented_paragraph_and_an_invented_article_are_both_named(corpus):
    report = check(corpus, "Article 50(9) and Article 120 apply [1].", "art_50.1")

    assert report.invented == ["Article 50(9)", "Article 120"]


def test_a_paragraph_the_user_named_is_not_an_invention(corpus):
    report = check_citations(
        "There is no Article 50(9).", SourceList(corpus), asked="What about Article 50(9)?"
    )

    assert report.invented == []


def test_an_answer_counts_as_long_from_the_limit_on(corpus):
    assert check(corpus, "x" * config.UNCITED_MIN_CHARS).uncited
    assert not check(corpus, "x" * (config.UNCITED_MIN_CHARS - 1)).uncited


def test_a_number_without_a_source_leaves_nothing_for_later_turns(corpus):
    sources = SourceList(corpus)
    sources.add(passage(corpus, "art_50.1"))
    sources.add(passage(corpus, "art_99.3"))

    assert with_labels("So[7].", sources) == "So."
    assert with_labels("Both [1, 2].", sources) == "Both (Article 50(1); Article 99(3))."


@pytest.mark.parametrize(
    ("written", "shown", "cited"),
    [
        ("A draft says so [2, draft].", "A draft says so [2].", [2]),
        ("See [1, 2 for examples; the rest].", "See [1][2].", [1, 2]),
        ("The duties [1-3] apply.", "The duties [1][2][3] apply.", [1, 2, 3]),
        ("The duties [1\u20132, 3] apply.", "The duties [1][2][3] apply.", [1, 2, 3]),
        ("It starts [2 December 2027].", "It starts [2 December 2027].", []),
        ("As written [Article 27].", "As written [Article 27].", []),
    ],
)
def test_numbers_are_found_however_the_model_writes_them(corpus, written, shown, cited):
    report = check(corpus, written, "art_50.1", "art_99.3", "art_4.1")

    assert (report.text, report.cited, report.unknown) == (shown, cited, [])


def test_a_range_beyond_the_sources_is_reported_and_a_senseless_one_stays_short(corpus):
    beyond = check(corpus, "The duties [1-3] apply.", "art_50.1", "art_99.3")
    endless = check(corpus, "The duties [1-999999999] apply.", "art_50.1")

    assert (beyond.text, beyond.unknown) == ("The duties [1][2] apply.", [3])
    assert (endless.text, endless.unknown) == ("The duties [1] apply.", [999999999])


def test_where_the_law_ends_may_be_said_when_an_article_beyond_it_is_asked_for(corpus, monkeypatch):
    monkeypatch.setattr(config, "LAST_ARTICLE", 99)
    sources = SourceList(corpus)
    sources.add_reference("art_50.1")
    answer = "There is no Article 120. The law ends at Article 99 [1]."

    assert check_citations(answer, sources, asked="What does Article 120 say?").unread == []
    assert check_citations(answer, sources, asked="Does it end?").unread == ["Article 99"]


def annex_of(count: int):
    lines = [Line(f"Area {n}: " + "x " * 700, f"{n}.", 1) for n in range(1, count + 1)]
    return build_corpus([Provision(config.LAW, "anx_III", "Annex III", "Areas", (), tuple(lines))])


def test_a_provision_in_two_parts_is_cited_with_both():
    sources = SourceList(annex_of(2))

    assert sources.add_reference("anx_III") == [1, 2]


def test_a_provision_in_many_parts_has_no_number_rather_than_that_of_a_wrong_part():
    sources = SourceList(annex_of(6))

    assert sources.add_reference("anx_III") == []
    assert len(sources) == 0
    assert sources.add_reference("anx_III.4") == [1]


def label_of(key: str, name: str, *lines: Line) -> str:
    law = build_corpus([Provision(config.LAW, key, name, "Title", ("Chapter XIII: End",), lines)])
    return describe(law.passages[0])


def test_a_paragraph_that_points_to_a_date_says_which_one():
    label = label_of("art_111", "Article 111", Line("before the date of Chapter III", "2."))

    assert "2 December 2027 for systems of Annex III" in label
    assert "2 August 2028 for products of Annex I" in label
    # The day this article applies from was taken for the date it points to.
    assert "2 August 2026" not in label


def test_an_annex_with_high_risk_systems_says_from_when_its_rules_apply():
    use = label_of("anx_III", "Annex III", Line("Recruitment", "4.", 1))
    product = label_of("anx_I", "Annex I", Line("Section A", "", heading=True), Line("Toys", "2."))

    assert "the high-risk rules for them apply from 2 December 2027" in use
    assert "the high-risk rules for them apply from 2 August 2028" in product
    assert "apply from" not in label_of("anx_XI", "Annex XI", Line("Documentation", "1.", 1))


def test_a_duty_that_waits_for_the_high_risk_rules_says_so():
    label = label_of("art_49", "Article 49", Line("Providers register the system.", "2."))

    assert "matters from 2 December 2027 for systems of Annex III" in label
    assert "no system counts as high-risk before" in label
    # With this date in the line, the model called the duty in force.
    assert "2 August 2026" not in label
