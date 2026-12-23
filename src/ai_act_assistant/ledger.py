"""
What every model call cost, kept apart from what was said in it.

The ledger holds one line per call with the time, the model, the price and who was billed,
and never any text, so conversations stay off the disk while the spending limit works.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Mapping
from pathlib import Path


class BudgetError(RuntimeError):
    """The spending limit is reached, so nothing more is sent."""


class SpendLedger:
    """Append-only JSON lines at `path`, or a list in memory when there is no path.

    `byok` ("bring your own key") calls are billed to the user's Anthropic account, all
    others to the OpenRouter balance, so each has a limit of its own. The file is read again
    on every question, because the app and an evaluation are two processes with one budget.
    """

    def __init__(
        self, path: Path | None = None, *, limits: Mapping[bool, float] | None = None
    ) -> None:
        self.path = path
        self.limits = dict(limits or {})
        self._memory: list[dict] = []
        self._lock = threading.Lock()

    def record(
        self, model_id: str, cost_usd: float, *, byok: bool, at: float | None = None
    ) -> None:
        moment = time.time() if at is None else at
        entry = {"at": moment, "model_id": model_id, "cost_usd": cost_usd, "byok": byok}
        with self._lock:
            if self.path is None:
                self._memory.append(entry)
                return
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # One short write in append mode, so two processes cannot interleave a line.
            with self.path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(entry) + "\n")

    def entries(self) -> list[dict]:
        if self.path is None:
            return list(self._memory)
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]

    def spent(self, *, byok: bool, since: float = 0.0) -> float:
        return sum(
            entry["cost_usd"]
            for entry in self.entries()
            if entry["byok"] is byok and entry["at"] >= since
        )

    def check(self, *, byok: bool) -> None:
        limit = self.limits.get(byok)
        if limit is not None and self.spent(byok=byok) >= limit:
            payer = "Claude" if byok else "OpenRouter"
            raise BudgetError(f"The {payer} spending limit of ${limit:.2f} is reached.")
