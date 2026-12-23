"""
Find the passages for a question: by reference, by meaning and by words, joined into one list.

Each way fails where another works. Meaning finds "mood tracker at the office" under emotion
recognition but confuses neighboring paragraphs; words find "Annex III" and rare terms but
no paraphrase; a reference in the question needs no search at all.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from langchain_core.embeddings import Embeddings

from ai_act_assistant import config
from ai_act_assistant.corpus import Corpus
from ai_act_assistant.corpus.passages import Passage
from ai_act_assistant.ledger import BudgetError
from ai_act_assistant.openrouter import ServiceError
from ai_act_assistant.search.fusion import fuse
from ai_act_assistant.search.index import IndexUnavailableError, PassageIndex
from ai_act_assistant.search.lexical import LexicalIndex
from ai_act_assistant.search.references import find_references

Reranker = Callable[[str, list[str]], list[tuple[int, float]]]
BY_REFERENCE, BY_MEANING, BY_WORDS = "reference", "meaning", "words"


@dataclass(frozen=True)
class SearchRequest:
    question: str
    # Other phrasings of the question, written by the query translation.
    variants: tuple[str, ...] = ()
    # Provisions the translation named, beside those the question itself names.
    references: tuple[str, ...] = ()
    documents: tuple[str, ...] = ()


@dataclass(frozen=True)
class SearchSettings:
    count: int = config.SEARCH_COUNT
    meaning: bool = True
    words: bool = True
    references: bool = True
    rerank: bool = config.RERANK
    # Results reserved for the law, the others for the guidelines. Without the split (None) the
    # guidelines, which are twice as long and use the words of everyday questions, push the
    # law out of the results.
    law_count: int | None = config.LAW_COUNT


DEFAULTS = SearchSettings()


@dataclass(frozen=True)
class Hit:
    passage: Passage
    # The ways that found the passage: reference, meaning, words.
    found_by: tuple[str, ...]


@dataclass(frozen=True)
class SearchResult:
    hits: tuple[Hit, ...]
    # What did not work, in words for the user.
    notice: str = ""


class Searcher:
    def __init__(
        self,
        corpus: Corpus,
        index: PassageIndex,
        embeddings: Embeddings,
        rerank: Reranker | None = None,
    ) -> None:
        self.corpus = corpus
        self.index = index
        self.embeddings = embeddings
        self.rerank = rerank
        passages = corpus.passages
        self._lexical = LexicalIndex([p.id for p in passages], [p.content for p in passages])

    def _embed(self, texts: Sequence[str]) -> list[list[float]]:
        together = getattr(self.embeddings, "embed_queries", None)
        if together:
            return together(list(texts))
        return [self.embeddings.embed_query(text) for text in texts]

    def _by_meaning(
        self, vectors: Sequence[Sequence[float]], documents: Sequence[str]
    ) -> list[list[str]]:
        return [
            self.index.search(vector, config.SEARCH_CANDIDATES, documents=documents)
            for vector in vectors
        ]

    def _by_words(self, texts: Sequence[str], documents: Sequence[str]) -> list[list[str]]:
        allowed = None
        if documents:
            allowed = {p.id for p in self.corpus.passages if p.document in documents}
        return [
            self._lexical.search(text, config.SEARCH_CANDIDATES, allowed=allowed) for text in texts
        ]

    def _by_reference(
        self, references: Sequence[str], question: str, vector: Sequence[float] | None
    ) -> list[str]:
        """The passages of each named provision, those closest to the question first."""
        found: list[str] = []
        for reference in references:
            ids = [passage.id for passage in self.corpus.holding(reference)]
            limit = config.REFERENCE_COUNT
            if vector is not None:
                ids = self.index.search(vector, limit, ids=ids)
            else:
                ranked = self._lexical.search(question, limit, allowed=set(ids))
                ids = [*ranked, *(item for item in ids if item not in ranked)]
            found += [item for item in ids[:limit] if item not in found]
        return found

    def _reranked(self, question: str, rankings: Sequence[Sequence[str]]) -> list[list[str]]:
        """Every ranking in the order of the reranker, which reads all of them in one request."""
        share = config.RERANK_CANDIDATES // len(rankings)
        candidates = [item for ranking in rankings for item in ranking[:share]]
        if not candidates:
            return [list(ranking) for ranking in rankings]
        contents = [self.corpus.by_id[item].content for item in candidates]
        order = [candidates[position] for position, _ in self.rerank(question, contents)]
        return [[item for item in order if item in ranking] for ranking in rankings]

    def _groups(
        self, request: SearchRequest, settings: SearchSettings
    ) -> list[tuple[tuple[str, ...], int]]:
        """The documents to search together, with the number of places each group has.

        A choice of documents decides which guidelines are read. It never leaves out the law,
        because a guideline explains a rule and the law contains it.
        """
        everything = tuple(name for name in config.DOCUMENTS if name != config.LAW)
        guidelines = tuple(name for name in request.documents or everything if name != config.LAW)
        if settings.law_count is None or not guidelines:
            return [((config.LAW, *guidelines), settings.count)]
        return [
            ((config.LAW,), settings.law_count),
            (guidelines, settings.count - settings.law_count),
        ]

    def search(self, request: SearchRequest, settings: SearchSettings = DEFAULTS) -> SearchResult:
        texts = list(dict.fromkeys([request.question, *request.variants]))
        vectors: list[list[float]] = []
        notice = ""
        if settings.meaning:
            try:
                vectors = self._embed(texts)
                if not self.index.count():
                    raise IndexUnavailableError("The index is empty.")
            except (IndexUnavailableError, ServiceError, BudgetError):
                vectors = []
                notice = "Searched by words only, because the search by meaning is not available."
        named: list[str] = []
        if settings.references:
            references = [*find_references(request.question), *request.references]
            vector = vectors[0] if vectors else None
            named = self._by_reference(list(dict.fromkeys(references)), request.question, vector)
        ways: dict[str, set[str]] = {BY_REFERENCE: set(named), BY_MEANING: set(), BY_WORDS: set()}
        chosen: list[str] = []
        rest: list[str] = []
        groups = self._groups(request, settings)
        rankings: list[list[str]] = []
        for documents, _ in groups:
            meaning = self._by_meaning(vectors, documents)
            by_words = self._by_words(texts, documents) if settings.words or notice else []
            ways[BY_MEANING].update(*meaning)
            ways[BY_WORDS].update(*by_words)
            rankings.append(fuse([*meaning, *by_words]))
        if settings.rerank and self.rerank:
            try:
                rankings = self._reranked(request.question, rankings)
            except (ServiceError, BudgetError):
                notice = notice or "The results were not sorted a second time."
        for (documents, places), ranking in zip(groups, rankings, strict=True):
            ranked = [item for item in ranking if item not in named]
            taken = sum(self._belongs(item, documents) for item in named)
            free = max(places - taken, 0)
            chosen += ranked[:free]
            rest += ranked[free:]
        order = [*named, *chosen, *rest][: settings.count]
        hits = [
            Hit(self.corpus.by_id[item], tuple(way for way, ids in ways.items() if item in ids))
            for item in order
        ]
        return SearchResult(tuple(hits), notice)

    def _belongs(self, item: str, documents: Sequence[str]) -> bool:
        return self.corpus.by_id[item].document in documents
