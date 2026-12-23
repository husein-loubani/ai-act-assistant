from datetime import date

import pytest

from ai_act_assistant.corpus.timeline import STAGES, application, check_timeline, format_date

CHAPTER_3 = ("Chapter III: High-risk AI systems",)
SECTION_2 = (*CHAPTER_3, "Section 2: Requirements for high-risk AI systems")


@pytest.mark.parametrize(
    ("ref", "division", "expected"),
    [
        ("art_4.1", ("Chapter I: General provisions",), [date(2025, 2, 2)]),
        ("art_5.1.a", ("Chapter II: Prohibited AI practices",), [date(2025, 2, 2)]),
        ("art_5.1.ba", ("Chapter II: Prohibited AI practices",), [date(2026, 12, 2)]),
        ("art_5.1b", ("Chapter II: Prohibited AI practices",), [date(2026, 12, 2)]),
        ("art_9.1", SECTION_2, [date(2027, 12, 2), date(2028, 8, 2)]),
        ("art_6.5", (*CHAPTER_3, "Section 1: Classification"), [date(2026, 8, 2)]),
        ("art_31.1", (*CHAPTER_3, "Section 4: Notifying authorities"), [date(2025, 8, 2)]),
        ("art_43.1", (*CHAPTER_3, "Section 5: Standards"), [date(2026, 8, 2)]),
        ("art_50.1", ("Chapter IV: Transparency",), [date(2026, 8, 2)]),
        ("art_53.1", ("Chapter V: General-purpose AI models",), [date(2025, 8, 2)]),
        ("art_78.1", ("Chapter IX: Post-market monitoring",), [date(2025, 8, 2)]),
        ("art_99.3", ("Chapter XII: Penalties",), [date(2025, 8, 2)]),
        ("art_101.1", ("Chapter XII: Penalties",), [date(2026, 8, 2)]),
        ("art_104", ("Chapter XIII: Final provisions",), [date(2026, 7, 27)]),
        ("anx_III.4", (), []),
    ],
)
def test_each_provision_has_the_dates_of_article_113(ref, division, expected):
    assert [milestone.day for milestone in application(ref, division)] == expected


def test_a_date_that_left_article_113_is_reported():
    text = "It shall apply from 2 August 2026. Chapters I and II from 2 February 2025."

    assert "2 December 2027" in check_timeline(text)
    assert "2 August 2026" not in check_timeline(text)


def test_dates_are_written_like_the_law_writes_them():
    assert format_date(date(2027, 12, 2)) == "2 December 2027"


def test_the_stages_stand_in_the_order_of_their_days():
    days = [stage.day for stage in STAGES]

    assert days == sorted(set(days))
