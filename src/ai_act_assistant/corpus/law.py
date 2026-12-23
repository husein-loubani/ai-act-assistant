"""
Read the consolidated AI Act from the XHTML of the EU Publications Office.

The consolidated text marks what an amendment changed: ▼M1 opens a changed passage and ▼B
returns to the original. A mark holds until the next one in reading order, also across the
borders of a list, so the reader walks the tree once and carries the current mark along.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field

from lxml import html
from lxml.html import HtmlElement

from ai_act_assistant import config
from ai_act_assistant.corpus.provisions import Line, Provision, sentence_case, squeeze

# What is left of "(1)" when the number is a link to a footnote.
EMPTY_BRACKETS = re.compile(r"\s*\(\s*\)")
PROVISION_ID = re.compile(r"(art|anx)_[0-9IVXa-z]+$")
# Annexes write some numbers as text: "3.1. The application shall include:".
WRITTEN_NUMBER = re.compile(r"(\d+(?:\.\d+)*\.)\s+(?=\S)")
BLOCKS = {"p", "div", "table"}


def _classes(element: HtmlElement) -> set[str]:
    return set((element.get("class") or "").split())


def _text(element: HtmlElement) -> str:
    """The words of an element: footnote numbers go, other raised numbers become exponents."""
    parts = []

    def collect(node: HtmlElement) -> None:
        # A footnote number is a link around a superscript.
        is_note = node.tag == "a" and node.find(".//span[@class='superscript']") is not None
        if not is_note:
            parts.append("^" if "superscript" in _classes(node) else "")
            parts.append(node.text or "")
            for child in node:
                if isinstance(child.tag, str):
                    collect(child)
                parts.append(child.tail or "")

    collect(element)
    return squeeze(EMPTY_BRACKETS.sub("", "".join(parts)))


@dataclass
class _Reader:
    """Collects the lines of one provision while the amendment mark moves along."""

    amended: bool = False
    lines: list[Line] = field(default_factory=list)

    def mark(self, element: HtmlElement) -> None:
        self.amended = config.LAW_AMENDED_BY in "".join(element.xpath("./a/@title"))

    def add(self, text: str, label: str, depth: int, *, heading: bool = False) -> None:
        number = None if label or heading or depth else WRITTEN_NUMBER.match(text)
        if number:
            label, text = number[1], text[number.end() :]
        if re.search(r"\w", text):
            self.lines.append(Line(text, label, depth, self.amended, heading))

    def labeled(self, content: HtmlElement, label: str, depth: int) -> None:
        """Read the content of a numbered paragraph or point; its first line takes the label."""
        before = len(self.lines)
        if not any(child.tag in BLOCKS for child in content):
            self.add(_text(content), label, depth)
            return
        if squeeze(content.text or ""):
            self.add(squeeze(content.text), label, depth)
        for child in content:
            taken = len(self.lines) > before
            self.read(child, "" if taken else label, depth)

    def read(self, element: HtmlElement, label: str = "", depth: int = 0) -> None:
        if not isinstance(element.tag, str):
            return
        classes = _classes(element)
        if "modref" in classes:
            self.mark(element)
        elif classes & {"title-article-norm", "eli-title", "title-annex-1", "title-annex-2"}:
            return
        elif any(name.startswith("title-gr-seq") for name in classes):
            self.add(_text(element), "", 0, heading=True)
        elif "grid-list" in classes:
            number, content = element.xpath("./div")[:2]
            self.labeled(content, _text(number), depth + 1)
        elif element.tag == "table":
            for row in element.iter("tr"):
                self.add(": ".join(filter(None, map(_text, row.iter("td")))), "", depth)
        elif numbers := element.xpath("./span[@class='no-parag']"):
            content = numbers[0].getnext()
            self.labeled(content, _text(numbers[0]), depth)
        elif element.tag == "div" and any(child.tag in BLOCKS for child in element):
            self.labeled(element, label, depth)
        elif element.tag in BLOCKS:
            self.add(_text(element), label, depth)


def _division(element: HtmlElement) -> tuple[str, ...]:
    """The chapter and section around an article, from the outside in."""
    names = []
    for parent in element.iterancestors("div"):
        number = parent.xpath("./p[@class='title-division-1']")
        title = parent.xpath(
            "./p[@class='title-division-2'] | ./div[@class='eli-title']"
            "/p[@class='title-division-2']"
        )
        if number and title:
            kind, _, count = _text(number[0]).partition(" ")
            names.append(f"{kind.capitalize()} {count}: {sentence_case(_text(title[0]))}")
    return tuple(reversed(names))


def _titles(element: HtmlElement) -> tuple[str, str]:
    if element.get("id").startswith("art_"):
        name = _text(element.xpath("./p[@class='title-article-norm']")[0])
        titles = element.xpath("./div[@class='eli-title']/p")
        # The published text has a stray quotation mark at the end of the title of Article 1.
        return name, _text(titles[0]).removesuffix("'") if titles else ""
    first = [_text(item) for item in element.xpath("./p[@class='title-annex-1']")]
    rest = first[1:] + [_text(item) for item in element.xpath("./p[@class='title-annex-2']")]
    return first[0].replace("ANNEX", "Annex"), " ".join(rest)


def _provisions(root: HtmlElement) -> Iterator[Provision]:
    reader = _Reader()
    for element in root.iter("div", "p"):
        inside = any(PROVISION_ID.match(a.get("id") or "") for a in element.iterancestors("div"))
        if inside:
            continue
        if "modref" in _classes(element):
            reader.mark(element)
        elif PROVISION_ID.match(element.get("id") or ""):
            reader.lines = []
            for child in element:
                reader.read(child)
            name, title = _titles(element)
            yield Provision(
                document=config.LAW,
                key=element.get("id"),
                name=name,
                title=title,
                division=_division(element),
                lines=tuple(reader.lines),
            )


def read_law(page: bytes) -> list[Provision]:
    """Every article and annex of the consolidated text, in order."""
    return list(_provisions(html.fromstring(page, parser=html.HTMLParser(encoding="utf-8"))))
