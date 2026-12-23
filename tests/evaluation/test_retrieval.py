import pytest
from fakes import ScriptedChat

from ai_act_assistant import config
from ai_act_assistant.evaluation.cache import ResultCache
from ai_act_assistant.evaluation.cases import Case
from ai_act_assistant.evaluation.retrieval import (
    SearchVariant,
    StoredEmbeddings,
    is_found,
    recall,
    run_variant,
    variants,
)
from ai_act_assistant.query import Translator
from ai_act_assistant.search.searcher import Hit, SearchResult

TRANSLATED = {
    "question": "Must a chatbot say that it is one?",
    "documents": [],
    "references": [],
    "legal": ["informing natural persons"],
    "broader": [],
}


def case(*needs, ask="Must it?"):
    return Case("x-1", "x", ask, needs, ("Yes.",), config.CHOOSING)


class FixedSearcher:
    def __init__(self, corpus, *refs, notice=""):
        self.corpus = corpus
        self.hits = tuple(Hit(corpus.holding(ref)[0], ("words",)) for ref in refs)
        self.notice = notice
        self.requests = []

    def search(self, request, settings=None):
        self.requests.append(request)
        return SearchResult(self.hits, self.notice)


def run(corpus, searcher, tmp_path, *, script=(), kinds=(), repeats=3, cases=None):
    variant = SearchVariant("Test", "test", kinds=kinds)
    translator = Translator(ScriptedChat(script=list(script), seen=[]))
    return run_variant(
        cases or [case(("ai_act/art_50.1",))],
        variant,
        searchers={config.SPLITTING: searcher},
        translators={kinds: translator} if kinds else {},
        repeats=repeats,
        cache=ResultCache(tmp_path),
    )


def test_one_alternative_is_enough():
    assert is_found(("ai_act/art_9", "gpai/para_60"), ["gpai/para_60"])
    assert not is_found(("ai_act/art_9",), ["ai_act/art_99.3"])


def test_recall_is_the_share_of_needs_that_were_found(corpus):
    found = corpus.holding("art_50.1")

    assert recall(case(("ai_act/art_50.1",), ("ai_act/art_99.3",)), found) == 0.5


def test_a_search_without_translation_runs_once(corpus, tmp_path):
    rows = run(corpus, FixedSearcher(corpus, "art_50.1"), tmp_path)

    assert [(row["repeat"], row["recall"]) for row in rows] == [(0, 1.0)]


def test_the_translation_is_repeated_and_used(corpus, tmp_path):
    searcher = FixedSearcher(corpus, "art_4.1")

    rows = run(
        corpus, searcher, tmp_path, script=[TRANSLATED] * 2, kinds=("legal", "broader"), repeats=2
    )

    assert [(row["repeat"], row["recall"]) for row in rows] == [(0, 0.0), (1, 0.0)]
    assert "informing natural persons" in searcher.requests[0].variants


def test_a_question_that_needs_nothing_is_not_scored(corpus, tmp_path):
    searcher = FixedSearcher(corpus, "art_4.1")

    assert run(corpus, searcher, tmp_path, cases=[case()]) == []


def test_a_search_that_fell_back_is_an_error_and_not_a_result(corpus, tmp_path):
    searcher = FixedSearcher(corpus, "art_50.1", notice="The meaning search is not available.")

    with pytest.raises(RuntimeError, match="not available"):
        run(corpus, searcher, tmp_path)


def test_every_variant_differs_from_the_app_in_one_thing():
    app, *others = variants()

    for other in others:
        changed = [
            other.settings != app.settings,
            other.splitting != app.splitting,
            other.kinds != app.kinds,
        ]
        assert sum(changed) == 1, other.name


def test_a_search_text_is_embedded_once(tmp_path):
    class Service:
        model = "m"
        calls = 0

        def embed_queries(self, texts):
            self.calls += 1
            return [[0.5, 1.0] for _ in texts]

    service = Service()
    stored = StoredEmbeddings(service, ResultCache(tmp_path))

    assert stored.embed_queries(["a", "b"]) == stored.embed_queries(["a", "b"])
    assert service.calls == 1
