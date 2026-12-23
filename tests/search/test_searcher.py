import uuid

import pytest

from ai_act_assistant.openrouter import ServiceError
from ai_act_assistant.search.index import PassageIndex
from ai_act_assistant.search.searcher import Searcher, SearchRequest, SearchSettings


@pytest.fixture
def searcher(database_url, corpus, embeddings):
    index = PassageIndex(database_url, f"test-{uuid.uuid4().hex}")
    index.fill(corpus.passages, embeddings)
    yield Searcher(corpus, index, embeddings)
    index.clear()


def ids(result) -> list[str]:
    return [hit.passage.id for hit in result.hits]


def test_a_named_provision_comes_first_even_when_the_words_point_elsewhere(searcher):
    request = SearchRequest("What does Article 4(1) say about a deep fake?")

    result = searcher.search(request, SearchSettings(count=3))

    assert ids(result)[0] == "ai_act/art_4.1"
    assert result.hits[0].found_by[0] == "reference"
    assert "ai_act/art_50.4" in ids(result)


def test_a_named_article_brings_its_paragraphs_closest_to_the_question(searcher):
    request = SearchRequest("Article 5 and biometric identification")

    assert ids(searcher.search(request, SearchSettings(count=1))) == ["ai_act/art_5.2"]


def test_every_phrasing_of_the_question_is_searched(searcher):
    settings = SearchSettings(count=2)
    plain = searcher.search(SearchRequest("workplace mood tracker"), settings)
    translated = searcher.search(
        SearchRequest("workplace mood tracker", variants=("label a deep fake",)), settings
    )

    assert "ai_act/art_50.4" not in ids(plain)
    assert "ai_act/art_50.4" in ids(translated)


def test_the_law_and_the_guidelines_have_places_of_their_own(searcher):
    request = SearchRequest("call center that tracks the emotions of its employees")

    together = searcher.search(request, SearchSettings(count=1, law_count=None))
    apart = searcher.search(request, SearchSettings(count=2, law_count=1))

    assert ids(together) == ["prohibited/para_250"]
    assert [hit.passage.document for hit in apart.hits] == ["ai_act", "prohibited"]


def test_places_the_guidelines_cannot_fill_go_to_the_law(searcher):
    request = SearchRequest("prohibited practices of deployers")

    result = searcher.search(request, SearchSettings(count=4, law_count=1))

    assert [hit.passage.document for hit in result.hits].count("ai_act") == 3


def test_a_search_can_be_limited_to_one_document(searcher):
    request = SearchRequest("prohibited emotion recognition", documents=("prohibited",))

    assert ids(searcher.search(request, SearchSettings(count=5))) == ["prohibited/para_250"]


def test_without_the_database_words_and_references_still_answer(corpus, embeddings):
    index = PassageIndex("postgresql://nobody@127.0.0.1:1/none", "test")
    searcher = Searcher(corpus, index, embeddings)

    result = searcher.search(SearchRequest("deep fake and Article 99(3)"), SearchSettings(count=2))

    assert ids(result) == ["ai_act/art_99.3", "ai_act/art_50.4"]
    assert "words" in result.notice


def test_the_reranker_decides_the_order(searcher):
    def last_first(question, documents):
        return [(position, 1.0) for position in reversed(range(len(documents)))]

    request = SearchRequest("deep fake label")
    plain = ids(
        searcher.search(
            request, SearchSettings(count=len(searcher.corpus.passages), law_count=None)
        )
    )
    searcher.rerank = last_first

    reranked = ids(searcher.search(request, SearchSettings(count=3, rerank=True, law_count=None)))

    assert reranked == plain[::-1][:3]


def test_a_failed_reranker_leaves_the_fused_order(searcher):
    def broken(question, documents):
        raise ServiceError("down")

    request = SearchRequest("deep fake label")
    plain = ids(searcher.search(request, SearchSettings(count=3)))
    searcher.rerank = broken

    assert ids(searcher.search(request, SearchSettings(count=3, rerank=True))) == plain
