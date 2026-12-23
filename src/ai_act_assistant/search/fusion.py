"""
Join several rankings into one (reciprocal rank fusion, Cormack et al., 2009).

The scores of two search methods have different scales and cannot be added. Their ranks can:
every list gives a passage 1 / (60 + rank), so a passage that several lists place well
beats one that a single list places first.
"""

from __future__ import annotations

from collections.abc import Sequence

from ai_act_assistant import config


def fuse(rankings: Sequence[Sequence[str]]) -> list[str]:
    scores: dict[str, float] = {}
    best: dict[str, int] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1 / (config.FUSION_CONSTANT + rank)
            best[item] = min(best.get(item, rank), rank)
    # Equal scores: the passage some list placed higher goes first.
    return sorted(scores, key=lambda item: (-scores[item], best[item]))
