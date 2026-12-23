"""
The three OpenRouter services that are not chat: embeddings, reranking and decisions.

Chat models go through LangChain (models.py). These three have no LangChain integration for
OpenRouter, so this client sends the requests itself, repeats those that failed because a
service was busy, and writes every price into the ledger.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence

import httpx
import numpy as np

from ai_act_assistant import config
from ai_act_assistant.ledger import SpendLedger

BUSY = {408, 429, 500, 502, 503, 504, 524, 529}
MESSAGES = {
    401: "The OpenRouter key is missing or not valid.",
    402: "The OpenRouter account has no credit left.",
    403: "OpenRouter refused the request for this key.",
}


class ServiceError(RuntimeError):
    """A model service failed; the message is written for the user."""


class OpenRouter:
    def __init__(
        self,
        key: str,
        ledger: SpendLedger,
        *,
        transport: httpx.BaseTransport | None = None,
        wait: Callable[[float], None] = time.sleep,
    ) -> None:
        self.ledger = ledger
        self._wait = wait
        self._client = httpx.Client(
            base_url=config.OPENROUTER_BASE_URL,
            headers={"Authorization": f"Bearer {key}"},
            timeout=config.SERVICE_TIMEOUT_S,
            transport=transport,
        )

    def _post(self, path: str, body: dict) -> dict:
        self.ledger.check(byok=False)
        request = {**body, "provider": config.PROVIDER_PREFERENCES}
        status = None
        for attempt in range(config.SERVICE_ATTEMPTS):
            if attempt:
                self._wait(config.SERVICE_WAIT_S * 2 ** (attempt - 1))
            try:
                response = self._client.post(path, json=request)
            except httpx.HTTPError:
                continue
            status = response.status_code
            if response.is_success:
                result = response.json()
                cost = (result.get("usage") or {}).get("cost") or 0.0
                self.ledger.record(body["model"], cost, byok=False)
                return result
            if status not in BUSY:
                break
        raise ServiceError(MESSAGES.get(status, f"{body['model']} is not available right now."))

    def embed(self, texts: Sequence[str], *, model: str) -> np.ndarray:
        """One vector of length 1 per text."""
        rows: list[list[float]] = []
        for start in range(0, len(texts), config.EMBEDDING_BATCH):
            batch = list(texts[start : start + config.EMBEDDING_BATCH])
            result = self._post("/embeddings", {"model": model, "input": batch})
            data = sorted(result.get("data") or [], key=lambda row: row["index"])
            if len(data) != len(batch):
                raise ServiceError(f"{model} did not return a vector for every text.")
            rows += [row["embedding"] for row in data]
        vectors = np.asarray(rows, dtype=np.float32)
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)

    def rerank(
        self, query: str, documents: Sequence[str], *, model: str
    ) -> list[tuple[int, float]]:
        """Positions of the documents with their scores, best first."""
        body = {"model": model, "query": query, "documents": list(documents)}
        rows = self._post("/rerank", body)["results"]
        found = [(row["index"], row["relevance_score"]) for row in rows]
        return sorted(found, key=lambda row: -row[1])

    def decide(self, state: list[dict], question: dict, *, model: str) -> dict[str, float]:
        """The probability of every option of one question about a conversation."""
        body = {"model": model, "state": state, "questions": {"kind": question}}
        return self._post("/decisions", body)["answers"]["kind"]["probabilities"]
