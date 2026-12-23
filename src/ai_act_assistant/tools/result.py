"""The one shape every tool answers in, so the app can show each of them as the same card."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from pydantic import BaseModel, Field

from ai_act_assistant.corpus.names import provision_name


class Fact(BaseModel):
    label: str
    value: str
    references: list[str] = Field(default_factory=list)


class ToolResult(BaseModel):
    title: str
    summary: str
    facts: list[Fact] = Field(default_factory=list)
    # What the user has to say before the result is complete.
    questions: list[str] = Field(default_factory=list)

    @property
    def references(self) -> list[str]:
        """Every provision behind the result, in order and once."""
        return list(dict.fromkeys(ref for fact in self.facts for ref in fact.references))

    def to_text(self, numbers: Mapping[str, Sequence[int]] | None = None) -> str:
        """The result as the model reads it, with the source number of every provision."""

        def name(reference: str) -> str:
            found = "".join(f"[{number}]" for number in (numbers or {}).get(reference, ()))
            return f"{provision_name(reference)} {found}".strip()

        lines = [f"{self.title}: {self.summary}"]
        for fact in self.facts:
            names = ", ".join(map(name, fact.references))
            lines.append(f"- {fact.label}: {fact.value}" + (f" ({names})" if names else ""))
        if self.questions:
            lines.append("Ask the user: " + " ".join(self.questions))
        return "\n".join(lines)
