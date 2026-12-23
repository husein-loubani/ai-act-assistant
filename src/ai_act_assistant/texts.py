"""Prompts shipped with the package, and the handling of text that comes from outside."""

from __future__ import annotations

import re
from importlib import resources

from ai_act_assistant import config

CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
TAG_LIKE = re.compile(rf"<(\s*/?\s*(?:{'|'.join(config.DELIMITER_TAGS)})\b)", re.IGNORECASE)


def load_prompt(name: str) -> str:
    path = resources.files("ai_act_assistant").joinpath(f"prompts/{name}.md")
    return path.read_text(encoding="utf-8").strip()


def clean(text: str) -> str:
    return CONTROL_CHARACTERS.sub("", text).strip()


def wrap_untrusted(tag: str, text: str) -> str:
    """Put a text between tags it cannot close or imitate."""
    escaped = TAG_LIKE.sub(r"&lt;\1", text)
    return f"<{tag}>\n{escaped}\n</{tag}>"
