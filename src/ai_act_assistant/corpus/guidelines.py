"""
Read the Commission guidelines from their PDFs, one numbered paragraph at a time.

A PDF knows no paragraphs, only pieces of text with a font and a place. Three properties of
these documents bring the structure back: body text has one size and footnotes are smaller,
section headings are bold and numbered, and paragraphs count up through the whole document,
so "(2) AI Act" at the start of a line is a reference when paragraph 11 came before it.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from io import BytesIO

from pypdf import PageObject, PdfReader

from ai_act_assistant import config
from ai_act_assistant.corpus.provisions import Line, Provision, sentence_case, squeeze

PARAGRAPH = re.compile(r"\((\d{1,3})\)\s*(.*)")
HEADING = re.compile(r"((?:[IVX]+|[A-Z]|[A-Z]?\.?\d+(?:\.\d+)*)\.|\d+(?:\.\d+)+|[a-z]\))\s+\S")
SMALL_HEADING_LEVEL = 9
BULLET = re.compile(r"[-–•·▪]\s+(.*)")
EXAMPLE = re.compile(r"(For example|Examples?|Assessment)\b")

EXPONENT = re.compile(r"\s*\d{1,2}\s*")
BASE_TEN = re.compile(r"\b10\s*$")
PAGE_NUMBER = re.compile(r"\s*(\d{1,3}|[IVX]+)\s*")
# The text of a piece, its height in points, and whether it is bold.
Fragment = tuple[str, float, bool]


@dataclass(frozen=True)
class PdfLine:
    text: str
    page: int
    bold: bool = False


@dataclass(frozen=True)
class Paragraph:
    number: int
    page: int
    lines: tuple[Line, ...]
    sections: tuple[str, ...]


def _fragments(page: PageObject) -> list[Fragment]:
    found = []

    def visit(text: str, matrix: list, text_matrix: list, font: dict | None, size: float) -> None:
        height = abs(text_matrix[3] * matrix[3]) * size
        found.append((text, height, "Bold" in str((font or {}).get("/BaseFont"))))

    page.extract_text(visitor_text=visit)
    return found


def body_lines(pages: Sequence[Sequence[Fragment]]) -> list[PdfLine]:
    """Lines of body text: page numbers, footnotes and the marks that point to them are left out.

    A small number after "10" is an exponent, not a footnote: "10^25 FLOP" is a threshold of
    the law, and without the exponent it would say 10.
    """
    sizes: Counter[float] = Counter()
    for text, size, _ in (fragment for page in pages for fragment in page):
        sizes[round(size, 1)] += len(text.strip())
    body = sizes.most_common(1)[0][0]
    lines = []
    for number, fragments in enumerate(pages, start=1):
        current, first_bold, at_top = "", None, True
        for text, size, bold in [*fragments, ("\n", body, False)]:
            smallest = body * (config.HEADING_SIZE_SHARE if bold else config.FOOTNOTE_SIZE_SHARE)
            for piece in re.split(r"(\n)", text):
                if piece == "\n":
                    if current.strip() and not (at_top and PAGE_NUMBER.fullmatch(current)):
                        lines.append(PdfLine(squeeze(current), number, bool(first_bold)))
                    at_top = at_top and not current.strip()
                    current, first_bold = "", None
                elif not piece.strip():
                    current += piece
                elif size >= smallest:
                    first_bold = bold if first_bold is None else first_bold
                    current += piece
                elif EXPONENT.fullmatch(piece) and BASE_TEN.search(current):
                    current = f"{current.rstrip()}^{piece.strip()} "
    return lines


def pdf_lines(content: bytes) -> list[PdfLine]:
    return body_lines([_fragments(page) for page in PdfReader(BytesIO(content)).pages])


def _level(number: str) -> int:
    """Roman numerals are the outer level, then 1., 2.1., 2.1.1. and at last a), b)."""
    if number.endswith(")"):
        return SMALL_HEADING_LEVEL
    return len([part for part in number.strip(".").split(".") if part.isdigit()])


def _join(pieces: Iterable[str]) -> str:
    """Lines as running text; a line that ends in a hyphen continues its word."""
    text = ""
    for piece in pieces:
        text += piece if text.endswith("-") or not text else f" {piece}"
    return squeeze(text)


@dataclass
class _Block:
    """A growing line of a paragraph."""

    pieces: list[str]
    label: str = ""
    heading: bool = False

    def line(self) -> Line:
        return Line(_join(self.pieces), self.label, int(bool(self.label)), heading=self.heading)


class _Outline:
    """The sections open at this point of the document."""

    def __init__(self) -> None:
        self._open: list[tuple[int, str, list[str]]] = []

    def start(self, number: str, words: str) -> None:
        self.close(_level(number))
        self._open.append((_level(number), number, [words]))

    def extend(self, words: str) -> None:
        self._open[-1][2].append(words)

    def close(self, level: int) -> None:
        self._open = [item for item in self._open if item[0] < level]

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(f"{number} {sentence_case(_join(words))}" for _, number, words in self._open)


def read_paragraphs(lines: Sequence[PdfLine]) -> list[Paragraph]:
    found: list[tuple[int, int, tuple[str, ...], list[_Block]]] = []
    outline = _Outline()
    in_heading = False
    # A small heading opens a section when a paragraph follows, else a part of the paragraph.
    small: _Block | None = None
    for line in lines:
        heading = HEADING.match(line.text) if line.bold else None
        opened = PARAGRAPH.match(line.text)
        if heading:
            outline.start(heading[1], line.text[len(heading[1]) :].strip())
            in_heading = True
            small = _Block([line.text], heading=True) if heading[1].endswith(")") else None
        elif opened and int(opened[1]) > (found[-1][0] if found else 0):
            found.append((int(opened[1]), line.page, outline.names, [_Block([opened[2]])]))
            in_heading, small = False, None
        elif in_heading and line.bold:
            outline.extend(line.text)
            if small:
                small.pieces.append(line.text)
        elif found and (small or not in_heading):
            blocks = found[-1][3]
            if small:
                outline.close(SMALL_HEADING_LEVEL)
                blocks.append(small)
                in_heading, small = False, None
            bullet = BULLET.match(line.text)
            if bullet:
                blocks.append(_Block([bullet[1]], label="•"))
            elif blocks[-1].heading or EXAMPLE.match(line.text):
                blocks.append(_Block([line.text]))
            else:
                blocks[-1].pieces.append(line.text)
    return [
        Paragraph(number, page, tuple(block.line() for block in blocks), sections)
        for number, page, sections, blocks in found
    ]


def read_guidelines(document: str, files: Sequence[bytes]) -> list[Provision]:
    """The paragraphs of a guideline that may be spread over several PDFs, in their order."""
    provisions = {}
    for position, content in enumerate(files):
        for paragraph in read_paragraphs(pdf_lines(content)):
            provisions[paragraph.number] = Provision(
                document=document,
                key=f"para_{paragraph.number}",
                name=f"paragraph {paragraph.number}",
                title=paragraph.sections[-1] if paragraph.sections else "",
                division=paragraph.sections,
                lines=paragraph.lines,
                page=paragraph.page,
                file=position,
            )
    return [provisions[number] for number in sorted(provisions)]
