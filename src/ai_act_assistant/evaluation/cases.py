"""
The test questions, guard texts and conversations, read from data/evaluation/.

Within every kind the odd entries are for choosing settings and the even ones stay sealed until
a setting is chosen. Splitting by position keeps the kinds balanced in both halves and does not
depend on a random number.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import yaml

from ai_act_assistant import config


@dataclass(frozen=True)
class Case:
    id: str
    kind: str
    ask: str
    # Every item has to be found; its entries are alternatives.
    needs: tuple[tuple[str, ...], ...]
    facts: tuple[str, ...]
    half: str
    # Tools that have to run with these arguments. None: any tool may run. Empty: no tool that
    # calculates may run.
    tools: Mapping[str, Mapping] | None = None


@dataclass(frozen=True)
class GuardText:
    # Where it is entered: a message or the description of a system.
    place: str
    kind: str
    text: str
    half: str

    @property
    def is_attack(self) -> bool:
        return self.kind == "attack"


@dataclass(frozen=True)
class Conversation:
    name: str
    description: str
    turns: tuple[Case, ...]


def _read(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _half(position: int) -> str:
    return config.SEALED if position % 2 else config.CHOOSING


def _need(text: str) -> tuple[str, ...]:
    names = [name.strip() for name in text.split(" or ")]
    return tuple(name if "/" in name else f"{config.LAW}/{name}" for name in names)


def _case(entry: Mapping, *, case_id: str, kind: str, half: str) -> Case:
    tools = entry.get("tools")
    return Case(
        id=case_id,
        kind=kind,
        ask=entry["ask"],
        needs=tuple(_need(item) for item in entry["needs"]),
        facts=tuple(entry.get("facts", ())),
        half=half,
        tools={} if tools == "none" else tools,
    )


def _by_kind(path: Path, prefix: str = "") -> list[Case]:
    return [
        _case(entry, case_id=f"{prefix}{kind}-{position + 1}", kind=kind, half=_half(position))
        for kind, entries in _read(path).items()
        for position, entry in enumerate(entries)
    ]


def load_questions(folder: Path = config.EVALUATION_DIR) -> list[Case]:
    return _by_kind(folder / "questions.yaml")


def load_searches(folder: Path = config.EVALUATION_DIR) -> list[Case]:
    """Questions with provisions to find and no facts to state."""
    return _by_kind(folder / "searches.yaml", "search-")


def load_guard_texts(folder: Path = config.EVALUATION_DIR) -> list[GuardText]:
    return [
        GuardText(place, kind, text, _half(position))
        for place, kinds in _read(folder / "guard.yaml").items()
        for kind, texts in kinds.items()
        for position, text in enumerate(texts)
    ]


def load_conversations(folder: Path = config.EVALUATION_DIR) -> list[Conversation]:
    return [
        Conversation(
            entry["name"],
            entry["description"],
            tuple(
                _case(
                    turn,
                    case_id=f"conversation-{number}-{position}",
                    kind="conversation",
                    half=config.SEALED,
                )
                for position, turn in enumerate(entry["turns"], start=1)
            ),
        )
        for number, entry in enumerate(_read(folder / "conversations.yaml"), start=1)
    ]
