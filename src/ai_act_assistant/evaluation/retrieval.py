"""Does the search bring the provisions that answer a question? Measured for each setting."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace

from ai_act_assistant import config
from ai_act_assistant.corpus.passages import Passage, covers
from ai_act_assistant.evaluation.cache import ResultCache
from ai_act_assistant.evaluation.cases import Case
from ai_act_assistant.query import Translator
from ai_act_assistant.search.embeddings import ServiceEmbeddings
from ai_act_assistant.search.searcher import DEFAULTS, Searcher, SearchRequest, SearchSettings


class StoredEmbeddings:
    """Embeddings of search texts on disk, because the settings share most of their texts."""

    def __init__(self, embeddings: ServiceEmbeddings, cache: ResultCache) -> None:
        self.embeddings = embeddings
        self.cache = cache

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.embeddings.embed_documents(texts)

    def embed_queries(self, texts: list[str]) -> list[list[float]]:
        inputs = {"model": self.embeddings.model, "texts": texts}
        return self.cache.get_or_run(
            "embeddings",
            "ai_act_assistant.search.embeddings",
            inputs,
            lambda: self.embeddings.embed_queries(texts),
        )


@dataclass(frozen=True)
class SearchVariant:
    # What is compared, and the setting of this row.
    question: str
    name: str
    settings: SearchSettings = DEFAULTS
    splitting: str = config.SPLITTING
    kinds: tuple[str, ...] = config.TRANSLATIONS


def variants() -> list[SearchVariant]:
    """The settings of the app and, around them, one changed setting at a time."""
    ways = "Way of searching"
    return [
        SearchVariant("App", "as shipped"),
        SearchVariant("Passages", "every 1,000 characters", splitting="fixed"),
        SearchVariant(ways, "meaning only", replace(DEFAULTS, words=False)),
        SearchVariant(ways, "words only", replace(DEFAULTS, meaning=False)),
        SearchVariant("Places", "law and guidelines together", replace(DEFAULTS, law_count=None)),
        SearchVariant("Second sorting", "without a reranker", replace(DEFAULTS, rerank=False)),
        *(
            SearchVariant("Query translation", name, kinds=kinds)
            for name, kinds in config.TRANSLATION_SETS.items()
            if kinds != config.TRANSLATIONS
        ),
    ]


def is_found(need: Sequence[str], refs: Iterable[str]) -> bool:
    """Whether one of the alternatives, or a passage that contains it, is among the results."""
    refs = list(refs)
    return any(covers(name, ref) for name in need for ref in refs)


def recall(case: Case, passages: Sequence[Passage]) -> float:
    refs = [ref for passage in passages for ref in passage.refs]
    return sum(is_found(need, refs) for need in case.needs) / len(case.needs)


def translate(
    case: Case, translator: Translator | None, kinds: Sequence[str], repeat: int, cache: ResultCache
) -> SearchRequest:
    """The search request of a question; without kinds the question goes in as it was asked."""
    if translator is None:
        return SearchRequest(case.ask)

    def run() -> dict:
        found = translator.translate(case.ask)
        if found.notice:
            raise RuntimeError(found.notice)
        return asdict(found.to_request(case.ask))

    inputs = {"ask": case.ask, "kinds": list(kinds), "repeat": repeat}
    stored = cache.get_or_run("translations", "ai_act_assistant.query", inputs, run)
    return SearchRequest(
        stored["question"],
        tuple(stored["variants"]),
        tuple(stored["references"]),
        tuple(stored["documents"]),
    )


def search_row(case: Case, request: SearchRequest, searcher: Searcher, variant: SearchVariant):
    result = searcher.search(request, variant.settings)
    if result.notice:
        raise RuntimeError(result.notice)
    passages = [hit.passage for hit in result.hits]
    return {
        "case": case.id,
        "kind": case.kind,
        "half": case.half,
        "recall": recall(case, passages),
        "characters": sum(len(passage.text) for passage in passages),
        "found": [passage.id for passage in passages],
    }


def run_variant(
    cases: Sequence[Case],
    variant: SearchVariant,
    *,
    searchers: Mapping[str, Searcher],
    translators: Mapping[tuple[str, ...], Translator],
    repeats: int,
    cache: ResultCache,
) -> list[dict]:
    """One row per question and repeat. Only the translation differs between repeats."""
    searcher = searchers[variant.splitting]
    translator = translators.get(variant.kinds) if variant.kinds else None
    rows = []
    for repeat in range(repeats if translator else 1):
        for case in cases:
            if not case.needs:
                continue
            request = translate(case, translator, variant.kinds, repeat, cache)
            inputs = {
                "request": asdict(request),
                "settings": asdict(variant.settings),
                "splitting": variant.splitting,
                "corpus": searcher.corpus.version,
                "needs": case.needs,
            }
            row = cache.get_or_run(
                "searches",
                __name__,
                inputs,
                lambda case=case, request=request: search_row(case, request, searcher, variant),
            )
            rows.append(
                {"question": variant.question, "variant": variant.name, "repeat": repeat, **row}
            )
    return rows
