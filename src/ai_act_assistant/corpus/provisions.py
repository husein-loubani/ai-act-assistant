"""The shape every source is read into: provisions made of labeled lines."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

ACRONYMS = ("AI", "EU", "UK", "GPAI", "II", "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XII")
_ACRONYM = re.compile(rf"\b({'|'.join(ACRONYMS)})\b", re.IGNORECASE)


@dataclass(frozen=True)
class Line:
    """One paragraph, point or heading; `depth` counts the lists it sits in."""

    text: str
    label: str = ""
    depth: int = 0
    amended: bool = False
    heading: bool = False


@dataclass(frozen=True)
class Provision:
    """An article, an annex, or one numbered paragraph of a guideline."""

    document: str
    key: str
    name: str
    title: str
    division: tuple[str, ...]
    lines: tuple[Line, ...]
    page: int | None = None
    # Position of the file in the document's list, since a page number is only unique per file.
    file: int = 0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Provision:
        lines = tuple(Line(**line) for line in data["lines"])
        return cls(**{**data, "division": tuple(data["division"]), "lines": lines})


_NAMES = re.compile(r"\b(article (?=\d)|AI act\b)")


def squeeze(text: str) -> str:
    """One space between words, none before punctuation or inside brackets."""
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"\s+([,.;:)])", r"\1", text)


def sentence_case(text: str) -> str:
    """A title in capitals as a sentence, with its acronyms kept."""
    if text != text.upper():
        return text
    lowered = text.lower()
    sentence = _ACRONYM.sub(lambda match: match[0].upper(), lowered[:1].upper() + lowered[1:])
    return _NAMES.sub(lambda match: {"AI act": "AI Act"}.get(match[0], "Article "), sentence)
