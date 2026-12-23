"""The knowledge base: provisions as the reader shows them, passages as search returns them."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import httpx

from ai_act_assistant import config
from ai_act_assistant.corpus.guidelines import read_guidelines
from ai_act_assistant.corpus.law import read_law
from ai_act_assistant.corpus.names import provision_keys
from ai_act_assistant.corpus.passages import Passage, covers, divide
from ai_act_assistant.corpus.provisions import Provision
from ai_act_assistant.corpus.sources import SourceError, fetch
from ai_act_assistant.corpus.timeline import check_timeline

__all__ = ["Corpus", "build_corpus", "compare", "load_sources"]


@dataclass(frozen=True)
class Corpus:
    provisions: tuple[Provision, ...]
    passages: tuple[Passage, ...]

    @cached_property
    def version(self) -> str:
        """A fingerprint of everything search can return."""
        text = json.dumps([passage.to_dict() for passage in self.passages], ensure_ascii=False)
        return hashlib.sha256(text.encode()).hexdigest()[: config.FINGERPRINT_CHARS]

    @cached_property
    def _by_key(self) -> dict[tuple[str, str], Provision]:
        return {(item.document, item.key): item for item in self.provisions}

    @cached_property
    def by_id(self) -> dict[str, Passage]:
        return {passage.id: passage for passage in self.passages}

    def provision(self, document: str, key: str) -> Provision | None:
        return self._by_key.get((document, key))

    @cached_property
    def _law_keys(self) -> set[str]:
        law = [item for item in self.provisions if item.document == config.LAW]
        return {key for provision in law for key in provision_keys(provision)}

    def has(self, reference: str) -> bool:
        """Whether the AI Act has a provision such as "art_5.1.f"."""
        return reference in self._law_keys

    def holding(self, reference: str) -> list[Passage]:
        """The passages of the law with a provision, those that name it exactly first."""
        wanted = f"{config.LAW}/{reference}"
        found = [item for item in self.passages if any(covers(wanted, ref) for ref in item.refs)]
        return sorted(found, key=lambda item: wanted not in item.refs)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        content = {"provisions": [provision.to_dict() for provision in self.provisions]}
        path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> Corpus:
        content = json.loads(path.read_text(encoding="utf-8"))
        return build_corpus([Provision.from_dict(item) for item in content["provisions"]])


def build_corpus(provisions: Sequence[Provision]) -> Corpus:
    passages = [passage for provision in provisions for passage in divide(provision)]
    return Corpus(tuple(provisions), tuple(passages))


def load_sources(folder: Path, client: httpx.Client) -> Corpus:
    """Download and read every document, and refuse a law whose dates the app does not know."""
    provisions: list[Provision] = []
    for document in config.DOCUMENTS:
        files = fetch(document, folder, client)
        if document == config.LAW:
            provisions += read_law(files[0])
        else:
            provisions += read_guidelines(document, files)
    corpus = build_corpus(provisions)
    article = corpus.provision(config.LAW, config.TIMELINE_ARTICLE)
    missing = check_timeline(" ".join(line.text for line in article.lines) if article else "")
    if missing:
        raise SourceError(
            f"Article 113 no longer names {', '.join(missing)}: update corpus/timeline.py."
        )
    return corpus


def compare(old: Sequence[Provision], new: Sequence[Provision]) -> dict[str, list[str]]:
    """What a new version of the law adds, changes and removes, by the names of provisions."""
    before = {item.key: item for item in old}
    after = {item.key: item for item in new}

    def words(provision: Provision) -> list[tuple[str, str]]:
        return [(line.label, line.text) for line in provision.lines]

    return {
        "added": [item.name for key, item in after.items() if key not in before],
        "changed": [
            item.name
            for key, item in after.items()
            if key in before and words(item) != words(before[key])
        ],
        "removed": [item.name for key, item in before.items() if key not in after],
    }
