"""The embedding model behind LangChain's `Embeddings` interface."""

from __future__ import annotations

from langchain_core.embeddings import Embeddings

from ai_act_assistant import config
from ai_act_assistant.openrouter import OpenRouter


class ServiceEmbeddings(Embeddings):
    def __init__(self, service: OpenRouter, *, model: str = config.EMBEDDING_MODEL) -> None:
        self.service = service
        self.model = model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.service.embed(texts, model=self.model).tolist()

    def embed_queries(self, texts: list[str]) -> list[list[float]]:
        """Several phrasings of one question in one request."""
        instruction = config.EMBEDDING_INSTRUCTION
        return self.embed_documents(
            [
                config.EMBEDDING_QUERY_FORMAT.format(instruction=instruction, text=text)
                for text in texts
            ]
        )

    def embed_query(self, text: str) -> list[float]:
        return self.embed_queries([text])[0]
