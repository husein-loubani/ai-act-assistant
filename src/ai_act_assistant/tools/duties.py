"""
Who has to do what: the duties of each role in each risk class, with their dates.

Some duties for high-risk systems stand in chapters that apply already, such as registration
(Article 49). They still start with Article 6, because before that date no system counts as
high-risk.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ai_act_assistant import config
from ai_act_assistant.corpus.timeline import (
    FIRST_CHAPTERS,
    GENERAL,
    HIGH_RISK,
    MODELS_AND_PENALTIES,
    Milestone,
)
from ai_act_assistant.tools.result import Fact, ToolResult

Role = Literal["provider", "deployer", "importer", "distributor", "authorised_representative"]
RiskClass = Literal[
    "high_risk", "high_risk_product", "transparency", "model", "model_systemic_risk", "minimal"
]
CLASS_NAMES = {
    "high_risk": "a high-risk system of Annex III",
    "high_risk_product": "a high-risk system in a product of Annex I",
    "transparency": "a system with transparency duties",
    "model": "a general-purpose AI model",
    "model_systemic_risk": "a general-purpose AI model with systemic risk",
    "minimal": "a system of minimal risk",
}


@dataclass(frozen=True)
class Duty:
    text: str
    references: tuple[str, ...]


PROVIDER_HIGH_RISK = (
    Duty(
        "Meet the requirements: risk management, data quality, documentation, logs, instructions, "
        "human oversight, accuracy and security",
        ("art_16.a", "art_9.1", "art_10.1", "art_11.1", "art_12.1", "art_13.1", "art_14.1"),
    ),
    Duty("Run a quality management system", ("art_17.1",)),
    Duty("Keep the documentation for 10 years and the logs", ("art_18.1", "art_19.1")),
    Duty(
        "Pass the conformity assessment, sign the declaration and affix the CE marking",
        ("art_16.f", "art_47.1", "art_48.1"),
    ),
    Duty("Correct, withdraw or recall a system that breaks the rules", ("art_20.1",)),
    Duty("Monitor the system on the market and report serious incidents", ("art_72.1", "art_73.1")),
)
DUTIES: dict[tuple[str, str], tuple[Duty, ...]] = {
    ("provider", "high_risk"): (
        *PROVIDER_HIGH_RISK,
        Duty("Register the system in the EU database", ("art_49.1",)),
    ),
    ("provider", "high_risk_product"): PROVIDER_HIGH_RISK,
    ("deployer", "high_risk"): (
        Duty("Use the system as its instructions say", ("art_26.1",)),
        Duty("Give trained people the human oversight", ("art_26.2",)),
        Duty("Check that the input data you control is relevant", ("art_26.4",)),
        Duty("Monitor the system and report risks and serious incidents", ("art_26.5",)),
        Duty("Keep the logs for at least six months", ("art_26.6",)),
        Duty("Tell people that the system helps decide about them", ("art_26.11",)),
        Duty("Explain a decision to a person it affects, on request", ("art_86.1",)),
    ),
    ("deployer", "high_risk_product"): (
        Duty("Use the system as its instructions say", ("art_26.1",)),
        Duty("Give trained people the human oversight", ("art_26.2",)),
        Duty("Monitor the system and report risks and serious incidents", ("art_26.5",)),
        Duty("Keep the logs for at least six months", ("art_26.6",)),
    ),
    ("provider", "transparency"): (
        Duty("Tell people that they deal with an AI system", ("art_50.1",)),
        Duty("Mark generated content in a machine-readable way", ("art_50.2",)),
    ),
    ("deployer", "transparency"): (
        Duty(
            "Tell people when a system recognizes emotions or biometric categories", ("art_50.3",)
        ),
        Duty("Disclose deep fakes, and AI texts on matters of public interest", ("art_50.4",)),
    ),
    ("provider", "model"): (
        Duty("Keep technical documentation for the authorities", ("art_53.1.a",)),
        Duty("Inform the providers who build on the model", ("art_53.1.b",)),
        Duty("Have a policy for copyright law", ("art_53.1.c",)),
        Duty("Publish a summary of the training content", ("art_53.1.d",)),
    ),
}
DUTIES["provider", "model_systemic_risk"] = (
    *DUTIES["provider", "model"],
    Duty("Notify the Commission within two weeks", ("art_52.1",)),
    Duty("Evaluate the model and reduce systemic risks", ("art_55.1.a", "art_55.1.b")),
    Duty("Report serious incidents and keep the model secure", ("art_55.1.c", "art_55.1.d")),
)
for risk_class in ("high_risk", "high_risk_product"):
    DUTIES["importer", risk_class] = (
        Duty("Check the assessment, documentation and CE marking before import", ("art_23.1",)),
        Duty("Put your name and address on the system", ("art_23.3",)),
        Duty("Keep the certificate and the declaration for 10 years", ("art_23.5",)),
    )
    DUTIES["distributor", risk_class] = (
        Duty("Check the CE marking, declaration and instructions before sale", ("art_24.1",)),
        Duty("Do not sell a system that breaks the rules", ("art_24.2",)),
    )
    DUTIES["authorised_representative", risk_class] = (
        Duty("Act under a written mandate and check the documentation", ("art_22.3",)),
    )

LITERACY = Duty("Support the AI literacy of your staff", ("art_4.1",))
WORKERS = Duty("Tell the workers and their representatives before use", ("art_26.7",))
RIGHTS = Duty("Assess the effect on fundamental rights before use", ("art_27.1",))
REGISTER = Duty("Register the use in the EU database", ("art_26.8", "art_49.3"))
RIGHTS_QUESTION = (
    "Is the deployer a public body, does it provide a public service, or is the system used for "
    "credit scores or life and health insurance? Then Article 27 requires a fundamental rights "
    "impact assessment."
)
EMPLOYER_QUESTION = "Is the system used at the workplace, on the deployer's own workers?"


def _date(risk_class: str) -> Milestone:
    by_class = {
        "high_risk": HIGH_RISK[0],
        "high_risk_product": HIGH_RISK[1],
        "transparency": GENERAL,
        "model": MODELS_AND_PENALTIES,
        "model_systemic_risk": MODELS_AND_PENALTIES,
    }
    return by_class.get(risk_class, FIRST_CHAPTERS)


def list_duties(
    role: Role,
    risk_class: RiskClass,
    *,
    employer: bool | None = None,
    public_body: bool | None = None,
) -> ToolResult:
    duties = list(DUTIES.get((role, risk_class), ()))
    questions = []
    if role == "deployer" and risk_class == "high_risk":
        if employer:
            duties.insert(0, WORKERS)
        elif employer is None:
            questions.append(EMPLOYER_QUESTION)
        if public_body:
            duties += [RIGHTS, REGISTER]
        elif public_body is None:
            questions.append(RIGHTS_QUESTION)
    start = _date(risk_class)
    facts = [
        Fact(label=duty.text, value=f"from {start}", references=list(duty.references))
        for duty in duties
    ]
    if role in ("provider", "deployer") and not risk_class.startswith("model"):
        facts.append(
            Fact(
                label=LITERACY.text,
                value=f"from {FIRST_CHAPTERS}",
                references=list(LITERACY.references),
            )
        )
    count = len(facts)
    if duties and risk_class.startswith("high_risk"):
        facts.append(
            Fact(
                label="Why this date",
                value="the rules that make a system high-risk begin on this day, so an article "
                "that applies earlier has no high-risk system to cover before it",
                references=[config.TIMELINE_ARTICLE],
            )
        )
    who = f"The {role.replace('_', ' ')} of {CLASS_NAMES[risk_class]}"
    summary = f"{who} has {count} duties." if count else f"{who} has no duties of its own."
    return ToolResult(title="Duties", summary=summary, facts=facts, questions=questions)
