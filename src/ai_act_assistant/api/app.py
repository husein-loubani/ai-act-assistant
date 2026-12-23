"""
The server behind the web app. Start it with `ai-act serve`; its own docs are at /docs.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from datetime import date
from typing import Annotated

import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from ai_act_assistant import config, voice
from ai_act_assistant.api import conversations, kept, library
from ai_act_assistant.api.pdf import Export, conversation_pdf
from ai_act_assistant.api.services import SharedDep, has_key
from ai_act_assistant.api.store import BusyError, ConversationGoneError
from ai_act_assistant.privacy import mask_personal_data
from ai_act_assistant.search.index import IndexUnavailableError


class ModelOption(BaseModel):
    id: str
    name: str
    input_usd: float
    output_usd: float


class Options(BaseModel):
    models: list[ModelOption]
    default_model: str
    max_question_chars: int
    max_description_chars: int
    examples: list[str]
    has_key: bool


class Account(BaseModel):
    name: str
    spent_usd: float
    limit_usd: float


class Usage(BaseModel):
    accounts: list[Account]
    turns: dict


class Spoken(BaseModel):
    text: str


def _listed(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


app = FastAPI(title="AI Act assistant")
if origins := _listed(config.ALLOWED_ORIGINS_ENV):
    app.add_middleware(
        CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"]
    )
# Without this check a website could point its own name at 127.0.0.1 and use the server.
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=_listed(config.ALLOWED_HOSTS_ENV, config.DEFAULT_ALLOWED_HOSTS),
)
app.include_router(conversations.router)
app.include_router(library.router)
app.include_router(kept.router)


def _plain_error(status: int) -> Callable:
    async def handler(_: Request, error: Exception) -> JSONResponse:
        return JSONResponse({"detail": error.user_message}, status_code=status)

    return handler


app.add_exception_handler(ConversationGoneError, _plain_error(410))
app.add_exception_handler(BusyError, _plain_error(409))


@app.exception_handler(IndexUnavailableError)
async def database_off(_: Request, error: IndexUnavailableError) -> JSONResponse:
    return JSONResponse({"detail": config.DATABASE_OFF}, status_code=503)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
    """Which field is wrong and why, without repeating the text the user sent."""
    first = error.errors()[0]
    field = ".".join(str(part) for part in first["loc"][1:]) or "body"
    return JSONResponse({"detail": f"{field}: {first['msg']}"}, status_code=422)


@app.get("/api/options")
def options() -> Options:
    return Options(
        models=[
            ModelOption(
                id=model_id,
                name=about["name"],
                input_usd=about["input"],
                output_usd=about["output"],
            )
            for model_id, about in config.CHAT_MODELS.items()
        ],
        default_model=config.ANSWER_MODEL,
        max_question_chars=config.MAX_QUESTION_CHARS,
        max_description_chars=config.MAX_DESCRIPTION_CHARS,
        examples=list(config.EXAMPLE_QUESTIONS),
        has_key=has_key(),
    )


@app.get("/api/usage")
def usage(shared: SharedDep) -> Usage:
    names = {True: "Claude", False: "OpenRouter"}
    return Usage(
        accounts=[
            Account(name=name, spent_usd=shared.ledger.spent(byok=byok), limit_usd=limit)
            for byok, name in names.items()
            if (limit := config.SPEND_LIMITS[byok])
        ],
        turns=shared.log.summary(),
    )


@app.get("/api/results")
def results() -> dict[str, list[dict]]:
    """Every tracked table of the evaluation, by file name."""
    return {
        path.stem: json.loads(pd.read_csv(path).to_json(orient="records"))
        for path in sorted(config.PROCESSED_DIR.glob("*.csv"))
    }


@app.post("/api/transcribe")
async def transcribe(
    request: Request, from_s: Annotated[float, Query(ge=0, allow_inf_nan=False)] = 0.0
) -> Spoken:
    """Speech to text on this computer.

    The recording is the raw body of the request, because a file upload above one megabyte
    would be written to a temporary file. `from_s` leaves out what came before the question,
    such as the voice of the app itself.
    """
    audio = bytearray()
    async for chunk in request.stream():
        audio += chunk
        if len(audio) > config.MAX_AUDIO_BYTES:
            raise HTTPException(413, config.RECORDING_TOO_LONG)
    try:
        text = await run_in_threadpool(voice.transcribe, bytes(audio), from_s=from_s)
    except voice.VoiceError as error:
        raise HTTPException(422, str(error)) from error
    return Spoken(text=mask_personal_data(text))


@app.post("/api/export/pdf")
def export_pdf(export: Export) -> Response:
    name = f"ai-act-{date.today().isoformat()}.pdf"
    return Response(
        conversation_pdf(export, today=date.today()),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
