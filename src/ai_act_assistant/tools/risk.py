"""
The risk class of an AI system, decided by the rules of Articles 5, 6, 50 and 51.

The model's part is to read the user's description and fill in the facts. Which class follows
from the facts is decided here, in the order the law sets: prohibited, high-risk through
Annex III, high-risk as a product, transparency. A fact the user did not give becomes a
question instead of a guess.

Every statement of a result is a fact of its own with its own provisions. When one fact held
several statements, the model put all of its sources behind each of them.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ai_act_assistant.tools.result import Fact, ToolResult

PROHIBITED = {
    "manipulation": ("art_5.1.a", "manipulates people below their awareness and harms them"),
    "exploits_vulnerability": ("art_5.1.b", "exploits age, disability or a social situation"),
    "intimate_images_without_consent": (
        "art_5.1.ba",
        "makes intimate images of a real person without consent",
    ),
    "child_sexual_abuse_material": ("art_5.1.bb", "makes child sexual abuse material"),
    "social_scoring": ("art_5.1.c", "scores people by behavior and treats them worse for it"),
    "crime_prediction_by_profile": ("art_5.1.d", "predicts crimes from profiling alone"),
    "face_scraping": ("art_5.1.e", "collects faces from the internet or CCTV without a target"),
    "emotions_at_work_or_school": (
        "art_5.1.f",
        "infers emotions at work or in education, unless for medical or safety reasons",
    ),
    "sensitive_biometric_categories": (
        "art_5.1.g",
        "sorts people by biometric data into race, religion, politics or sexual orientation",
    ),
    "live_biometric_identification_by_police": (
        "art_5.1.h",
        "identifies people live in public places for law enforcement",
    ),
}
ANNEX_III = {
    "1a": "remote biometric identification",
    "1b": "biometric categorization by sensitive attributes",
    "1c": "emotion recognition",
    "2": "safety of critical infrastructure",
    "3a": "admission to education",
    "3b": "evaluation of learning outcomes",
    "3c": "level of education a person receives",
    "3d": "detection of cheating in tests",
    "4a": "recruitment and selection of people",
    "4b": "decisions on work, promotion, dismissal, tasks or performance",
    "5a": "eligibility for public benefits and services",
    "5b": "creditworthiness and credit scores",
    "5c": "risk and price in life and health insurance",
    "5d": "emergency calls and dispatch",
    "6": "law enforcement",
    "7": "migration, asylum and border control",
    "8a": "help for courts in applying the law",
    "8b": "influence on elections and votes",
}
EXEMPTIONS = {
    "narrow_task": ("art_6.3.a", "performs a narrow procedural task"),
    "improves_finished_work": ("art_6.3.b", "improves the result of finished human work"),
    "finds_deviations": ("art_6.3.c", "finds deviations from earlier decisions, with human review"),
    "prepares_assessment": ("art_6.3.d", "prepares an assessment"),
}
SYSTEMIC_RISK_FLOP = 1e25

ProhibitedPractice = Literal[("none", "unknown", *PROHIBITED)]
AnnexUse = Literal[("none", "unknown", *ANNEX_III)]
Exemption = Literal[("none", "unknown", *EXEMPTIONS)]


def _options(table: dict[str, tuple[str, str]] | dict[str, str]) -> str:
    texts = {key: value if isinstance(value, str) else value[1] for key, value in table.items()}
    return "; ".join(f"{key}: {text}" for key, text in texts.items())


class SystemFacts(BaseModel):
    """What the user said about the system. Use "unknown" or null for anything not said."""

    prohibited_practice: ProhibitedPractice = Field(
        description=f"The practice of Article 5 the system does. {_options(PROHIBITED)}"
    )
    annex_iii_use: AnnexUse = Field(
        description=f"The use listed in Annex III. {_options(ANNEX_III)}"
    )
    exemption: Exemption = Field(
        "unknown",
        description="Only with a use of Annex III: the reason it may pose no significant risk. "
        f"{_options(EXEMPTIONS)}",
    )
    profiling: bool | None = Field(
        None, description="Whether it profiles people, so evaluates them from personal data."
    )
    annex_i_section: Literal["none", "unknown", "A", "B"] = Field(
        "none",
        description="Section of Annex I with the law of the product the system is part of. A: "
        "toys, lifts, medical devices, radio equipment and others; B: vehicles, aviation, "
        "ships, rail, machinery.",
    )
    safety_component: bool | None = Field(
        None, description="Whether it is the product itself or a safety component of it."
    )
    third_party_check: bool | None = Field(
        None, description="Whether that product needs a conformity check by a third party."
    )
    talks_to_people: bool | None = Field(None, description="Whether people interact with it.")
    generates_content: bool | None = Field(
        None, description="Whether it makes text, images, audio or video."
    )
    makes_deep_fakes: bool | None = Field(
        None, description="Whether its content could be taken for real people, places or events."
    )
    senses_emotions_or_categories: bool | None = Field(
        None, description="Whether it recognizes emotions or sorts people by biometric data."
    )
    general_purpose_model: bool | None = Field(
        None, description="Whether the user provides a general-purpose AI model itself."
    )
    training_flop: float | None = Field(None, description="Compute used to train the model.")


QUESTIONS = {
    "prohibited": "Does the system do anything Article 5 prohibits, such as reading emotions at "
    "work or scoring people?",
    "use": "What is the system used for, and for decisions about whom?",
    "profiling": "Does the system profile people, that is, evaluate them from personal data?",
    "exemption": "Does the system only do a narrow or preparatory task, without influence on the "
    "decision?",
    "product": "Is the system itself, or a safety component of, a product that a third party has "
    "to check before sale?",
    "compute": "Was the model trained with more than 10^25 floating-point operations?",
}


def annex_key(use: str) -> str:
    return "anx_III." + (f"{use[:-1]}.{use[-1]}" if use[-1].isalpha() else use)


def _paperwork(who: str) -> Fact:
    return Fact(
        label="Still required",
        value=f"{who} documents the assessment and registers the system before it goes on the "
        "market.",
        references=["art_6.4", "art_49.2"],
    )


def _annex_iii(facts: SystemFacts, questions: list[str]) -> list[Fact]:
    if facts.annex_iii_use in ("none", "unknown"):
        if facts.annex_iii_use == "unknown":
            questions.append(QUESTIONS["use"])
        return []
    listed = annex_key(facts.annex_iii_use)
    use = ANNEX_III[facts.annex_iii_use]
    high = Fact(
        label="High-risk",
        value=f"Annex III lists this use: {use}.",
        references=["art_6.2", listed],
    )
    if facts.exemption in ("none", "unknown") or facts.profiling:
        if facts.exemption == "unknown" and facts.profiling is None:
            questions += [QUESTIONS["exemption"], QUESTIONS["profiling"]]
        if facts.profiling and facts.exemption not in ("none", "unknown"):
            refused = "The exemption does not count, because the system profiles people."
            return [high, Fact(label="No exemption", value=refused, references=["art_6.3"])]
        return [high]
    reference, reason = EXEMPTIONS[facts.exemption]
    if facts.profiling is None:
        questions.append(QUESTIONS["profiling"])
        high.label = "High-risk unless exempted"
        exemption = Fact(
            label="Possible exemption",
            value=f"It may be exempt because it {reason}, but never if it profiles people.",
            references=[reference],
        )
        return [
            high,
            exemption,
            _paperwork("Whoever relies on the exemption"),
        ]
    exempt = Fact(
        label="Not high-risk by exemption",
        value=f"Annex III lists this use ({use}), but the system only {reason} and does not "
        "profile people.",
        references=[listed, reference],
    )
    return [exempt, _paperwork("The provider")]


def _product(facts: SystemFacts, questions: list[str]) -> list[Fact]:
    conditions = (facts.safety_component, facts.third_party_check)
    if facts.annex_i_section == "unknown":
        questions.append(QUESTIONS["product"])
        return []
    if facts.annex_i_section == "none" or False in conditions:
        return []
    value = "It is a product, or a safety component of one, that a third party has to check."
    label = "High-risk"
    if None in conditions:
        questions.append(QUESTIONS["product"])
        label = "High-risk if both conditions are met"
        value = (
            "Two conditions: it is the product or a safety component of it, and a third party "
            "has to check that product."
        )
    found = [
        Fact(label=label, value=value, references=["art_6.1", f"anx_I.{facts.annex_i_section}"])
    ]
    if facts.annex_i_section == "B":
        own_law = (
            "For products of Section B, Article 2(2) leaves most requirements to the law of the "
            "product."
        )
        found.append(Fact(label="Which law", value=own_law, references=["art_2.2"]))
    return found


def _transparency(facts: SystemFacts) -> list[Fact]:
    duties = [
        (facts.talks_to_people, "art_50.1", "people are told that they deal with an AI system"),
        (facts.generates_content, "art_50.2", "its content is marked as made by AI"),
        (
            facts.senses_emotions_or_categories,
            "art_50.3",
            "people are told that it recognizes emotions or categories",
        ),
        (facts.makes_deep_fakes, "art_50.4", "deep fakes are disclosed"),
    ]
    return [
        Fact(
            label="Transparency duty",
            value=f"{text[0].upper()}{text[1:]}.",
            references=[reference],
        )
        for applies, reference, text in duties
        if applies
    ]


def _model(facts: SystemFacts, questions: list[str]) -> list[Fact]:
    if not facts.general_purpose_model:
        return []
    if facts.training_flop is None:
        questions.append(QUESTIONS["compute"])
    if facts.training_flop and facts.training_flop > SYSTEMIC_RISK_FLOP:
        return [
            Fact(
                label="General-purpose AI model with systemic risk",
                value="More than 10^25 operations of training compute: presumed to have "
                "high-impact capabilities.",
                references=["art_51.1", "art_51.2"],
            ),
            Fact(
                label="Notice",
                value="Its provider notifies the Commission.",
                references=["art_52.1"],
            ),
            Fact(
                label="Duties",
                value="Its provider has the duties of Articles 53 and 55.",
                references=["art_53.1", "art_55.1"],
            ),
        ]
    duties = "Its provider has the duties of Article 53."
    return [Fact(label="General-purpose AI model", value=duties, references=["art_53.1"])]


def classify_system(facts: SystemFacts) -> ToolResult:
    title = "Risk class"
    if facts.prohibited_practice in PROHIBITED:
        reference, reason = PROHIBITED[facts.prohibited_practice]
        prohibited = Fact(
            label="Prohibited",
            value=f"A system that {reason} may not be sold or used.",
            references=[reference],
        )
        return ToolResult(
            title=title,
            summary="Article 5 prohibits the practice, so no other class matters. Check the "
            "exceptions in its text.",
            facts=[prohibited],
        )
    questions = [QUESTIONS["prohibited"]] if facts.prohibited_practice == "unknown" else []
    found = [
        *_annex_iii(facts, questions),
        *_product(facts, questions),
        *_transparency(facts),
        *_model(facts, questions),
    ]
    if not found and questions:
        found = [Fact(label="Not decided yet", value="The answers below decide the class.")]
    elif not found:
        found = [
            Fact(
                label="Minimal risk",
                value="None of the practices of Article 5, the uses of Annex III and the products "
                "of Annex I applies.",
                references=["art_6.1", "art_6.2"],
            ),
            Fact(
                label="Duty that remains",
                value="AI literacy of the staff, and nothing else.",
                references=["art_4.1"],
            ),
        ]
    summary = "Decided from the facts you gave, in the order of the law. This is not legal advice."
    return ToolResult(
        title=title, summary=summary, facts=found, questions=list(dict.fromkeys(questions))
    )
