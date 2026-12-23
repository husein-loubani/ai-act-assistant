"""
Replace personal data with placeholders before a text leaves this computer.

Only data with a fixed form is replaced: email addresses, phone numbers with a country code,
account and card numbers. Names stay, because recognizing them needs a language model that
also takes "Annex" or a product for a person, and a question about the law must arrive
unchanged. The help page tells users not to enter names.
"""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

from ai_act_assistant import config

if TYPE_CHECKING:
    from presidio_analyzer import LocalRecognizer


@lru_cache(maxsize=1)
def _recognizers() -> list[LocalRecognizer]:
    """Imported on first use, because Presidio takes a while to load."""
    from presidio_analyzer import predefined_recognizers as known

    return [
        known.EmailRecognizer(),
        known.IbanRecognizer(),
        known.CreditCardRecognizer(),
        known.PhoneRecognizer(),
    ]


def _counts(entity: str, text: str) -> bool:
    """Without a country code, "2016/679, 2018" could be a phone number too."""
    return entity != "PHONE_NUMBER" or text.startswith(("+", "00"))


def mask_personal_data(text: str) -> str:
    found = [
        (result.start, result.end, config.PLACEHOLDERS[result.entity_type])
        for recognizer in _recognizers()
        for result in recognizer.analyze(text, recognizer.supported_entities, None) or []
        if result.score >= config.PRIVACY_MIN_SCORE
        and _counts(result.entity_type, text[result.start : result.end])
    ]
    kept: list[tuple[int, int, str]] = []
    # The longest span wins where two overlap.
    for start, end, placeholder in sorted(found, key=lambda span: span[0] - span[1]):
        if all(end <= other[0] or start >= other[1] for other in kept):
            kept.append((start, end, placeholder))
    for start, end, placeholder in sorted(kept, reverse=True):
        text = text[:start] + placeholder + text[end:]
    return text
