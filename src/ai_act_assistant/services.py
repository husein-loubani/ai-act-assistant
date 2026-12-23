"""Build the parts of the app from the settings and the environment."""

from __future__ import annotations

import os
from collections.abc import Sequence

import httpx

from ai_act_assistant import config
from ai_act_assistant.assistant import Assistant
from ai_act_assistant.corpus import Corpus
from ai_act_assistant.corpus.sources import LawStatus, latest_law
from ai_act_assistant.guard import Guard, chat_model_guard, decision_model
from ai_act_assistant.ledger import SpendLedger
from ai_act_assistant.models import build_chat_model
from ai_act_assistant.openrouter import OpenRouter
from ai_act_assistant.query import Translator
from ai_act_assistant.search.embeddings import ServiceEmbeddings
from ai_act_assistant.search.index import PassageIndex
from ai_act_assistant.search.searcher import Searcher
from ai_act_assistant.tools.toolbox import Toolbox


def database_url() -> str:
    return os.environ.get(config.DATABASE_URL_ENV, config.DATABASE_URL)


def build_ledger() -> SpendLedger:
    return SpendLedger(config.LEDGER_PATH, limits=config.SPEND_LIMITS)


def build_service(ledger: SpendLedger) -> OpenRouter:
    return OpenRouter(os.environ.get(config.OPENROUTER_KEY_ENV, ""), ledger)


def collection_name(corpus: Corpus, splitting: str = config.SPLITTING) -> str:
    """Another text, another way to divide it or another model is another collection."""
    return f"{splitting}-{corpus.version}-{config.EMBEDDING_MODEL}"


def build_searcher(
    corpus: Corpus, service: OpenRouter, splitting: str = config.SPLITTING
) -> Searcher:
    index = PassageIndex(database_url(), collection_name(corpus, splitting))

    def rerank(question: str, documents: list[str]) -> list[tuple[int, float]]:
        return service.rerank(question, documents, model=config.RERANK_MODEL)

    return Searcher(corpus, index, ServiceEmbeddings(service), rerank)


def build_guard(service: OpenRouter, ledger: SpendLedger) -> Guard:
    backup = build_chat_model(config.GUARD_BACKUP_MODEL, ledger, max_tokens=config.SHORT_MAX_TOKENS)
    return Guard(decision_model(service), chat_model_guard(backup))


def build_translator(ledger: SpendLedger, kinds: Sequence[str] = config.TRANSLATIONS) -> Translator:
    model = build_chat_model(config.TRANSLATE_MODEL, ledger, max_tokens=config.SHORT_MAX_TOKENS)
    return Translator(model, kinds)


def build_assistant(corpus: Corpus, ledger: SpendLedger) -> Assistant:
    service = build_service(ledger)
    return Assistant(
        toolbox=Toolbox(corpus, build_searcher(corpus, service)),
        guard=build_guard(service, ledger),
        translator=build_translator(ledger),
        ledger=ledger,
        build_model=lambda model_id: build_chat_model(
            model_id, ledger, max_tokens=config.ANSWER_MAX_TOKENS
        ),
    )


def check_law() -> LawStatus:
    with httpx.Client(timeout=config.SERVICE_TIMEOUT_S) as client:
        return latest_law(client)
