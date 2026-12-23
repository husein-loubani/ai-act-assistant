import pytest

from ai_act_assistant import config
from ai_act_assistant.corpus.passages import covers, divide, fixed_passages
from ai_act_assistant.corpus.provisions import Line, Provision

LONG = "word " * 200


def article(
    number: str, *lines: Line, title: str = "Rules", division=("Chapter I: X",)
) -> Provision:
    return Provision(config.LAW, f"art_{number}", f"Article {number}", title, division, lines)


def test_each_numbered_paragraph_is_a_passage_with_its_points():
    passages = divide(
        article(
            "6",
            Line("Both apply:", "1."),
            Line("the first;", "(a)", 1),
            Line("Changed.", "1a.", amended=True),
        )
    )

    assert [(p.id, p.label, p.amended) for p in passages] == [
        ("ai_act/art_6.1", "Article 6(1)", False),
        ("ai_act/art_6.1a", "Article 6(1a)", True),
    ]
    assert passages[0].text == "1. Both apply:\n  (a) the first;"
    assert passages[0].heading == "AI Act > Chapter I: X > Article 6: Rules"


def test_a_subparagraph_without_a_number_stays_with_its_paragraph():
    passages = divide(article("6", Line("By derogation.", "3."), Line("The first applies where:")))

    assert [p.text for p in passages] == ["3. By derogation.\nThe first applies where:"]


def test_a_long_paragraph_is_divided_between_points_and_repeats_its_opening():
    points = [Line(LONG, f"({letter})", 1) for letter in "abc"]

    passages = divide(article("5", Line("Prohibited:", "1."), *points))

    assert [p.label for p in passages] == [
        "Article 5(1), point (a)",
        "Article 5(1), point (b)",
        "Article 5(1), point (c)",
    ]
    assert all(p.text.startswith("1. Prohibited:") for p in passages)
    assert passages[1].refs == ("ai_act/art_5.1.b",)
    assert [p.id for p in passages] == [f"ai_act/art_5.1#{n}" for n in (1, 2, 3)]


def test_a_short_article_without_numbers_is_one_passage():
    [passage] = divide(article("113", Line("It applies."), Line("Chapter I first.", "(a)", 1)))

    assert (passage.id, passage.label) == ("ai_act/art_113", "Article 113")


def test_every_definition_of_a_long_list_is_a_passage():
    lines = [Line("Definitions:"), Line(LONG, "(1)", 1), Line(LONG, "(2)", 1)]

    passages = divide(article("3", *lines))

    assert [(p.id, p.label) for p in passages] == [
        ("ai_act/art_3.1", "Article 3(1)"),
        ("ai_act/art_3.2", "Article 3(2)"),
    ]
    assert passages[1].text.startswith("Definitions:\n  (2) word")


def test_an_annex_names_its_section_and_point():
    annex = Provision(
        config.LAW,
        "anx_III",
        "Annex III",
        "High-risk",
        (),
        (Line("Areas:"), Line(LONG, "1.", 1), Line("Employment:", "4.", 1), Line(LONG, "(a)", 2)),
    )
    sections = Provision(
        config.LAW,
        "anx_VIII",
        "Annex VIII",
        "Registration",
        (),
        (
            Line("Section A — Providers", heading=True),
            Line(LONG),
            Line("Section B", heading=True),
            Line(LONG),
        ),
    )

    assert [(p.id, p.label) for p in divide(annex)] == [
        ("ai_act/anx_III.1", "Annex III, point 1"),
        ("ai_act/anx_III.4", "Annex III, point 4"),
    ]
    assert [(p.id, p.label) for p in divide(sections)] == [
        ("ai_act/anx_VIII.A", "Annex VIII, Section A"),
        ("ai_act/anx_VIII.B", "Annex VIII, Section B"),
    ]


def test_the_heading_of_an_example_list_is_repeated_when_the_list_is_divided():
    paragraph = Provision(
        "high_risk",
        "para_254",
        "paragraph 254",
        "3.4. Employment",
        ("3.4. Employment",),
        (
            Line("Evaluation is broad."),
            Line("b) Examples outside the use case", heading=True),
            Line(LONG, "•", 1),
            Line(LONG, "•", 1),
        ),
        page=67,
    )

    passages = divide(paragraph)

    assert len(passages) == 2
    assert all("b) Examples outside the use case" in p.text for p in passages)
    assert passages[1].label == "Draft guidelines on high-risk systems, paragraph 254"
    assert passages[1].page == 67


