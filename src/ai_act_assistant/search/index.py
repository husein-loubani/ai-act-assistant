"""
Search by meaning: the vectors of all passages in PostgreSQL with pgvector.

Every search compares the question with every passage. An approximate index would be faster
on millions of rows, but on a few thousand the exact search takes milliseconds and cannot
miss the nearest passage; pgvector's indexes also end at 4,000 dimensions and this model has
4,096. The vectors are stored in half precision, which halves their size and leaves the
order of the results as it is.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager

import psycopg
from langchain_core.embeddings import Embeddings
from pgvector import HalfVector
from pgvector.psycopg import register_vector

from ai_act_assistant import config
from ai_act_assistant.corpus.passages import Passage

SCHEMA = """
CREATE TABLE IF NOT EXISTS passages (
    collection text NOT NULL,
    id text NOT NULL,
    document text NOT NULL,
    label text NOT NULL,
    content text NOT NULL,
    embedding halfvec NOT NULL,
    PRIMARY KEY (collection, id)
)
"""
NEAREST = """
SELECT id FROM passages
WHERE collection = %(collection)s
  AND (%(documents)s::text[] IS NULL OR document = ANY(%(documents)s))
  AND (%(ids)s::text[] IS NULL OR id = ANY(%(ids)s))
ORDER BY embedding <=> %(vector)s, id
LIMIT %(count)s
"""


class IndexUnavailableError(RuntimeError):
    """The database does not answer."""


class PassageIndex:
    """The passages of one collection: one way to divide one version of the sources.

    Every operation opens its own connection, so the search comes back by itself after the
    database was stopped and started again.
    """

    def __init__(self, url: str, collection: str) -> None:
        self.url = url
        self.collection = collection

    @contextmanager
    def _connect(self) -> Iterator[psycopg.Connection]:
        try:
            connection = psycopg.connect(
                self.url, autocommit=True, connect_timeout=config.DATABASE_TIMEOUT_S
            )
        except psycopg.OperationalError as error:
            raise IndexUnavailableError("The database is not running.") from error
        with connection:
            connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
            register_vector(connection)
            connection.execute(SCHEMA)
            yield connection

    def count(self) -> int:
        with self._connect() as connection:
            query = "SELECT count(*) FROM passages WHERE collection = %s"
            return connection.execute(query, [self.collection]).fetchone()[0]

    def fill(self, passages: Sequence[Passage], embeddings: Embeddings) -> int:
        """Embed and store the passages that are missing, and say how many they were."""
        with self._connect() as connection:
            query = "SELECT id FROM passages WHERE collection = %s"
            known = {row[0] for row in connection.execute(query, [self.collection])}
            missing = [passage for passage in passages if passage.id not in known]
            for start in range(0, len(missing), config.EMBEDDING_BATCH):
                batch = missing[start : start + config.EMBEDDING_BATCH]
                vectors = embeddings.embed_documents([passage.content for passage in batch])
                rows = [
                    (self.collection, p.id, p.document, p.label, p.content, HalfVector(vector))
                    for p, vector in zip(batch, vectors, strict=True)
                ]
                with connection.cursor() as cursor:
                    cursor.executemany("INSERT INTO passages VALUES (%s, %s, %s, %s, %s, %s)", rows)
            return len(missing)

    def search(
        self,
        vector: Sequence[float],
        count: int,
        *,
        documents: Sequence[str] | None = None,
        ids: Sequence[str] | None = None,
    ) -> list[str]:
        """The ids of the nearest passages by cosine distance."""
        values = {
            "collection": self.collection,
            "vector": HalfVector(vector),
            "count": count,
            "documents": list(documents) if documents else None,
            "ids": list(ids) if ids is not None else None,
        }
        with self._connect() as connection:
            return [row[0] for row in connection.execute(NEAREST, values)]

    def clear(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM passages WHERE collection = %s", [self.collection])
