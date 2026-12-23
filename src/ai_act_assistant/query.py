"""
Translate a question into searches: the same question complete, in legal words and broader.

"Can I do that at work?" finds nothing by itself. One call to a small model writes the
question out with what the conversation says, adds phrasings in the language of the law
(multi-query), a broader question (step-back) or others from the list in the settings, and
names documents and provisions to filter by (structured retrieval). Which kinds are worth
using was measured; see the results table.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel, Field, create_model

from ai_act_assistant import config
from ai_act_assistant.ledger import BudgetError
from ai_act_assistant.search.references import find_references
from ai_act_assistant.search.searcher import SearchRequest
from ai_act_assistant.texts import load_prompt, wrap_untrusted


@dataclass(frozen=True)
class Exchange:
    question: str
    answer: str


@dataclass(frozen=True)
class Translation:
    question: str
    variants: tuple[str, ...] = ()
    references: tuple[str, ...] = ()
    documents: tuple[str, ...] = ()
    notice: str = ""

    def to_request(self, original: str) -> SearchRequest:
        """The user's own words stay part of the search, in case the translation missed them."""
        own = (original,) if original != self.question else ()
        return SearchRequest(self.question, (*self.variants, *own), self.references, self.documents)


def translation_schema(kinds: Sequence[str]) -> type[BaseModel]:
    documents = Literal[tuple(config.DOCUMENTS)]
    fields = {
        "question": (str, Field(description=config.TRANSLATION_QUESTION)),
        "documents": (list[documents], Field(description=config.TRANSLATION_DOCUMENTS)),
        "references": (list[str], Field(description=config.TRANSLATION_REFERENCES)),
        **{kind: (list[str], Field(description=config.TRANSLATION_KINDS[kind])) for kind in kinds},
    }
    return create_model("Translation", **fields)


class Translator:
    def __init__(
        self,
        model: BaseChatModel,
        kinds: Sequence[str] = config.TRANSLATIONS,
        guidance: str | None = None,
    ) -> None:
        """`guidance` is how to word the searches; what is data and what is not stays fixed."""
        guidance = guidance or load_prompt("translate_guidance")
        self.prompt = load_prompt("translate").format(guidance=guidance)
        self.kinds = tuple(kinds)
        self.schema = translation_schema(self.kinds)
        self._model = model.with_structured_output(self.schema, method="json_schema")

    def translate(self, question: str, history: Sequence[Exchange] = ()) -> Translation:
        recent = history[-config.TRANSLATION_HISTORY :]
        earlier = "\n\n".join(f"User: {item.question}\nAssistant: {item.answer}" for item in recent)
        parts = [wrap_untrusted("earlier", earlier)] if earlier else []
        text = "\n\n".join([*parts, wrap_untrusted("question", question)])
        try:
            found = self._model.invoke([("system", self.prompt), ("human", text)])
        except BudgetError:
            raise
        # Whatever went wrong, the question itself can still be searched for.
        except Exception:
            return Translation(question, notice=config.TRANSLATION_FAILED)
        variants = [text for kind in self.kinds for text in getattr(found, kind) if text.strip()]
        references = [ref for name in found.references for ref in find_references(name)]
        return Translation(
            found.question.strip() or question,
            tuple(dict.fromkeys(variants)),
            tuple(dict.fromkeys(references)),
            tuple(dict.fromkeys(found.documents)),
        )
