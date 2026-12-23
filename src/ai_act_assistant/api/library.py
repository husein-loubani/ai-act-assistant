"""Read the law and the guidelines, and see how current they are."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel

from ai_act_assistant import config
from ai_act_assistant.api.services import SharedDep
from ai_act_assistant.corpus.names import line_keys, provision_name
from ai_act_assistant.corpus.provisions import Provision
from ai_act_assistant.corpus.timeline import STAGES, application

router = APIRouter(prefix="/api", tags=["library"])


class ProvisionLink(BaseModel):
    key: str
    name: str
    title: str
    division: list[str]
    amended: bool


class Document(BaseModel):
    id: str
    title: str
    full_title: str
    rank: str
    date: date
    note: str
    provisions: list[ProvisionLink]


class ProvisionLine(BaseModel):
    text: str
    label: str
    depth: int
    amended: bool
    heading: bool
    # The numbered part the line belongs to, to mark the lines an answer rests on.
    ref: str


class ProvisionText(BaseModel):
    document: str
    document_title: str
    rank: str
    key: str
    name: str
    title: str
    division: list[str]
    applies: list[str]
    lines: list[ProvisionLine]
    url: str
    previous: str | None
    next: str | None


class StageOfLaw(BaseModel):
    day: date
    title: str
    document: str
    provision: str
    has_begun: bool


class Example(BaseModel):
    question: str
    label: str
    # The passage that decides the question; empty when the knowledge base does not hold it.
    text: str


class LawVersions(BaseModel):
    used: date
    latest: date
    is_current: bool


class Knowledge(BaseModel):
    provisions: int
    passages: int
    version: str
    search_ready: bool
    # None when the Publications Office did not answer.
    law: LawVersions | None


def _url(provision: Provision) -> str:
    if provision.document == config.LAW:
        return config.LAW_PAGE.format(celex=config.LAW_CELEX, anchor=provision.key)
    number = config.DOCUMENTS[provision.document]["files"][provision.file]
    return config.GUIDELINE_URL.format(number=number) + f"#page={provision.page}"


@router.get("/documents")
def list_documents(shared: SharedDep) -> list[Document]:
    provisions: dict[str, list[ProvisionLink]] = {name: [] for name in config.DOCUMENTS}
    for item in shared.corpus.provisions:
        provisions[item.document].append(
            ProvisionLink(
                key=item.key,
                name=item.name,
                title=item.title,
                division=list(item.division),
                amended=any(line.amended for line in item.lines),
            )
        )
    return [
        Document(id=name, provisions=provisions[name], **{k: about[k] for k in _ABOUT})
        for name, about in config.DOCUMENTS.items()
    ]


_ABOUT = ("title", "full_title", "rank", "date", "note")


@router.get("/documents/{document}/{key}")
def read_provision(
    document: Annotated[str, Path(max_length=config.MAX_ID_CHARS)],
    key: Annotated[str, Path(max_length=config.MAX_ID_CHARS)],
    shared: SharedDep,
) -> ProvisionText:
    provision = shared.corpus.provision(document, key)
    if provision is None:
        raise HTTPException(404, "There is no such provision in the knowledge base.")
    keys = [item.key for item in shared.corpus.provisions if item.document == document]
    position = keys.index(key)
    about = config.DOCUMENTS[document]
    dates = application(key, provision.division) if document == config.LAW else ()
    return ProvisionText(
        document=document,
        document_title=about["title"],
        rank=about["rank"],
        key=key,
        name=provision.name,
        title=provision.title,
        division=list(provision.division),
        applies=[str(milestone) for milestone in dates],
        lines=[
            ProvisionLine(
                text=line.text,
                label=line.label,
                depth=line.depth,
                amended=line.amended,
                heading=line.heading,
                ref=f"{document}/{ref}",
            )
            for line, ref in zip(provision.lines, line_keys(provision), strict=True)
        ],
        url=_url(provision),
        previous=keys[position - 1] if position else None,
        next=keys[position + 1] if position + 1 < len(keys) else None,
    )


@router.get("/stages")
def list_stages() -> list[StageOfLaw]:
    """The days on which the parts of the law begin to apply."""
    return [
        StageOfLaw(
            day=stage.day,
            title=stage.title,
            document=config.LAW,
            provision=stage.ref,
            has_begun=stage.day <= date.today(),
        )
        for stage in STAGES
    ]


@router.get("/examples")
def list_examples(shared: SharedDep) -> list[Example]:
    """Questions to start with, and what the law says about each."""

    def passage(reference: str) -> str:
        provision = shared.corpus.provision(config.LAW, reference.split(".")[0])
        if provision is None:
            return ""
        lines = zip(provision.lines, line_keys(provision), strict=True)
        return next((line.text for line, key in lines if key == reference), "")

    return [
        Example(question=question, label=provision_name(reference), text=passage(reference))
        for question, reference in config.EXAMPLES.items()
    ]


@router.get("/knowledge")
def knowledge(shared: SharedDep) -> Knowledge:
    status = shared.law_status()
    return Knowledge(
        provisions=len(shared.corpus.provisions),
        passages=len(shared.corpus.passages),
        version=shared.corpus.version,
        search_ready=shared.search_ready(),
        law=status
        and LawVersions(used=status.used, latest=status.latest, is_current=status.is_current),
    )
