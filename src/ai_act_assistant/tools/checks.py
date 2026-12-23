"""
Compare the rules written in the tools with the text of the law.

The tools hold amounts, dates and references as Python values. Whenever the law is loaded,
every reference has to exist in it and every number has to stand in the provision the tool
cites, so an amendment cannot leave a tool behind without anyone noticing.
"""

from __future__ import annotations

from ai_act_assistant import config
from ai_act_assistant.corpus import Corpus
from ai_act_assistant.corpus.passages import covers
from ai_act_assistant.tools.dates import TRANSITIONS
from ai_act_assistant.tools.duties import DUTIES, LITERACY, REGISTER, RIGHTS, WORKERS
from ai_act_assistant.tools.fines import FINE_RULES
from ai_act_assistant.tools.risk import ANNEX_III, EXEMPTIONS, PROHIBITED, annex_key

RISK_REFERENCES = {
    *("art_2.2", "art_4.1", "art_6.1", "art_6.2", "art_6.3", "art_6.4", "art_49.2"),
    *("art_50.1", "art_50.2", "art_50.3", "art_50.4", "art_51.1", "art_51.2", "art_52.1"),
    *("art_53.1", "art_55.1", "anx_I.A", "anx_I.B"),
}
# Words that have to stand in a provision for a rule of the tools to be right.
WORDING = {
    "art_111.2": ("2 August 2030", "significant changes"),
    "art_111.3": ("2 August 2025", "2 August 2027"),
    "art_111.4": ("2 August 2026", "2 December 2026", "Article 50(2)"),
    "art_99.6": ("whichever thereof is lower",),
    "art_99.6a": ("paragraphs 4 and 5", "whichever is lower"),
    "art_51.2": ("10^25",),
    "art_26.6": ("six months",),
    "art_18.1": ("10 years",),
    "art_23.5": ("10 years",),
    "art_52.1": ("two weeks",),
}


def used_references() -> set[str]:
    duties = [duty for group in DUTIES.values() for duty in group]
    return {
        *RISK_REFERENCES,
        *(reference for duty in duties for reference in duty.references),
        *(ref for duty in (LITERACY, WORKERS, RIGHTS, REGISTER) for ref in duty.references),
        *(reference for reference, _ in (*PROHIBITED.values(), *EXEMPTIONS.values())),
        *(annex_key(use) for use in ANNEX_III),
        *(rule.reference for rule in FINE_RULES.values()),
        *(reference for rule in FINE_RULES.values() for reference in rule.lower_for.values()),
        *(rule.reference for rule in TRANSITIONS),
    }


def _spaced(amount: int) -> str:
    """35000000 as the law writes it: 35 000 000."""
    return f"{amount:,}".replace(",", " ")


def check_rules(corpus: Corpus) -> list[str]:
    """What the tools say that the law does not; empty when they agree."""
    problems = [
        f"{reference} is not in the law"
        for reference in sorted(used_references())
        if not corpus.has(reference)
    ]
    wording = dict(WORDING)
    for rule in FINE_RULES.values():
        wording[rule.reference] = (_spaced(rule.amount), f"{rule.percent} %")
    for reference, phrases in wording.items():
        wanted = f"{config.LAW}/{reference}"
        texts = [p.text for p in corpus.passages if any(covers(wanted, ref) for ref in p.refs)]
        problems += [
            f'{reference} does not say "{phrase}"'
            for phrase in phrases
            if not any(phrase in text for text in texts)
        ]
    return problems
