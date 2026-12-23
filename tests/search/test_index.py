import uuid

import psycopg
import pytest

from ai_act_assistant.search.index import IndexUnavailableError, PassageIndex


@pytest.fixture
def index(database_url):
    index = PassageIndex(database_url, f"test-{uuid.uuid4().hex}")
    yield index
    index.clear()


def test_the_most_similar_passage_comes_first(index, corpus, embeddings):
    index.fill(corpus.passages, embeddings)

    found = index.search(embeddings.embed_query("label a deep fake"), 3)

    assert found[0] == "ai_act/art_50.4"
    assert len(found) == 3


def test_a_filled_index_is_not_embedded_again(index, corpus, embeddings):
    assert index.fill(corpus.passages, embeddings) == len(corpus.passages)
    assert index.fill(corpus.passages, embeddings) == 0
    assert index.count() == len(corpus.passages)


def test_an_interrupted_run_continues_where_it_stopped(index, corpus, embeddings):
    index.fill(corpus.passages[:2], embeddings)

    assert index.fill(corpus.passages, embeddings) == len(corpus.passages) - 2


def test_the_search_can_be_limited_to_documents_or_passages(index, corpus, embeddings):
    index.fill(corpus.passages, embeddings)
    question = embeddings.embed_query("emotion recognition")

    assert index.search(question, 5, documents=["prohibited"]) == ["prohibited/para_250"]
    assert index.search(question, 5, ids=["ai_act/art_4.1"]) == ["ai_act/art_4.1"]


def test_two_collections_do_not_mix(database_url, index, corpus, embeddings):
    index.fill(corpus.passages, embeddings)

    assert PassageIndex(database_url, "test-other").search([1.0] * 256, 3) == []


def test_a_stopped_database_is_a_clear_error():
    index = PassageIndex("postgresql://nobody@127.0.0.1:1/none", "test")

    with pytest.raises(IndexUnavailableError) as caught:
        index.search([1.0], 1)

    assert isinstance(caught.value.__cause__, psycopg.OperationalError)
