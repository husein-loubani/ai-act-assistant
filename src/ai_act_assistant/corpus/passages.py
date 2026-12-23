"""
Divide the sources into the passages that search returns and answers cite.

A lawyer cites a paragraph, so a passage is one paragraph of an article, one definition, one
area of an annex or one numbered paragraph of a guideline. A paragraph that is too long is
divided between its points, and every part repeats the opening sentence: "(f) emotion
recognition at work" means nothing without "The following practices shall be prohibited".
The heading above a list of examples is repeated for the same reason, because it says
whether the examples fall inside or outside a rule.

`fixed_passages` cuts the same text every 1,000 characters, the way the course does. It is
the baseline the evaluation compares with.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass, replace

from langchain_text_splitters import RecursiveCharacterTextSplitter

from ai_act_assistant import config
from ai_act_assistant.corpus.provisions import Line, Provision
from ai_act_assistant.corpus.timeline import application

SECTION_NAME = re.compile(r"(?:Section\s+)?([A-Z]|\d+)\b")


@dataclass(frozen=True)
class Passage:
    id: str
    document: str
    # The article, annex or guideline paragraph the reader opens.
    provision: str
    # What an answer cites, such as "Article 6(1)".
    label: str
    heading: str
    text: str
    # Every provision the passage holds, such as "ai_act/art_5.1.f".
    refs: tuple[str, ...]
    amended: bool = False
    applies: str = ""
    page: int | None = None
    file: int = 0

    @property
    def content(self) -> str:
        """What is searched: the passage below the headings that say what it is about."""
        return f"{self.heading}\n{self.label}\n{self.text}"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class _Unit:
    """A paragraph, definition or annex point before it is checked for length."""

    key: str
    label: str
    lines: tuple[Line, ...]
    # Lines above the unit without which it cannot be understood.
    lead: tuple[Line, ...] = ()
    # The list level of the points inside the unit.
    inner: int = 1


def covers(expected: str, found: str) -> bool:
    """True when one reference is the other or a part of it."""
    return expected == found or found.startswith(f"{expected}.") or expected.startswith(f"{found}.")


def _bare(label: str) -> str:
    return label.strip("().‘’ ")


def render(lines: Sequence[Line]) -> str:
    return "\n".join("  " * line.depth + f"{line.label} {line.text}".strip() for line in lines)


def _size(lines: Sequence[Line]) -> int:
    return len(render(lines))


def _starting_at(lines: Sequence[Line], starts: Sequence[bool]) -> Iterator[tuple[Line, ...]]:
    """Groups of lines, a new one at every start; lines before the first start come first."""
    group: list[Line] = []
    for line, start in zip(lines, starts, strict=True):
        if start and group:
            yield tuple(group)
            group = []
        group.append(line)
    if group:
        yield tuple(group)


def _numbered(line: Line, level: int) -> bool:
    """A number in quotation marks belongs to another law that this one amends."""
    return bool(line.label) and line.depth == level and not line.label.startswith("‘")


def _point_units(key: str, label: str, lines: tuple[Line, ...]) -> Iterator[_Unit]:
    """One unit per number of the outermost list, each below the lines that open the list."""
    level = min((line.depth for line in lines if line.label), default=0)
    groups = list(_starting_at(lines, [_numbered(line, level) for line in lines]))
    lead = () if _numbered(groups[0][0], level) else groups.pop(0)
    if not groups:
        yield _Unit(key, label, lead)
    annex, _, section = key.rpartition(".")
    for group in groups:
        number = _bare(group[0].label)
        own_key, name = f"{key}.{number}", f"{label}, point {number}"
        if key.startswith("art_"):
            name = f"{label}({number})"
        elif section and number.startswith(f"{section}."):
            own_key, name = f"{annex}.{number}", f"{label.partition(',')[0]}, point {number}"
        yield _Unit(own_key, name, group, lead, inner=level + 1)


def _annex_units(provision: Provision) -> Iterator[_Unit]:
    """An annex by its sections, and a long section by its points."""
    names = [SECTION_NAME.match(line.text) if line.heading else None for line in provision.lines]
    for block in _starting_at(provision.lines, [bool(name) for name in names]):
        key, label = provision.key, provision.name
        named = SECTION_NAME.match(block[0].text) if block[0].heading else None
        if named:
            key, label = f"{key}.{named[1]}", f"{label}, Section {named[1]}"
        if _size(block) <= config.PASSAGE_MAX_CHARS:
            yield _Unit(key, label, block)
        else:
            yield from _point_units(key, label, block)


def _units(provision: Provision) -> Iterator[_Unit]:
    lines = provision.lines
    if provision.document != config.LAW:
        title = config.DOCUMENTS[provision.document]["title"]
        yield _Unit(provision.key, f"{title}, {provision.name}", lines)
    elif provision.key.startswith("anx_") and _size(lines) > config.PASSAGE_MAX_CHARS:
        yield from _annex_units(provision)
    elif _size(lines) > config.PASSAGE_MAX_CHARS or any(_numbered(line, 0) for line in lines):
        yield from _point_units(provision.key, provision.name, lines)
    else:
        yield _Unit(provision.key, provision.name, lines)


def _cut(line: Line, room: int) -> list[Line]:
    """A line that is too long on its own, cut between sentences."""
    if len(line.text) <= room:
        return [line]
    splitter = RecursiveCharacterTextSplitter(
        separators=[r"(?<=[.;:])\s+", r"\s+"],
        is_separator_regex=True,
        chunk_size=room,
        chunk_overlap=0,
    )
    pieces = splitter.split_text(line.text)
    return [replace(line, text=piece) for piece in pieces]


def _point(block: Sequence[Line], unit: _Unit) -> str:
    """The point a block of lines opens, or "" when it is running text or a bullet."""
    first = block[0]
    is_point = _numbered(first, unit.inner) and first.label != "•"
    return _bare(first.label) if is_point else ""


def _blocks(unit: _Unit, lines: Sequence[Line], room: int) -> Iterator[tuple[Line, ...]]:
    """The pieces of a unit that stay together: points, headings and paragraphs."""
    for whole in _starting_at(lines, [line.depth <= unit.inner for line in lines]):
        if _size(whole) <= room:
            yield whole
        else:
            yield from ((piece,) for line in whole for piece in _cut(line, room))


def _parts(unit: _Unit, provision: Provision) -> list[tuple[tuple[Line, ...], tuple[str, ...]]]:
    """The unit as groups of lines that fit in a passage, each with the points it holds."""
    if _size(unit.lead + unit.lines) <= config.PASSAGE_MAX_CHARS:
        return [(unit.lines, ())]
    first = unit.lines[0]
    opening = (first,) if len(unit.lines) > 1 and first.text.endswith(":") else ()
    room = config.PASSAGE_MAX_CHARS - _size(unit.lead + opening) - config.PASSAGE_HEADING_ROOM
    parts: list[tuple[list[Line], list[str]]] = []
    heading: tuple[Line, ...] = ()
    point, applies = "", None
    for block in _blocks(unit, unit.lines[len(opening) :], room):
        point = _point(block, unit) or point
        dates = application(f"{unit.key}.{point}", provision.division)
        full = parts and _size([*parts[-1][0], *block]) > room + config.PASSAGE_HEADING_ROOM
        if not parts or full or dates != applies:
            parts.append((list(() if block[0].heading else heading), []))
        applies = dates
        lines, points = parts[-1]
        lines.extend(block)
        if point and point not in points:
            points.append(point)
        if block[0].heading:
            heading = block
    return [((*opening, *lines), tuple(points)) for lines, points in parts]


def _part_label(unit: _Unit, points: Sequence[str]) -> str:
    if not points:
        return unit.label
    span = f"({points[0]})"
    if len(points) > 1:
        span += f" {'and' if len(points) == 2 else 'to'} ({points[-1]})"
    if not unit.key.startswith("art_"):
        return f"{unit.label}{span}"
    return f"{unit.label}, point{'s' if len(points) > 1 else ''} {span}"


def divide(provision: Provision) -> list[Passage]:
    """The passages of one provision, in reading order."""
    title = f": {provision.title}" if provision.title else ""
    is_law = provision.document == config.LAW
    own = (f"{provision.name}{title}",) if is_law else ()
    source = config.DOCUMENTS[provision.document]["title"]
    passages = []
    for unit in _units(provision):
        parts = _parts(unit, provision)
        for position, (lines, points) in enumerate(parts, start=1):
            keys = [f"{unit.key}.{point}" for point in points] or [unit.key]
            dates = application(keys[0], provision.division)
            passages.append(
                Passage(
                    id=f"{provision.document}/{unit.key}" + (f"#{position}" if parts[1:] else ""),
                    document=provision.document,
                    provision=provision.key,
                    label=_part_label(unit, points),
                    heading=" > ".join((source, *provision.division, *own)),
                    text=render((*unit.lead, *lines)),
                    refs=tuple(f"{provision.document}/{key}" for key in keys),
                    amended=any(line.amended for line in lines),
                    applies="; ".join(map(str, dates)),
                    page=provision.page,
                    file=provision.file,
                )
            )
    return passages


@dataclass(frozen=True)
class _Span:
    """Where a paragraph or point lies in the running text of a document."""

    start: int
    end: int
    ref: str
    label: str
    provision: str


def _running_text(provisions: Sequence[Provision]) -> tuple[str, list[_Span]]:
    text, spans = "", []
    for provision in provisions:
        text += f"{provision.name}\n{provision.title}\n"
        for unit in _units(provision):
            is_long = len(_parts(unit, provision)) > 1
            starts = [is_long and _numbered(line, unit.inner) for line in unit.lines]
            for block in _starting_at(unit.lines, starts):
                point = _point(block, unit) if is_long else ""
                start = len(text)
                text += render(block) + "\n"
                key = f"{unit.key}.{point}" if point else unit.key
                ref = f"{provision.document}/{key}"
                label = _part_label(unit, [point] if point else [])
                spans.append(_Span(start, len(text), ref, label, provision.key))
        text += "\n"
    return text, spans


def _held(spans: Sequence[_Span], start: int, end: int) -> list[_Span]:
    """The spans a chunk holds at least half of, or the one it holds most of."""

    def shared(span: _Span) -> int:
        return min(end, span.end) - max(start, span.start)

    needed = config.FIXED_CHUNK_MIN_SHARE
    held = [s for s in spans if shared(s) >= needed * min(s.end - s.start, end - start)]
    return held or [max(spans, key=shared)]


def fixed_passages(provisions: Sequence[Provision]) -> list[Passage]:
    """The same text cut every 1,000 characters, with the paragraphs each chunk mostly holds."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.FIXED_CHUNK_CHARS,
        chunk_overlap=config.FIXED_CHUNK_OVERLAP,
        add_start_index=True,
    )
    passages = []
    for document in dict.fromkeys(provision.document for provision in provisions):
        text, spans = _running_text([item for item in provisions if item.document == document])
        for number, chunk in enumerate(splitter.create_documents([text])):
            start = chunk.metadata["start_index"]
            held = _held(spans, start, start + len(chunk.page_content))
            passages.append(
                Passage(
                    id=f"{document}/chunk_{number}",
                    document=document,
                    provision=held[0].provision,
                    label=", ".join(span.label for span in held),
                    heading=config.DOCUMENTS[document]["title"],
                    text=chunk.page_content,
                    refs=tuple(span.ref for span in held),
                )
            )
    return passages
