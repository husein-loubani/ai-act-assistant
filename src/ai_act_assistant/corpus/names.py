"""Keys such as "art_5.1.f": how they are written for people, and which ones a text has."""

from __future__ import annotations

import re

from ai_act_assistant.corpus.provisions import Provision

SECTION_NAME = re.compile(r"(?:Section\s+)?([A-Z]|\d+)\b")
BULLET = "•"


def bare(label: str) -> str:
    """A label without its brackets and dots: "(ba)" is "ba"."""
    return label.strip("().‘’ ")


def is_own_number(label: str) -> bool:
    """False for bullets, and for numbers in quotation marks: those belong to another law."""
    return bool(label) and label != BULLET and not label.startswith("‘")


def line_keys(provision: Provision) -> list[str]:
    """The key of the numbered part each line belongs to."""
    keys = []
    section: list[str] = []
    path: list[tuple[int, str]] = []
    for line in provision.lines:
        named = SECTION_NAME.match(line.text) if line.heading else None
        if named:
            section, path = [named[1]], []
        elif is_own_number(line.label):
            path = [part for part in path if part[0] < line.depth] + [
                (line.depth, bare(line.label))
            ]
        else:
            path = [part for part in path if part[0] <= line.depth]
        numbers = [number for _, number in path]
        # "3.1" already says that it is in section 3.
        repeats = bool(section and numbers) and numbers[0].startswith(f"{section[0]}.")
        keys.append(".".join([provision.key, *([] if repeats else section), *numbers]))
    return keys


def provision_keys(provision: Provision) -> set[str]:
    """The key of the provision and of every numbered part inside it."""
    return {provision.key, *line_keys(provision)}


def provision_name(reference: str) -> str:
    head, *parts = reference.split(".")
    kind, _, number = head.partition("_")
    if kind == "art":
        name = f"Article {number}" + (f"({parts[0]})" if parts else "")
        return name + (f", point {''.join(f'({part})' for part in parts[1:])}" if parts[1:] else "")
    name = f"Annex {number}"
    if parts and parts[0].isupper():
        name += f", Section {parts.pop(0)}"
    if parts:
        name += f", point {parts[0]}" + "".join(f"({part})" for part in parts[1:])
    return name
