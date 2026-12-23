"""What the endpoints share: the knowledge base, the assistant, the logs and the store."""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from ai_act_assistant import config
from ai_act_assistant.api.store import ConversationStore
from ai_act_assistant.assistant import Assistant
from ai_act_assistant.corpus import Corpus
from ai_act_assistant.corpus.sources import LawStatus, SourceError
from ai_act_assistant.kept import KeptAnswers
from ai_act_assistant.ledger import SpendLedger
from ai_act_assistant.monitor import TurnLog
from ai_act_assistant.search.index import IndexUnavailableError
from ai_act_assistant.services import build_assistant, build_ledger, check_law, database_url


@dataclass
class Services:
    corpus: Corpus
    assistant: Assistant
    ledger: SpendLedger
    log: TurnLog
    check_law: Callable[[], LawStatus]
    kept: KeptAnswers
    store: ConversationStore = field(default_factory=ConversationStore)
    _law_status: tuple[float, LawStatus] | None = None

    def law_status(self) -> LawStatus | None:
        """Asked once a day. A failed request is not remembered, so the next one tries again."""
        known = self._law_status
        if known and time.monotonic() - known[0] < config.LAW_CHECK_EVERY_S:
            return known[1]
        try:
            status = self.check_law()
        except SourceError:
            return None
        self._law_status = (time.monotonic(), status)
        return status

    def forget_law_status(self) -> None:
        self._law_status = None

    def search_ready(self) -> bool:
        index = getattr(self.assistant.toolbox.searcher, "index", None)
        try:
            return bool(index and index.count())
        except IndexUnavailableError:
            return False


def has_key() -> bool:
    return bool(os.environ.get(config.OPENROUTER_KEY_ENV))


@lru_cache(maxsize=1)
def _build() -> Services:
    corpus = Corpus.load(config.CORPUS_PATH)
    ledger = build_ledger()
    return Services(
        corpus=corpus,
        assistant=build_assistant(corpus, ledger),
        ledger=ledger,
        log=TurnLog(config.TURN_LOG_PATH),
        check_law=check_law,
        kept=KeptAnswers(database_url()),
    )


_one_build = threading.Lock()


def services() -> Services:
    """Built on the first request; the tests put their own in its place.

    A page sends several requests at once, and `lru_cache` alone would let each of the first
    ones build its own set, with its own conversations.
    """
    with _one_build:
        return _build()


SharedDep = Annotated[Services, Depends(services)]
