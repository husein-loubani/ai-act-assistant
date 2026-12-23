"""Read the kept answers, say what went wrong, and take them along as test questions."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from ai_act_assistant import config
from ai_act_assistant.api.services import SharedDep
from ai_act_assistant.kept import as_cases
from ai_act_assistant.privacy import mask_personal_data

router = APIRouter(prefix="/api/kept", tags=["kept answers"])
Cause = Literal[("", *config.KEPT_CAUSES)]
NOT_KEPT = "This answer is not among the kept ones."


class Judgment(BaseModel):
    note: str = Field("", max_length=config.MAX_NOTE_CHARS)
    cause: Cause = ""


class KeptSource(BaseModel):
    label: str
    ref: str
    cited: bool


class KeptAnswer(BaseModel):
    id: str
    kept_at: datetime
    note: str
    cause: str
    question: str
    description: str
    answer: str
    model: str
    problems: list[str]
    searches: list[str]
    tools: list[str]
    sources: list[KeptSource]


class Kept(BaseModel):
    causes: dict[str, str]
    max_note_chars: int
    answers: list[KeptAnswer]


@router.get("")
def kept_answers(shared: SharedDep) -> Kept:
    return Kept(
        causes=config.KEPT_CAUSES,
        max_note_chars=config.MAX_NOTE_CHARS,
        answers=[
            KeptAnswer(
                id=row["id"],
                kept_at=row["kept_at"],
                note=row["note"],
                cause=row["cause"],
                **row["content"],
            )
            for row in shared.kept.all()
        ],
    )


@router.get("/cases")
def cases(shared: SharedDep) -> PlainTextResponse:
    return PlainTextResponse(
        as_cases(shared.kept.all()),
        headers={"Content-Disposition": 'attachment; filename="kept.yaml"'},
    )


@router.put("/{answer_id}", status_code=204)
def judge(answer_id: str, judgment: Judgment, shared: SharedDep) -> None:
    note = mask_personal_data(judgment.note.strip())
    if not shared.kept.judge(answer_id, note=note, cause=judgment.cause):
        raise HTTPException(404, NOT_KEPT)


@router.delete("/{answer_id}", status_code=204)
def delete(answer_id: str, shared: SharedDep) -> None:
    if not shared.kept.delete(answer_id):
        raise HTTPException(404, NOT_KEPT)
