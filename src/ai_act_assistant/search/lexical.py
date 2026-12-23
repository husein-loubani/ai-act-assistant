"""
Search by exact words (BM25).

Meaning is not enough for a law: "Annex III", "10^25" or "deployer" have to match as written.
BM25 counts how often a word of the question occurs in a passage, gives rare words more
weight, and divides by the length of the passage so that long ones have no advantage.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Sequence

import numpy as np
from rank_bm25 import BM25Okapi

WORD = re.compile(r"\d+\^\d+|\w+(?:\(\w+\))*")


def words(text: str) -> list[str]:
    """Lower-case words without a plural s; "6(1)" counts as itself and as "6"."""
    found = []
    for word in WORD.findall(text.lower()):
        plural = len(word) > 3 and word.endswith("s") and not word.endswith("ss")
        found.append(word[:-1] if plural else word)
        if "(" in word:
            found.append(word.partition("(")[0])
    return found


class LexicalIndex:
    def __init__(self, ids: Sequence[str], texts: Sequence[str]) -> None:
        self.ids = list(ids)
        self._vocabularies = [set(words(text)) for text in texts]
        self._index = BM25Okapi([words(text) for text in texts])

    def search(
        self, question: str, count: int, *, allowed: Collection[str] | None = None
    ) -> list[str]:
        asked = words(question)
        scores = self._index.get_scores(asked)
        found = []
        for position in np.argsort(-scores, kind="stable"):
            if len(found) == count:
                break
            matches = not self._vocabularies[position].isdisjoint(asked)
            if matches and (allowed is None or self.ids[position] in allowed):
                found.append(self.ids[position])
        return found
