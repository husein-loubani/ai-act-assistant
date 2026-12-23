from ai_act_assistant.corpus.law import read_law

AMENDED = '<p class="modref"><a title="32026R1744: INSERTED">▼M1</a></p>'
ORIGINAL = '<p class="modref"><a title="32024R1689">▼B</a></p>'


def point(label: str, text: str, inner: str = "") -> str:
    return (
        '<div class="grid-container grid-list">'
        f'<div class="list grid-list-column-1"><span>{label}&#160;</span></div>'
        f'<div class="grid-list-column-2"><p class="norm">{text}</p>{inner}</div></div>'
    )


def paragraph(number: str, inner: str) -> str:
    return (
        f'<div class="norm"><span class="no-parag">{number}.&#160;&#160;</span>'
        f'<div class="norm inline-element">{inner}</div></div>'
    )


def article(number: str, title: str, body: str) -> str:
    return (
        f'<div class="eli-subdivision" id="art_{number}">'
        f'<p class="title-article-norm">Article&#160;{number}</p>'
        f'<div class="eli-title"><p class="stitle-article-norm">{title}</p></div>{body}</div>'
    )


def law(body: str) -> bytes:
    return f"<html><body>{body}</body></html>".encode()


def test_an_article_keeps_its_name_title_chapter_and_section():
    page = law(
        '<div id="cpt_III"><p class="title-division-1">CHAPTER III</p>'
        '<div class="eli-title"><p class="title-division-2">HIGH-RISK AI SYSTEMS</p></div>'
        '<div id="cpt_III.sct_1"><p class="title-division-1">SECTION 1</p>'
        '<p class="title-division-2">Classification</p>'
        + article("6", "Classification rules", paragraph("1", "One rule."))
        + "</div></div>"
    )

    [provision] = read_law(page)

    assert (provision.key, provision.name, provision.title) == (
        "art_6",
        "Article 6",
        "Classification rules",
    )
    assert provision.division == ("Chapter III: High-risk AI systems", "Section 1: Classification")


def test_points_are_nested_below_their_paragraph():
    inner = '<p class="norm inline-element">Both apply:</p>' + point(
        "(a)", "the first;", point("(i)", "its detail;")
    )

    [provision] = read_law(law(article("6", "Rules", paragraph("1a", inner))))

    assert [(line.label, line.depth, line.text) for line in provision.lines] == [
        ("1a.", 0, "Both apply:"),
        ("(a)", 1, "the first;"),
        ("(i)", 2, "its detail;"),
    ]


def test_an_amendment_mark_holds_until_the_next_mark():
    body = (
        paragraph("1", "Old.")
        + AMENDED
        + paragraph("1a", "New.")
        + ORIGINAL
        + paragraph("2", "Old.")
    )

    [provision] = read_law(law(article("6", "Rules", body)))

    assert [line.amended for line in provision.lines] == [False, True, False]


def test_an_amendment_mark_inside_a_list_counts_for_the_points_after_it():
    inner = "Prohibited:" + point("(b)", "old;") + AMENDED + point("(ba)", "new;") + ORIGINAL

    [provision] = read_law(
        law(article("5", "Prohibited", paragraph("1", inner + point("(c)", "x"))))
    )

    assert [(line.label, line.amended) for line in provision.lines] == [
        ("1.", False),
        ("(b)", False),
        ("(ba)", True),
        ("(c)", False),
    ]


def test_text_beside_inline_marks_is_kept_and_footnote_numbers_are_not():
    inner = (
        'See the <span class="italics">Official Journal</span> of today'
        ' (<a><span class="superscript">*1</span></a>), and Article 5(1), first subparagraph.'
    )

    [provision] = read_law(law(article("9", "Text", paragraph("1", inner))))

    assert provision.lines[0].text == (
        "See the Official Journal of today, and Article 5(1), first subparagraph."
    )


def test_an_annex_has_headings_and_numbered_points():
    page = law(
        '<div id="anx_I"><p class="title-annex-1">ANNEX I</p><p class="title-annex-2">List</p>'
        '<p class="title-gr-seq-level-1">Section A. New rules</p>'
        + point("1.", "Machinery;")
        + "</div>"
    )

    [annex] = read_law(page)

    assert (annex.key, annex.name, annex.title) == ("anx_I", "Annex I", "List")
    assert [(line.label, line.heading) for line in annex.lines] == [("", True), ("1.", False)]


def test_a_table_row_becomes_one_line():
    page = law(
        '<div id="anx_XIV"><p class="title-annex-1">ANNEX XIV</p><div class="centered"><table>'
        '<tr><td><p class="tbl-norm">AIP 0102</p></td><td><p class="tbl-norm">Toys</p></td></tr>'
        "</table></div></div>"
    )

    [annex] = read_law(page)

    assert annex.title == ""
    assert [line.text for line in annex.lines] == ["AIP 0102: Toys"]


def test_an_exponent_keeps_its_meaning():
    inner = 'greater than 10<span class="superscript">25</span>.'

    [provision] = read_law(law(article("51", "Risk", paragraph("2", inner))))

    assert provision.lines[0].text == "greater than 10^25."


def test_a_number_written_in_the_text_of_an_annex_becomes_its_label():
    page = law(
        '<div id="anx_VII"><p class="title-annex-1">ANNEX VII</p>'
        '<p class="norm">3.1. The application shall include:</p><p class="norm">;</p></div>'
    )

    [provision] = read_law(page)

    assert [(line.label, line.text) for line in provision.lines] == [
        ("3.1.", "The application shall include:")
    ]


def test_a_stray_quotation_mark_after_a_title_is_left_out():
    (provision,) = read_law(law(article("1", "Subject matter'", paragraph("1.", "Text."))))

    assert provision.title == "Subject matter"
