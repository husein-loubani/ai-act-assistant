"""
Answers a user agreed to keep, with a note on what is wrong with them: the start of the error
analysis.

Nothing arrives here by itself. A question and its answer live in memory and are gone after a
few hours, unless the user chooses to keep this one answer. Reading what was kept, writing down
what went wrong and sorting the notes shows which failure is common, and `as_cases` turns the
answers into test questions, so a repaired failure stays repaired.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager

import psycopg
import yaml
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from ai_act_assistant import config
from ai_act_assistant.events import Done, Event, SourcesFound, Step, ToolUse
from ai_act_assistant.search.index import IndexUnavailableError

SCHEMA = """
CREATE TABLE IF NOT EXISTS kept_answers (
    id text PRIMARY KEY,
    kept_at timestamptz NOT NULL DEFAULT now(),
    content jsonb NOT NULL,
    note text NOT NULL,
    cause text NOT NULL DEFAULT ''
)
"""


def content_of(events: Iterable[Event], description: str) -> dict | None:
    """The question, the answer and how it came about; None when there was no answer."""
    answer, sources, searches, tools = None, [], [], []
    for event in events:
        if isinstance(event, Done):
            answer = event
        elif isinstance(event, SourcesFound):
            sources = event.sources
        elif isinstance(event, Step) and event.name == "translate" and event.details:
            searches = event.details
        elif isinstance(event, ToolUse) and (event.result or event.error):
            tools.append(event.name)
    if answer is None:
        return None
    return {
        "question": answer.question,
        "description": description,
        "answer": answer.for_history,
        "model": answer.model,
        "problems": answer.problems,
        "searches": searches,
        "tools": tools,
        "sources": [
            {"label": s.label, "ref": s.refs[0], "cited": s.number in answer.cited} for s in sources
        ],
    }


class KeptAnswers:
    """In the database of the search, opened anew for every operation like the index."""

    def __init__(self, url: str) -> None:
        self.url = url

    @contextmanager
    def _connect(self) -> Iterator[psycopg.Connection]:
        try:
            connection = psycopg.connect(
                self.url,
                autocommit=True,
                row_factory=dict_row,
                connect_timeout=config.DATABASE_TIMEOUT_S,
            )
        except psycopg.OperationalError as error:
            raise IndexUnavailableError("The database is not running.") from error
        with connection:
            connection.execute(SCHEMA)
            yield connection

    def save(self, answer_id: str, content: Mapping, note: str) -> None:
        """Keeping an answer a second time leaves the first copy and its note as they are."""
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO kept_answers (id, content, note) VALUES (%s, %s, %s) "
                "ON CONFLICT (id) DO NOTHING",
                [answer_id, Jsonb(dict(content)), note],
            )

    def all(self) -> list[dict]:
        """Newest first."""
        with self._connect() as connection:
            query = "SELECT * FROM kept_answers ORDER BY kept_at DESC, id"
            return connection.execute(query).fetchall()

    def judge(self, answer_id: str, *, note: str, cause: str) -> bool:
        with self._connect() as connection:
            query = "UPDATE kept_answers SET note = %s, cause = %s WHERE id = %s"
            return connection.execute(query, [note, cause, answer_id]).rowcount == 1

    def delete(self, answer_id: str) -> bool:
        with self._connect() as connection:
            query = "DELETE FROM kept_answers WHERE id = %s"
            return connection.execute(query, [answer_id]).rowcount == 1


def as_cases(rows: Sequence[Mapping]) -> str:
    """The answers in the format of questions.yaml.

    The cited provisions are a first guess at what the question needs. A person corrects them
    and writes the facts, because the kept answer is the one that went wrong.
    """
    lines = [
        "# Correct the needs, write the facts, and move each entry to questions.yaml.",
        "kept:",
    ]
    for row in rows:
        content = row["content"]
        law = f"{config.LAW}/"
        cited = [item["ref"].removeprefix(law) for item in content["sources"] if item["cited"]]
        comment = f"{config.KEPT_CAUSES.get(row['cause'], '')} {row['note']}"
        entry = {"ask": content["question"], "needs": list(dict.fromkeys(cited)), "facts": []}
        text = yaml.safe_dump(
            [entry], allow_unicode=True, sort_keys=False, width=config.SHEET_WIDTH
        )
        lines += [f"  # {' '.join(comment.split())}".rstrip(" #")] if comment.strip() else []
        lines += [f"  {line}" for line in text.splitlines()]
    return "\n".join(lines) + "\n"