def test_a_single_line_that_is_too_long_is_cut_between_sentences():
    text = "A sentence of this kind. " * 200

    passages = divide(article("9", Line(text.strip(), "1.")))

    assert len(passages) > 1
    assert all(len(p.text) <= config.PASSAGE_MAX_CHARS for p in passages)
    assert all(p.text.endswith("kind.") for p in passages)


@pytest.mark.parametrize(
    ("expected", "found", "answer"),
    [
        ("ai_act/art_6.1", "ai_act/art_6.1", True),
        ("ai_act/art_6.1", "ai_act/art_6.1.a", True),
        ("ai_act/art_5.1.f", "ai_act/art_5.1", True),
        ("ai_act/art_6.1", "ai_act/art_6.1a", False),
        ("ai_act/art_6.1", "ai_act/art_6.2", False),
        ("ai_act/art_5.1.f", "ai_act/art_5.1.a", False),
    ],
)
def test_a_reference_covers_its_own_parts_and_nothing_beside_them(expected, found, answer):
    assert covers(expected, found) is answer


def test_fixed_chunks_know_which_paragraphs_they_hold():
    provision = article("6", Line("One. " * 150, "1."), Line("Two. " * 150, "2."))

    passages = fixed_passages([provision])

    assert len(passages) > 1
    assert "ai_act/art_6.1" in passages[0].refs
    assert "ai_act/art_6.2" not in passages[0].refs
    assert "ai_act/art_6.2" in passages[-1].refs


def annex(number: str, *lines: Line) -> Provision:
    return Provision(config.LAW, f"anx_{number}", f"Annex {number}", "Title", (), lines)


def test_a_section_keeps_the_headings_inside_it():
    lines = [
        Line("Section 1", heading=True),
        Line("Information from all providers", heading=True),
        Line(LONG, "1.", 1),
        Line(LONG, "2.", 1),
        Line("Section 2", heading=True),
        Line("Additional information", heading=True),
        Line("Short.", "1."),
    ]

    passages = divide(annex("XI", *lines))

    assert [(p.id, p.label) for p in passages] == [
        ("ai_act/anx_XI.1.1", "Annex XI, Section 1, point 1"),
        ("ai_act/anx_XI.1.2", "Annex XI, Section 1, point 2"),
        ("ai_act/anx_XI.2", "Annex XI, Section 2"),
    ]
    assert "Information from all providers" in passages[1].text


def test_a_point_that_already_names_its_section_is_not_numbered_twice():
    lines = [Line("3. Quality system", heading=True), Line(LONG, "3.1."), Line(LONG, "3.2.")]

    passages = divide(annex("VII", *lines))

    assert [(p.id, p.label) for p in passages] == [
        ("ai_act/anx_VII.3.1", "Annex VII, point 3.1"),
        ("ai_act/anx_VII.3.2", "Annex VII, point 3.2"),
    ]


def test_the_points_of_a_long_annex_area_are_named():
    points = [Line(LONG, f"({letter})", 2) for letter in "ab"]

    passages = divide(annex("III", Line("Areas:"), Line("Law enforcement:", "6.", 1), *points))

    assert [p.label for p in passages] == [
        "Annex III, point 6(a)",
        "Annex III, point 6(b)",
    ]
    assert passages[1].refs == ("ai_act/anx_III.6.b",)
    assert passages[1].text.startswith("Areas:\n  6. Law enforcement:")


def test_a_quoted_number_belongs_to_another_law():
    lines = [Line("Amended:"), Line(LONG, "(1)", 1), Line(LONG, "‘3.", 1), Line(LONG, "(2)", 1)]

    assert [p.provision + p.label for p in divide(article("108", *lines))] == [
        "art_108Article 108(1)",
        "art_108Article 108(1)",
        "art_108Article 108(2)",
    ]


def test_a_passage_never_mixes_two_application_dates():
    points = [Line("word " * 100, f"({name})", 1) for name in ("b", "ba", "bb", "c")]
    chapter = ("Chapter II: Prohibited AI practices",)

    passages = divide(article("5", Line("Prohibited:", "1."), *points, division=chapter))

    assert [(p.label, p.applies) for p in passages] == [
        ("Article 5(1), point (b)", "2 February 2025"),
        ("Article 5(1), points (ba) and (bb)", "2 December 2026"),
        ("Article 5(1), point (c)", "2 February 2025"),
    ]


def test_a_fixed_chunk_of_a_long_paragraph_names_the_points_it_holds():
    points = [Line("word " * 190, f"({letter})", 1) for letter in "abc"]

    passages = fixed_passages([article("5", Line("Prohibited:", "1."), *points)])

    assert "ai_act/art_5.1.a" in passages[0].refs
    assert "ai_act/art_5.1.c" not in passages[0].refs
    assert all(p.refs for p in passages)
