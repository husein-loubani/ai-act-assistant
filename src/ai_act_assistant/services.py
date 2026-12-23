"""Build the parts of the app from the settings and the environment."""

from __future__ import annotations

import os

from ai_act_assistant import config
from ai_act_assistant.corpus import Corpus
from ai_act_assistant.ledger import SpendLedger
from ai_act_assistant.openrouter import OpenRouter
from ai_act_assistant.search.embeddings import ServiceEmbeddings
from ai_act_assistant.search.index import PassageIndex
from ai_act_assistant.search.searcher import Searcher


def database_url() -> str:
    return os.environ.get(config.DATABASE_URL_ENV, config.DATABASE_URL)


def build_ledger() -> SpendLedger:
    return SpendLedger(config.LEDGER_PATH, limits=config.SPEND_LIMITS)


def build_service(ledger: SpendLedger) -> OpenRouter:
    return OpenRouter(os.environ.get(config.OPENROUTER_KEY_ENV, ""), ledger)


def collection_name(corpus: Corpus, splitting: str = config.SPLITTING) -> str:
    """Another text, another way to divide it or another model is another collection."""
    return f"{splitting}-{corpus.version}-{config.EMBEDDING_MODEL}"


def build_searcher(corpus: Corpus, service: OpenRouter) -> Searcher:
    index = PassageIndex(database_url(), collection_name(corpus))

    def rerank(question: str, documents: list[str]) -> list[tuple[int, float]]:
        return service.rerank(question, documents, model=config.RERANK_MODEL)

    return Searcher(corpus, index, ServiceEmbeddings(service), rerank)
