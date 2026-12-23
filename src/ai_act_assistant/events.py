"""What the assistant reports while it works. The web app and the command line read these."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from ai_act_assistant import config
from ai_act_assistant.sources import Source, describe
from ai_act_assistant.tools.result import ToolResult

StepName = Literal["guard", "translate", "search", "answer"]


class SourceCard(BaseModel):
    number: int
    id: str
    document: str
    document_title: str
    rank: str
    provision: str
    label: str
    heading: str
    text: str
    refs: list[str]
    about: str
    amended: bool
    applies: str
    page: int | None
    found_by: list[str]

    @classmethod
    def of(cls, source: Source) -> SourceCard:
        passage = source.passage
        document = config.DOCUMENTS[passage.document]
        return cls(
            number=source.number,
            id=passage.id,
            document=passage.document,
            document_title=document["title"],
            rank=document["rank"],
            provision=passage.provision,
            label=passage.label,
            heading=passage.heading.rpartition(" > ")[2],
            text=passage.text,
            refs=list(passage.refs),
            about=describe(passage),
            amended=passage.amended,
            applies=passage.applies,
            page=passage.page,
            found_by=list(source.found_by),
        )


class Step(BaseModel):
    type: Literal["step"] = "step"
    name: StepName
    status: Literal["running", "done"]
    # What the step found, in words for the user.
    details: list[str] = Field(default_factory=list)
    seconds: float | None = None


class SourcesFound(BaseModel):
    """All sources so far; sent again when a tool adds some."""

    type: Literal["sources"] = "sources"
    sources: list[SourceCard]


class ToolUse(BaseModel):
    """Sent when a tool starts, and again with its result or error."""

    type: Literal["tool"] = "tool"
    id: str
    name: str
    title: str
    arguments: dict
    result: ToolResult | None = None
    error: str | None = None


class AnswerStarted(BaseModel):
    """A new text begins; what was streamed before it was not the answer."""

    type: Literal["answer_started"] = "answer_started"


class Text(BaseModel):
    type: Literal["text"] = "text"
    text: str


class Refused(BaseModel):
    type: Literal["refused"] = "refused"
    kind: str
    action: Literal["rephrase", "block"]
    text: str
    cost_usd: float


class Done(BaseModel):
    type: Literal["done"] = "done"
    # The question as the models saw it, without personal data.
    question: str = ""
    text: str
    # The answer with the names of its sources instead of numbers, for later turns.
    for_history: str
    cited: list[int]
    problems: list[str]
    notices: list[str]
    model: str
    input_tokens: int
    cached_tokens: int
    output_tokens: int
    cost_usd: float
    seconds: float


class Failed(BaseModel):
    """Nothing was answered; the question can be sent again."""

    type: Literal["failed"] = "failed"
    message: str


class Waiting(BaseModel):
    """Nothing happened for a while. It keeps the connection from being closed."""

    type: Literal["waiting"] = "waiting"


Event = Annotated[
    Step | SourcesFound | ToolUse | AnswerStarted | Text | Refused | Done | Failed | Waiting,
    Field(discriminator="type"),
]
