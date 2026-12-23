"""Ask questions, describe the system they are about, and judge the answers."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from ai_act_assistant import config
from ai_act_assistant.api.services import Services, SharedDep
from ai_act_assistant.api.store import Conversation, Recording
from ai_act_assistant.assistant import AssistantError, InputError
from ai_act_assistant.events import Done, Event, Failed, Refused, ToolUse, Waiting
from ai_act_assistant.kept import content_of
from ai_act_assistant.ledger import BudgetError
from ai_act_assistant.privacy import mask_personal_data
from ai_act_assistant.query import Exchange
from ai_act_assistant.tracing import trace

router = APIRouter(prefix="/api/conversations", tags=["conversations"])
ModelId = Literal[tuple(config.CHAT_MODELS)]


class ConversationId(BaseModel):
    id: str


class Description(BaseModel):
    text: str = Field(max_length=config.MAX_DESCRIPTION_CHARS)


class Question(BaseModel):
    turn_id: str = Field(min_length=1, max_length=config.MAX_ID_CHARS)
    question: str = Field(max_length=config.MAX_QUESTION_CHARS)
    model: ModelId = config.ANSWER_MODEL


class Feedback(BaseModel):
    helpful: bool


class Note(BaseModel):
    note: str = Field("", max_length=config.MAX_NOTE_CHARS)


def conversation(conversation_id: str, shared: SharedDep) -> Conversation:
    return shared.store.get(conversation_id)


def _answer(shared: Services, talk: Conversation, asked: Question) -> Iterator[Event]:
    with trace(talk.id):
        yield from _events(shared, talk, asked)


def _events(shared: Services, talk: Conversation, asked: Question) -> Iterator[Event]:
    tools = []
    for event in shared.assistant.answer(
        asked.question,
        history=tuple(talk.history),
        description=talk.description,
        model_id=asked.model,
    ):
        if isinstance(event, ToolUse) and event.result:
            tools.append(event.name)
        elif isinstance(event, Refused):
            shared.log.refused(asked.turn_id, event)
        elif isinstance(event, Done):
            shared.log.answered(asked.turn_id, event, tools=tools)
            talk.history.append(Exchange(event.question, event.for_history))
        yield event


def _failed(error: Exception) -> Failed:
    """What the user can do about an error; unexpected ones keep their details in the log."""
    known = isinstance(error, (AssistantError, BudgetError, InputError))
    return Failed(message=str(error) if known else config.ANSWER_FAILED)


def start_turn(
    asked: Question, talk: Annotated[Conversation, Depends(conversation)], shared: SharedDep
) -> Recording:
    """Before the first byte is sent, so a conflict can still become a status code."""

    def on_error(error: Exception) -> Failed:
        shared.log.failed(asked.turn_id)
        return _failed(error)

    return talk.start(asked.turn_id, lambda: _answer(shared, talk, asked), on_error)


@router.post("")
def create_conversation(shared: SharedDep) -> ConversationId:
    return ConversationId(id=shared.store.create().id)


@router.delete("/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str, shared: SharedDep) -> None:
    shared.store.remove(conversation_id)


@router.put("/{conversation_id}/description")
def describe_system(
    description: Description,
    talk: Annotated[Conversation, Depends(conversation)],
    shared: SharedDep,
) -> Description:
    """Returns the text as it will be used, with personal data replaced."""
    if not description.text.strip():
        talk.description = ""
        return Description(text="")
    try:
        talk.description = shared.assistant.accept_description(description.text)
    except InputError as error:
        raise HTTPException(422, str(error)) from error
    return Description(text=talk.description)


def unbuffered(response: Response) -> None:
    """A proxy that compresses or buffers would hold the text back until the end."""
    response.headers["Cache-Control"] = "no-store, no-transform"
    response.headers["X-Accel-Buffering"] = "no"


@router.post("/{conversation_id}/turns", dependencies=[Depends(unbuffered)])
def ask(recording: Annotated[Recording, Depends(start_turn)]) -> Iterable[Event]:
    """Answer a question as JSON lines. The same turn id returns the same answer again."""
    yield from recording.read(quiet_s=config.HEARTBEAT_S, waiting=Waiting())


@router.post("/{conversation_id}/turns/{turn_id}/feedback", status_code=204)
def judge(
    turn_id: str,
    feedback: Feedback,
    talk: Annotated[Conversation, Depends(conversation)],
    shared: SharedDep,
) -> None:
    if turn_id not in talk.turns:
        raise HTTPException(404, "This answer is not part of the conversation.")
    shared.log.feedback(turn_id, helpful=feedback.helpful)


@router.post("/{conversation_id}/turns/{turn_id}/keep", status_code=204)
def keep(
    turn_id: str,
    note: Note,
    talk: Annotated[Conversation, Depends(conversation)],
    shared: SharedDep,
) -> None:
    """Store one answer for the error analysis. The only way a text reaches the disk."""
    recording = talk.turns.get(turn_id)
    content = content_of(recording.read(), talk.description) if recording else None
    if content is None:
        raise HTTPException(404, "There is no answer to keep.")
    shared.kept.save(turn_id, content, mask_personal_data(note.note.strip()))
