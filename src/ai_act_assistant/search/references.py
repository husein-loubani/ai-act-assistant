"""
Read references such as "Article 5(1)(f)" or "point 4(a) of Annex III" from a question.

A question that names a provision has said which passage it needs, so the app looks it up
instead of hoping that search finds it. Other laws have an Article 6 too: a reference that
continues with GDPR, a Charter, a Treaty or another regulation is not one to the AI Act.
"""

from __future__ import annotations

import re

from ai_act_assistant import config

OTHER_LAW = re.compile(
    r"[\s,]*(?:of\s+)?(?:the\s+)?(?:EU\s+)?"
    r"(?:GDPR|LED|DSA|DMA|TFEU|TEU|Charter|Treaty|Convention|"
    r"(?:Directive|Regulation|Decision)\s+\((?:EU|EC)\)\s+(?!2024/1689))",
    re.IGNORECASE,
)
ARTICLE = re.compile(
    r"(?:points?\s+\((?P<before>[a-z]{1,3})\)\s+of\s+)?"
    r"\b(?:art\.?|articles?)\s*(?P<number>\d{1,3})(?P<parts>(?:\(\w{1,3}\))*)"
    r"(?:(?:,\s*(?:first|second|third)\s+subparagraph)?,?\s*points?\s+\((?P<after>[a-z]{1,3})\))?",
    re.IGNORECASE,
)
MORE_ARTICLES = re.compile(r"\s*(?P<link>,|and|or|to|-|–)\s*(?P<number>\d{1,3})\b(?!\s*\()", re.I)
ANNEX = re.compile(
    r"(?:points?\s+(?P<before>\d{1,2}(?:\([a-z]\))?)\s+of\s+)?"
    r"\bannex\s+(?P<number>[IVX]+)\b"
    r"(?:,?\s*points?\s+(?P<after>\d{1,2}(?:\([a-z]\))?))?",
    re.IGNORECASE,
)


def _parts(text: str | None) -> list[str]:
    return re.findall(r"\w+", (text or "").lower())


def _articles(text: str) -> list[tuple[int, str]]:
    found = []
    for match in ARTICLE.finditer(text):
        first = int(match["number"])
        parts = _parts(match["parts"]) + _parts(match["after"] or match["before"])
        numbers, end = [first], match.end()
        while not parts and (more := MORE_ARTICLES.match(text, end)):
            number = int(more["number"])
            is_range = more["link"] in ("to", "-", "–")
            numbers += range(numbers[-1] + 1, number + 1) if is_range else [number]
            end = more.end()
        if OTHER_LAW.match(text, end):
            continue
        for number in numbers:
            if 1 <= number <= config.LAST_ARTICLE:
                found.append((match.start(), ".".join([f"art_{number}", *parts])))
    return found


def _annexes(text: str) -> list[tuple[int, str]]:
    found = []
    for match in ANNEX.finditer(text):
        if not OTHER_LAW.match(text, match.end()):
            parts = _parts(match["after"] or match["before"])
            found.append((match.start(), ".".join([f"anx_{match['number'].upper()}", *parts])))
    return found


def find_references(text: str) -> list[str]:
    """Keys such as "art_5.1.f" in the order of the text, each once."""
    found = sorted(_articles(text) + _annexes(text), key=lambda item: item[0])
    return list(dict.fromkeys(reference for _, reference in found))
