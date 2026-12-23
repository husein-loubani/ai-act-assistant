"""Shared pieces: a small knowledge base, embeddings that need no model, and the database."""

import hashlib
import os

import numpy as np
import psycopg
import pytest
from langchain_core.embeddings import Embeddings

from ai_act_assistant import config
from ai_act_assistant.corpus import Corpus, build_corpus
from ai_act_assistant.corpus.provisions import Line, Provision
from ai_act_assistant.search.lexical import words

DIMENSIONS = 256


class WordEmbeddings(Embeddings):
    """Texts with the same words get similar vectors; enough to test a search without a model."""

    def embed_query(self, text: str) -> list[float]:
        vector = np.full(DIMENSIONS, 1e-6)
        for word in words(text):
            digest = hashlib.sha256(word.encode()).digest()
            vector[int.from_bytes(digest[:4], "big") % DIMENSIONS] += 1
        return (vector / np.linalg.norm(vector)).tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]


def article(number: str, title: str, chapter: str, *lines: Line) -> Provision:
    return Provision(config.LAW, f"art_{number}", f"Article {number}", title, (chapter,), lines)


@pytest.fixture(scope="session")
def corpus() -> Corpus:
    prohibited = "Chapter II: Prohibited AI practices"
    return build_corpus(
        [
            article(
                "4",
                "AI literacy",
                "Chapter I: General provisions",
                Line("Providers and deployers support the AI literacy of their staff.", "1."),
            ),
            article(
                "5",
                "Prohibited AI practices",
                prohibited,
                Line("The following AI practices shall be prohibited:", "1."),
                Line("social scoring of natural persons;", "(c)", 1),
                Line("emotion recognition at the workplace;", "(f)", 1),
                Line("Real-time biometric identification needs an authorization.", "2."),
            ),
            article(
                "50",
                "Transparency",
                "Chapter IV: Transparency obligations",
                Line("Providers tell people that they talk to a chatbot.", "1."),
                Line("Providers mark synthetic audio in a machine-readable format.", "2."),
                Line("Deployers label a deep fake.", "4."),
            ),
            article(
                "99",
                "Penalties",
                "Chapter XII: Penalties",
                Line("Member States lay down penalties.", "1."),
                Line("Prohibited practices: fines of up to EUR 35 000 000 or 7 %.", "3."),
            ),
            Provision(
                "prohibited",
                "para_250",
                "paragraph 250",
                "7. Emotion recognition",
                ("7. Emotion recognition",),
                (Line("A call center that tracks the emotions of its employees is prohibited."),),
                page=80,
            ),
        ]
    )


@pytest.fixture
def embeddings() -> WordEmbeddings:
    return WordEmbeddings()


@pytest.fixture(scope="session")
def database_url() -> str:
    url = os.environ.get(config.DATABASE_URL_ENV, config.DATABASE_URL)
    try:
        psycopg.connect(url, connect_timeout=2).close()
    except psycopg.OperationalError:
        pytest.skip("needs the database: docker compose up -d")
    return url
