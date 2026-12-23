import pytest

from ai_act_assistant import config
from ai_act_assistant.corpus.names import line_keys, provision_keys, provision_name
from ai_act_assistant.corpus.provisions import Line, Provision


@pytest.mark.parametrize(
    ("reference", "name"),
    [
        ("art_6", "Article 6"),
        ("art_99.6a", "Article 99(6a)"),
        ("art_5.1.f", "Article 5(1), point (f)"),
        ("art_3.39", "Article 3(39)"),
        ("anx_III.4", "Annex III, point 4"),
        ("anx_III.4.a", "Annex III, point 4(a)"),
        ("anx_I.A", "Annex I, Section A"),
        ("anx_I.A.2", "Annex I, Section A, point 2"),
    ],
)
def test_a_reference_is_written_as_a_lawyer_writes_it(reference, name):
    assert provision_name(reference) == name


def test_the_keys_of_an_article_follow_its_lists():
    lines = (Line("x", "1."), Line("x", "(a)", 1), Line("x", "(i)", 2), Line("x", "2."))
    article = Provision(config.LAW, "art_5", "Article 5", "", (), lines)

    assert provision_keys(article) == {"art_5", "art_5.1", "art_5.1.a", "art_5.1.a.i", "art_5.2"}


def test_the_keys_of_an_annex_name_its_sections():
    lines = (Line("Section A. List", heading=True), Line("x", "2."), Line("x", "‘3.", 1))
    annex = Provision(config.LAW, "anx_I", "Annex I", "", (), lines)

    assert provision_keys(annex) == {"anx_I", "anx_I.A", "anx_I.A.2"}


def test_a_line_without_a_number_belongs_to_the_part_above_it():
    lines = (Line("x", "1."), Line("x", "(a)", 1), Line("more"), Line("x", "2."))
    article = Provision(config.LAW, "art_5", "Article 5", "", (), lines)

    assert line_keys(article) == ["art_5.1", "art_5.1.a", "art_5.1", "art_5.2"]
