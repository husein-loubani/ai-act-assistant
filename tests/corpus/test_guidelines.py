from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from ai_act_assistant.corpus.guidelines import (
    PdfLine,
    body_lines,
    read_guidelines,
    read_paragraphs,
)


def line(text: str, page: int = 1, *, bold: bool = False) -> PdfLine:
    return PdfLine(text=text, page=page, bold=bold)


def test_numbered_paragraphs_carry_their_section_and_page():
    paragraphs = read_paragraphs(
        [
            line("1. Background ........ 3"),
            line("2. OVERVIEW", 4, bold=True),
            line("2.1. Scope of the", 4, bold=True),
            line("prohibitions", 4, bold=True),
            line("(8) Article 5 prohibits", 4),
            line("certain practices.", 5),
            line("(9) The next one.", 5),
        ]
    )

    assert [(p.number, p.page, p.lines[0].text) for p in paragraphs] == [
        (8, 4, "Article 5 prohibits certain practices."),
        (9, 5, "The next one."),
    ]
    assert paragraphs[0].sections == ("2. Overview", "2.1. Scope of the prohibitions")


def test_a_reference_at_the_start_of_a_line_does_not_open_a_paragraph():
    paragraphs = read_paragraphs(
        [line("(12) See Article 5"), line("(2) AI Act for the exception."), line("(13) Next.")]
    )

    assert [p.number for p in paragraphs] == [12, 13]
    assert paragraphs[0].lines[0].text == "See Article 5 (2) AI Act for the exception."


def test_a_word_broken_at_its_hyphen_is_joined():
    [paragraph] = read_paragraphs([line("(1) A high-"), line("risk system.")])

    assert paragraph.lines[0].text == "A high-risk system."


def test_a_sibling_section_replaces_the_one_before_it():
    paragraphs = read_paragraphs(
        [
            line("2.1. First", bold=True),
            line("(1) a"),
            line("2.2. Second", bold=True),
            line("(2) b"),
            line("3. Third", bold=True),
            line("(3) c"),
        ]
    )

    assert [p.sections for p in paragraphs] == [("2.1. First",), ("2.2. Second",), ("3. Third",)]


def test_roman_and_decimal_numbers_nest():
    paragraphs = read_paragraphs(
        [line("II. Rules", bold=True), line("1. Purpose", bold=True), line("(1) a")]
    )

    assert paragraphs[0].sections == ("II. Rules", "1. Purpose")


def test_a_pdf_is_read_without_its_footnotes_and_page_numbers():
    buffer = BytesIO()
    page = canvas.Canvas(buffer, pagesize=A4)
    page.setFont("Times-Roman", 11)
    page.drawString(300, 800, "7")
    page.setFont("Times-Bold", 12)
    page.drawString(72, 760, "1. SCOPE")
    page.setFont("Times-Roman", 12)
    page.drawString(72, 740, "(1) The law applies to providers and to deployers.")
    page.drawString(72, 720, "It also applies to importers and to distributors.")
    page.setFont("Times-Roman", 8)
    page.drawString(72, 100, "A footnote that is not part of the paragraph.")
    page.save()

    [provision] = read_guidelines("prohibited", [buffer.getvalue()])

    assert provision.key == "para_1"
    assert provision.name == "paragraph 1"
    assert provision.division == ("1. Scope",)
    assert provision.lines[0].text == (
        "The law applies to providers and to deployers. "
        "It also applies to importers and to distributors."
    )


def test_a_small_number_is_an_exponent_after_ten_and_a_footnote_elsewhere():
    fragments = [("more than 10", 12.0, False), ("25", 8.0, False), (" FLOP.", 12.0, False)]
    fragments += [("3", 8.0, False), (" Next", 12.0, False)]

    [found] = body_lines([fragments])

    assert found.text == "more than 10^25 FLOP. Next"


def test_the_number_at_the_top_of_a_page_is_not_text():
    pages = [[("93\n(1) See", 12.0, False)], [("\n94 \nArticle 12\n94", 12.0, False)]]

    assert [found.text for found in body_lines(pages)] == ["(1) See", "Article 12", "94"]


def test_bullets_and_small_headings_stay_apart_inside_a_paragraph():
    [paragraph] = read_paragraphs(
        [
            line("(4) Evaluation is broad."),
            line("b) Practical examples of systems outside", bold=True),
            line("the use case", bold=True),
            line("- A spelling checker"),
            line("for letters."),
            line("- A calendar."),
        ]
    )

    assert [(item.label, item.text, item.heading) for item in paragraph.lines] == [
        ("", "Evaluation is broad.", False),
        ("", "b) Practical examples of systems outside the use case", True),
        ("•", "A spelling checker for letters.", False),
        ("•", "A calendar.", False),
    ]


def test_a_small_heading_before_a_paragraph_names_its_section():
    paragraphs = read_paragraphs(
        [
            line("3. Methods", bold=True),
            line("(5) Three kinds exist."),
            line("a) Subliminal techniques", bold=True),
            line("(6) The first."),
            line("4. Next", bold=True),
            line("(7) Other."),
        ]
    )

    assert [p.sections for p in paragraphs] == [
        ("3. Methods",),
        ("3. Methods", "a) Subliminal techniques"),
        ("4. Next",),
    ]
    assert len(paragraphs[0].lines) == 1
