"""
What every turn took and how it ended, for the usage page.

The log answers how fast, how expensive and how reliable the app is. It never holds a
question or an answer, so it can stay on the disk.
"""

from __future__ import annotations

import json
import statistics
import threading
import time
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from ai_act_assistant.events import Done, Refused


class TurnLog:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()

    def _write(self, outcome: str, turn_id: str, **values: object) -> None:
        entry = {"at": time.time(), "outcome": outcome, "turn": turn_id, **values}
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(entry) + "\n")

    def answered(self, turn_id: str, done: Done, *, tools: Sequence[str]) -> None:
        self._write(
            "answered",
            turn_id,
            model=done.model,
            seconds=round(done.seconds, 2),
            cost_usd=done.cost_usd,
            input_tokens=done.input_tokens,
            cached_tokens=done.cached_tokens,
            output_tokens=done.output_tokens,
            tools=list(tools),
            cited=len(done.cited),
            problems=len(done.problems),
        )

    def refused(self, turn_id: str, refused: Refused) -> None:
        self._write("refused", turn_id, kind=refused.kind, cost_usd=refused.cost_usd)

    def failed(self, turn_id: str) -> None:
        self._write("failed", turn_id)

    def feedback(self, turn_id: str, *, helpful: bool) -> None:
        self._write("feedback", turn_id, helpful=helpful)

    def entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]

    def summary(self) -> dict:
        entries = self.entries()
        answers = [entry for entry in entries if entry["outcome"] == "answered"]
        outcomes = Counter(entry["outcome"] for entry in entries)
        seconds = [entry["seconds"] for entry in answers]
        costs = [entry["cost_usd"] for entry in answers]
        votes = {e["turn"]: e["helpful"] for e in entries if e["outcome"] == "feedback"}
        read = sum(entry["input_tokens"] for entry in answers)
        return {
            "answered": outcomes["answered"],
            "refused": outcomes["refused"],
            "failed": outcomes["failed"],
            "median_seconds": statistics.median(seconds) if seconds else None,
            "slowest_seconds": max(seconds, default=None),
            "cost_per_answer_usd": statistics.mean(costs) if costs else None,
            "cached_share": sum(e["cached_tokens"] for e in answers) / read if read else None,
            "with_problems": sum(entry["problems"] > 0 for entry in answers),
            "tools": dict(Counter(name for entry in answers for name in entry["tools"])),
            "models": dict(Counter(entry["model"] for entry in answers)),
            "helpful": sum(votes.values()),
            "not_helpful": sum(not vote for vote in votes.values()),
        }
