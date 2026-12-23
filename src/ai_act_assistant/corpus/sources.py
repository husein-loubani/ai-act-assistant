"""Download the law and the guidelines, and ask whether a newer text of the law exists."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import httpx

from ai_act_assistant import config

# Asked through the link from a consolidated text to its act: a search over all CELEX numbers
# gives the same answer, but takes half a minute.
VERSIONS_QUERY = """
PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT DISTINCT ?celex WHERE {{
  ?act cdm:resource_legal_id_celex "{act}"^^xsd:string .
  ?text cdm:act_consolidated_based_on_resource_legal ?act ;
        cdm:resource_legal_id_celex ?celex .
}}
"""


class SourceError(RuntimeError):
    """A source could not be loaded; the message says what to do about it."""


@dataclass(frozen=True)
class LawStatus:
    """The dates of the text in use and of the newest one the Publications Office has."""

    used: str
    latest: str

    @property
    def is_current(self) -> bool:
        return self.latest <= self.used


@dataclass(frozen=True)
class _File:
    name: str
    url: str
    headers: dict[str, str]
    # What the content has to start with or contain; servers send error pages with code 200.
    mark: bytes


def _files(document: str) -> list[_File]:
    if document == config.LAW:
        url = config.LAW_URL.format(celex=config.LAW_CELEX)
        return [_File(f"{config.LAW_CELEX}.xhtml", url, config.LAW_HEADERS, config.LAW_MARK)]
    return [
        _File(
            f"{document}_{position}.pdf",
            config.GUIDELINE_URL.format(number=number),
            config.GUIDELINE_HEADERS,
            config.PDF_START,
        )
        for position, number in enumerate(config.DOCUMENTS[document]["files"], start=1)
    ]


def _download(file: _File, path: Path, client: httpx.Client) -> bytes:
    try:
        response = client.get(file.url, headers=file.headers, follow_redirects=True)
        response.raise_for_status()
    except httpx.HTTPError as error:
        problem = str(error)
    else:
        if file.mark in response.content[: config.SOURCE_MARK_WITHIN]:
            return response.content
        problem = "the server sent a page instead of the document"
    raise SourceError(f"{problem}. Open {file.url} in a browser and save the file as {path}.")


def fetch(document: str, folder: Path, client: httpx.Client) -> list[bytes]:
    """The files of a document, from the folder when they are there."""
    contents = []
    for file in _files(document):
        path = folder / file.name
        if not path.exists():
            content = _download(file, path, client)
            folder.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        contents.append(path.read_bytes())
    return contents


def law_versions(client: httpx.Client) -> list[str]:
    """The CELEX numbers of all consolidated texts of the AI Act, oldest first."""
    query = VERSIONS_QUERY.format(act=config.LAW_ACT_CELEX)
    try:
        response = client.get(
            config.SPARQL_URL,
            params={"query": query},
            headers={"Accept": "application/sparql-results+json"},
        )
        response.raise_for_status()
        rows = response.json()["results"]["bindings"]
        return sorted({row["celex"]["value"] for row in rows})
    except (httpx.HTTPError, ValueError, KeyError) as error:
        raise SourceError(f"The Publications Office did not answer: {error}") from error


def _day(celex: str) -> str:
    return datetime.strptime(celex.rpartition("-")[2], "%Y%m%d").date().isoformat()


def latest_law(client: httpx.Client) -> LawStatus:
    versions = law_versions(client)
    if not versions:
        raise SourceError("The Publications Office lists no consolidated text of the AI Act.")
    return LawStatus(used=_day(config.LAW_CELEX), latest=_day(versions[-1]))
