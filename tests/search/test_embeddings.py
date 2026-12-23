import json

import httpx

from ai_act_assistant import config
from ai_act_assistant.ledger import SpendLedger
from ai_act_assistant.openrouter import OpenRouter
from ai_act_assistant.search.embeddings import ServiceEmbeddings


def test_only_questions_carry_the_instruction():
    sent = []

    def answer(request):
        texts = json.loads(request.content)["input"]
        sent.extend(texts)
        rows = [{"index": i, "embedding": [1.0, 0.0]} for i in range(len(texts))]
        return httpx.Response(200, json={"data": rows})

    service = OpenRouter("key", SpendLedger(), transport=httpx.MockTransport(answer))
    embeddings = ServiceEmbeddings(service)

    embeddings.embed_documents(["passage"])
    embeddings.embed_query("question")

    assert sent[0] == "passage"
    assert sent[1] == f"Instruct: {config.EMBEDDING_INSTRUCTION}\nQuery: question"
