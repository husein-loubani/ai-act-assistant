import pytest

from ai_act_assistant.search.references import find_references


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("What does Article 6 say?", ["art_6"]),
        ("Explain Art. 5(1)(f) please", ["art_5.1.f"]),
        ("Article 5(1), first subparagraph, point (ba)", ["art_5.1.ba"]),
        ("point (f) of Article 5(1)", ["art_5.1.f"]),
        ("Articles 9 and 10", ["art_9", "art_10"]),
        ("Articles 9 to 11", ["art_9", "art_10", "art_11"]),
        ("Annex III, point 4(a)", ["anx_III.4.a"]),
        ("point 5(b) of Annex III", ["anx_III.5.b"]),
        ("annex iii", ["anx_III"]),
        ("Article 6(1a) and Article 6(1a)", ["art_6.1a"]),
        ("no reference here", []),
        ("Article 22 GDPR", []),
        ("Article 22 of the GDPR and Article 26 AI Act", ["art_26"]),
        ("Article 6 of Regulation (EU) 2016/679", []),
        ("Article 6 of Regulation (EU) 2024/1689", ["art_6"]),
        ("Article 8 of the Charter", []),
        ("Article 999", []),
    ],
)
def test_references_to_the_ai_act_are_read_from_a_question(text, expected):
    assert find_references(text) == expected
