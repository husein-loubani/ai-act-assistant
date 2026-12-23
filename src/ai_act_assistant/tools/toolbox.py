"""
The six tools, described once for the assistant and for the MCP server.

A tool takes checked arguments and returns two things: the text the model reads and the
result the app shows as a card. Whatever provision a tool relies on becomes a numbered
source, so an answer built on a tool can be checked like any other.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel, Field, ValidationError

from ai_act_assistant import config
from ai_act_assistant.corpus import Corpus
from ai_act_assistant.corpus.names import provision_name
from ai_act_assistant.corpus.passages import covers
from ai_act_assistant.search.references import find_references
from ai_act_assistant.search.searcher import Searcher, SearchRequest
from ai_act_assistant.sources import SourceList
from ai_act_assistant.tools.dates import check_dates
from ai_act_assistant.tools.duties import RiskClass, Role, list_duties
from ai_act_assistant.tools.fines import CompanySize, Infringement, calculate_fine
from ai_act_assistant.tools.result import Fact, ToolResult
from ai_act_assistant.tools.risk import SystemFacts, classify_system

Output = tuple[str, ToolResult]


class SearchArguments(BaseModel):
    query: str = Field(
        min_length=3,
        max_length=config.MAX_QUESTION_CHARS,
        description="What to look for, in the words of the law where you know them.",
    )


class ReadArguments(BaseModel):
    reference: str = Field(
        max_length=config.MAX_REFERENCE_CHARS,
        description='An article or annex of the AI Act, such as "Article 26" or "Annex III".',
    )


class DateArguments(BaseModel):
    provisions: list[str] = Field(
        min_length=1,
        max_length=config.MAX_DATE_PROVISIONS,
        description="The provisions whose start matters, not Article 113 itself. For high-risk "
        'systems "Annex III" or "Annex I"; otherwise for example "Article 50(2)".',
    )


class FineArguments(BaseModel):
    infringement: Infringement | None = Field(
        None,
        description="Leave it out when the user names no infringement; the result then has the "
        "ceiling of each kind. prohibited_practice: Article 5. operator_duty: duties of providers, "
        "deployers, importers, distributors, and transparency under Article 50. "
        "wrong_information: wrong or misleading information to an authority. model_provider: "
        "duties of the provider of a general-purpose AI model.",
    )
    company_size: CompanySize = Field(
        "unknown",
        description="sme: SME or start-up, fewer than 250 people and at most EUR 50 million "
        "turnover. smc: small mid-cap, fewer than 750 people and at most EUR 150 million "
        "turnover. large: any larger company. not_a_company: a person or body that is no company.",
    )
    annual_turnover_eur: float | None = Field(
        None, ge=0, description="Worldwide turnover of the last financial year in euros."
    )


class DutyArguments(BaseModel):
    role: Role = Field(
        description="provider: develops the system or sells it under its own name. deployer: "
        "uses it at work. importer, distributor, authorised_representative: as in Article 3."
    )
    risk_class: RiskClass = Field(
        description="high_risk: a use of Annex III. high_risk_product: in a product of Annex I. "
        "transparency: a case of Article 50. model: a general-purpose AI model."
    )
    employer: bool | None = Field(
        None, description="Whether a deployer uses the system on its own workers."
    )
    public_body: bool | None = Field(
        None,
        description="Whether a deployer is a public body, provides a public service, or uses the "
        "system for credit scores or life and health insurance.",
    )


@dataclass(frozen=True)
class ToolSpec:
    name: str
    # What the user sees while the tool runs.
    title: str
    description: str
    arguments: type[BaseModel]
    run: Callable[[BaseModel, SourceList], Output]


def _one_line(error: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(map(str, item['loc'])) or 'arguments'}: {item['msg']}"
        for item in error.errors(include_input=False, include_url=False)
    )


class Toolbox:
    def __init__(self, corpus: Corpus, searcher: Searcher, *, today: date | None = None) -> None:
        self.corpus = corpus
        self.searcher = searcher
        self._today = today
        self.specs = (
            ToolSpec(
                "search_law",
                "Search the law and the guidelines",
                "Search the AI Act and the Commission guidelines. Use it when the sources you "
                "have do not answer the question.",
                SearchArguments,
                self._search,
            ),
            ToolSpec(
                "read_provision",
                "Read a provision",
                "Read an article or annex of the AI Act in full. Use it when a source shows only "
                "a part of a provision, or refers to another one that matters.",
                ReadArguments,
                self._read,
            ),
            ToolSpec(
                "classify_system",
                "Find the risk class",
                "Decide whether an AI system is prohibited, high-risk, subject to transparency "
                "duties or of minimal risk. Use it when the user describes a system and asks "
                "what applies to it.",
                SystemFacts,
                lambda facts, sources: self._cite(classify_system(facts), sources),
            ),
            ToolSpec(
                "check_dates",
                "Check dates of application",
                "Tell from when provisions apply, seen from today, with the rules for systems "
                "already in use. Use it for every question about a deadline or a date.",
                DateArguments,
                self._dates,
            ),
            ToolSpec(
                "calculate_fine",
                "Calculate the highest fine",
                "Calculate the highest possible fine for an infringement by the size and turnover "
                "of the company. Use it for every question about the amount of a fine.",
                FineArguments,
                lambda given, sources: self._cite(
                    calculate_fine(
                        given.infringement, given.company_size, given.annual_turnover_eur
                    ),
                    sources,
                ),
            ),
            ToolSpec(
                "list_duties",
                "List the duties",
                "List what a provider, deployer, importer or distributor has to do for a system "
                "of a known risk class. Use it when the user asks for their duties.",
                DutyArguments,
                lambda given, sources: self._cite(
                    list_duties(
                        given.role,
                        given.risk_class,
                        employer=given.employer,
                        public_body=given.public_body,
                    ),
                    sources,
                ),
            ),
        )
        self._by_name = {spec.name: spec for spec in self.specs}

    def title(self, name: str) -> str:
        return self._by_name[name].title

    def run(self, name: str, arguments: dict, sources: SourceList) -> Output:
        """Raises ValueError with a message the model can act on."""
        spec = self._by_name[name]
        try:
            given = spec.arguments.model_validate(arguments)
        except ValidationError as error:
            raise ValueError(f"Wrong arguments. {_one_line(error)}") from None
        return spec.run(given, sources)

    def _cite(self, result: ToolResult, sources: SourceList) -> Output:
        numbers = {ref: sources.add_reference(ref, (result.title,)) for ref in result.references}
        return result.to_text(numbers), result

    def _reference(self, name: str) -> str:
        found = find_references(name)
        if not found:
            raise ValueError(f'"{name}" is not an article or annex of the AI Act.')
        if not self.corpus.has(found[0]):
            raise ValueError(f"The AI Act has no {provision_name(found[0])}.")
        return found[0]

    def _search(self, given: SearchArguments, sources: SourceList) -> Output:
        result = self.searcher.search(SearchRequest(given.query))
        numbers = [sources.add(hit.passage, hit.found_by) for hit in result.hits]
        facts = [
            Fact(
                label=hit.passage.label,
                value=hit.passage.heading.rpartition(" > ")[2],
                references=[
                    ref.partition("/")[2]
                    for ref in hit.passage.refs
                    if hit.passage.document == config.LAW
                ],
            )
            for hit in result.hits
        ]
        summary = f"{len(facts)} passages for “{given.query}”."
        return sources.to_text(numbers), ToolResult(
            title="Search", summary=f"{summary} {result.notice}".strip(), facts=facts
        )

    def _read(self, given: ReadArguments, sources: SourceList) -> Output:
        reference = self._reference(given.reference)
        whole = reference.partition(".")[0]
        passages = self.corpus.holding(whole)
        wanted = f"{config.LAW}/{reference}"
        # The part that was asked for comes first if the whole is too long to read.
        first = sorted(passages, key=lambda p: not any(covers(wanted, ref) for ref in p.refs))
        chosen, size = [], 0
        for passage in first:
            size += len(passage.text)
            if chosen and size > config.READ_MAX_CHARS:
                break
            chosen.append(passage)
        numbers = [sources.add(passage, ("read",)) for passage in passages if passage in chosen]
        name, left_out = provision_name(whole), len(passages) - len(chosen)
        note = f" {left_out} more parts are not shown; read them by paragraph." if left_out else ""
        heading = chosen[0].heading.rpartition(" > ")[2]
        result = ToolResult(
            title="Provision",
            summary=f"{name}, {len(chosen)} parts.{note}",
            facts=[Fact(label=name, value=heading, references=[whole])],
        )
        return f"{sources.to_text(numbers)}{note}", result

    def _dates(self, given: DateArguments, sources: SourceList) -> Output:
        references = [self._reference(name) for name in given.provisions]
        today = self._today or date.today()
        return self._cite(check_dates(references, self.corpus, today=today), sources)
