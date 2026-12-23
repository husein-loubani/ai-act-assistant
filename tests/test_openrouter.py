import json

import httpx
import numpy as np
import pytest

from ai_act_assistant import config
from ai_act_assistant.ledger import BudgetError, SpendLedger
from ai_act_assistant.openrouter import OpenRouter, ServiceError


def service(handler, ledger=None) -> OpenRouter:
    return OpenRouter(
        "key",
        ledger or SpendLedger(),
        transport=httpx.MockTransport(handler),
        wait=lambda seconds: None,
    )


def vectors(request):
    texts = json.loads(request.content)["input"]
    rows = [{"index": i, "embedding": [3.0, 4.0]} for i in reversed(range(len(texts)))]
    return httpx.Response(200, json={"data": rows, "usage": {"cost": 0.001}})


def test_embeddings_have_length_one_and_their_price_is_recorded():
    ledger = SpendLedger()

    found = service(vectors, ledger).embed(["a", "b"], model="m")

    assert np.allclose(found, [[0.6, 0.8], [0.6, 0.8]])
    assert ledger.spent(byok=False) == pytest.approx(0.001)


def test_texts_go_only_where_nothing_is_kept():
    sent = []

    def answer(request):
        sent.append(json.loads(request.content)["provider"])
        return vectors(request)

    service(answer).embed(["a"], model="m")

    assert sent == [{"data_collection": "deny", "zdr": True}]


def test_long_lists_are_sent_in_batches():
    sizes = []

    def answer(request):
        sizes.append(len(json.loads(request.content)["input"]))
        return vectors(request)

    found = service(answer).embed(["text"] * (config.EMBEDDING_BATCH + 1), model="m")

    assert sizes == [config.EMBEDDING_BATCH, 1]
    assert len(found) == config.EMBEDDING_BATCH + 1


def test_a_busy_service_is_asked_again():
    answers = [httpx.Response(429), httpx.Response(503)]

    def answer(request):
        return answers.pop(0) if answers else vectors(request)

    assert len(service(answer).embed(["a"], model="m")) == 1


@pytest.mark.parametrize(
    ("status", "message"), [(401, "key"), (402, "credit"), (500, "not available")]
)
def test_an_error_tells_the_user_what_happened_without_the_details(status, message):
    def answer(request):
        return httpx.Response(status, json={"error": {"message": "secret internal text"}})

    with pytest.raises(ServiceError, match=message) as caught:
        service(answer).embed(["a"], model="m")

    assert "secret" not in str(caught.value)


def test_nothing_is_sent_when_the_budget_is_used_up():
    def answer(request):
        raise AssertionError("a request was sent")

    ledger = SpendLedger(limits={False: 0.0})
    with pytest.raises(BudgetError):
        service(answer, ledger).embed(["a"], model="m")


def test_reranking_returns_positions_from_best_to_worst():
    def answer(request):
        assert json.loads(request.content)["documents"] == ["x", "y"]
        rows = [{"index": 0, "relevance_score": 0.2}, {"index": 1, "relevance_score": 0.9}]
        return httpx.Response(200, json={"results": rows, "usage": {"cost": 0.0}})

    assert service(answer).rerank("q", ["x", "y"], model="m") == [(1, 0.9), (0, 0.2)]
