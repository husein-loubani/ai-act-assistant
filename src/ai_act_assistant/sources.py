"""
The numbered sources of one answer, and the check of an answer against them.

Every passage the model may use gets a number, whether search or a tool found it. The model
writes the numbers; the code decides whether they are true: a number nobody handed out is
removed, and an article the model names without having read it, or a quote that stands in no
source, is reported to the user next to the answer.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field

from ai_act_assistant import config
from ai_act_assistant.corpus import Corpus
from ai_act_assistant.corpus.names import provision_name
from ai_act_assistant.corpus.passages import Passage, covers
from ai_act_assistant.corpus.timeline import explain_dates
from ai_act_assistant.search.references import ARTICLE, OTHER_LAW, find_references

NUMBERS = r"\d+(?:\s*[-–]\s*\d+)?"
# Models also write "[3, draft]" or "[4-6]". Words behind the numbers are dropped, unless they
# hold a digit: "[2 December 2027]" is a date.
CITATION = re.compile(
    rf"\[\s*(?P<numbers>{NUMBERS}(?:\s*[,;]\s*{NUMBERS})*)(?:[,;:\s][^\[\]\d]*)?\]"
)
NUMBER_OR_RANGE = re.compile(r"(\d+)(?:\s*[-–]\s*(\d+))?")
SPACE_BEFORE_STOP = re.compile(r"\s+([.,;:!?])")
QUOTE = re.compile(r"[\"“]([^\"“”]+)[\"”]")
ELLIPSIS = re.compile(r"\s*(?:\[?\.\.\.\]?|\[?…\]?)\s*")


@dataclass
class Source:
    number: int
    passage: Passage
    # The ways search found it, or the tool that brought it.
    found_by: tuple[str, ...]


def describe(passage: Passage) -> str:
    """Where a passage comes from and how much it counts, in one line."""
    document = config.DOCUMENTS[passage.document]
    parts = [document["title"]]
    if document["rank"] != config.RANK_LAW:
        parts.append(document["rank"])
    dates = explain_dates(passage.refs[0].partition("/")[2], passage.applies)
    if dates and document["rank"] == config.RANK_LAW:
        parts.append(dates)
    if passage.amended:
        parts.append("changed or added in July 2026")
    return ", ".join(parts)


class SourceList:
    def __init__(self, corpus: Corpus) -> None:
        self.corpus = corpus
        self._items: dict[str, Source] = {}

    def __iter__(self) -> Iterator[Source]:
        return iter(self._items.values())

    def __len__(self) -> int:
        return len(self._items)

    def add(self, passage: Passage, found_by: Sequence[str] = ()) -> int:
        if passage.id not in self._items:
            number = len(self._items) + 1
            self._items[passage.id] = Source(number, passage, tuple(found_by))
        return self._items[passage.id].number

    def add_reference(self, reference: str, found_by: Sequence[str] = ()) -> list[int]:
        """The numbers of the passages that hold a provision of the law.

        A provision in many parts gets none: "Annex III" is no reason to cite its first point,
        which is about biometrics, behind a sentence on recruitment.
        """
        passages = self.corpus.holding(reference)
        if len(passages) > config.MAX_CITED_PARTS:
            return []
        return [self.add(passage, found_by) for passage in passages]

    def get(self, number: int) -> Source | None:
        return next((item for item in self if item.number == number), None)

    def to_text(self, numbers: Sequence[int]) -> str:
        """Sources as the model reads them."""
        chosen = [item for item in self if item.number in set(numbers)]
        return "\n\n".join(
            f"[{item.number}] {item.passage.label} ({describe(item.passage)})\n{item.passage.text}"
            for item in chosen
        )


@dataclass(frozen=True)
class CitationReport:
    # The answer without the numbers that stand for nothing.
    text: str
    cited: list[int]
    unknown: list[int] = field(default_factory=list)
    unread: list[str] = field(default_factory=list)
    invented: list[str] = field(default_factory=list)
    misquoted: list[str] = field(default_factory=list)
    uncited: bool = False

    @property
    def problems(self) -> list[str]:
        """What the user should know before relying on the answer."""
        found = []
        if self.uncited:
            found.append("This answer names no source.")
        if self.unknown:
            found.append("A reference to a source that does not exist was removed.")
        if self.invented:
            found.append(f"The AI Act has no {', '.join(self.invented)}.")
        if self.unread:
            found.append(f"Named without reading its text: {', '.join(self.unread)}.")
        if self.misquoted:
            found.append("A quote does not match the sources word for word.")
        return found


def _words(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def _misquoted(text: str, sources: SourceList) -> list[str]:
    everything = [_words(item.passage.content) for item in sources]
    wrong = []
    for quote in QUOTE.findall(text):
        parts = [_words(part) for part in ELLIPSIS.split(CITATION.sub("", quote))]
        long = [part for part in parts if len(part.split()) >= config.QUOTE_MIN_WORDS]
        if any(not any(part in source for source in everything) for part in long):
            wrong.append(quote)
    return wrong


def _beyond_the_law(text: str) -> list[str]:
    """Articles with a number above the last one, which a search has no use for."""
    return [
        f"Article {match['number']}"
        for match in ARTICLE.finditer(text)
        if int(match["number"]) > config.LAST_ARTICLE and not OTHER_LAW.match(text, match.end())
    ]


def check_citations(text: str, sources: SourceList, *, asked: str = "") -> CitationReport:
    """Compare an answer with its sources.

    `asked` is the question. An article that it names is not an invention of the model: "the AI
    Act has no Article 120" is the right answer to a question about Article 120.
    """
    known = [item.number for item in sources]
    cited: list[int] = []
    unknown: list[int] = []

    def separate(match: re.Match) -> str:
        kept = []
        for first, last in NUMBER_OR_RANGE.findall(match["numbers"]):
            start, end = int(first), int(last or first)
            kept.extend(number for number in known if start <= number <= end)
            unknown.extend(number for number in (start, end) if number not in known)
        cited.extend(kept)
        return "".join(f"[{number}]" for number in kept)

    checked = SPACE_BEFORE_STOP.sub(r"\1", CITATION.sub(separate, text)) if text else text
    # An article named inside a source has been read there, at least as a cross-reference.
    read = {ref.partition("/")[2] for item in sources for ref in item.passage.refs}
    for item in sources:
        read.update(find_references(item.passage.content))
    named = find_references(text)
    invented = [provision_name(ref) for ref in named if not sources.corpus.has(ref)]
    invented += _beyond_the_law(text)
    if _beyond_the_law(asked):
        # "The law ends at Article 113" is part of the right answer then.
        read.add(f"art_{config.LAST_ARTICLE}")
    in_question = {provision_name(ref) for ref in find_references(asked)}
    in_question.update(_beyond_the_law(asked))
    unread = [ref for ref in named if not any(covers(ref, other) for other in read)]
    return CitationReport(
        text=checked,
        cited=list(dict.fromkeys(cited)),
        unknown=list(dict.fromkeys(unknown)),
        unread=[provision_name(ref) for ref in unread if sources.corpus.has(ref)],
        invented=[name for name in dict.fromkeys(invented) if name not in in_question],
        misquoted=_misquoted(text, sources),
        uncited=not cited and len(text) >= config.UNCITED_MIN_CHARS,
    )


def with_labels(text: str, sources: SourceList) -> str:
    """The answer as later turns see it: the numbers mean nothing there, the articles do."""

    def label(match: re.Match) -> str:
        found = [sources.get(int(number)) for number in re.findall(r"\d+", match[0])]
        names = "; ".join(item.passage.label for item in found if item)
        return f"({names})" if names else ""

    return CITATION.sub(label, text)
