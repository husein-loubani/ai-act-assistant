"""
Traces of every answer in Langfuse: which model and tool ran, for how long, with how many tokens.

Without Langfuse keys in the environment nothing here does anything. With them, the texts of
questions, sources and answers are still left out, because users are told that no text is kept.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from typing import Any

from langchain_core.tracers.context import register_configure_hook
from langfuse import Langfuse, propagate_attributes
from langfuse.langchain import CallbackHandler

LANGFUSE_KEYS = ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY")
TRACE_NAME = "answer"
LEFT_OUT = "[text not recorded]"

# LangChain hands this handler to every model and tool that runs while it is set, so the
# assistant itself knows nothing about tracing.
_handler: ContextVar[CallbackHandler | None] = ContextVar("langfuse_handler", default=None)
register_configure_hook(_handler, inheritable=True)


def leave_out(*, data: Any, **_: Any) -> str | None:
    return None if data is None else LEFT_OUT


@lru_cache(maxsize=1)
def client() -> Langfuse | None:
    if not all(os.environ.get(name) for name in LANGFUSE_KEYS):
        return None
    return Langfuse(mask=leave_out)


@contextmanager
def trace(session_id: str) -> Iterator[None]:
    """One answer as a trace; the traces of a conversation form a session."""
    langfuse = client()
    if langfuse is None:
        yield
        return
    with (
        langfuse.start_as_current_observation(name=TRACE_NAME),
        propagate_attributes(session_id=session_id, trace_name=TRACE_NAME),
    ):
        token = _handler.set(CallbackHandler())
        try:
            yield
        finally:
            _handler.reset(token)
