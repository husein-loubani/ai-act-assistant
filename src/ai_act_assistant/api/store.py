"""
Running conversations, in memory only.

An answer takes about ten seconds, long enough for a phone to lose its connection. Every
question therefore carries an id chosen by the browser. The work for it runs in a thread of
its own and records its events, so sending the same id again reads the recording from the
start instead of asking, and paying, a second time.
"""

from __future__ import annotations

import logging
import threading
import time
import traceback
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from ai_act_assistant import config
from ai_act_assistant.query import Exchange

logger = logging.getLogger(__name__)


class ConversationGoneError(LookupError):
    user_message = (
        "The server no longer has this conversation, because it was restarted or idle for hours. "
        "Your text is kept; send it again to go on in a new conversation."
    )


class BusyError(RuntimeError):
    user_message = "Another question of this conversation is still being answered."


class Recording:
    """The events of one piece of work, readable from the start by any number of readers."""

    def __init__(
        self,
        work: Callable[[], Iterable[Any]],
        on_error: Callable[[Exception], Any] | None = None,
    ) -> None:
        self.failed = False
        self.finished = False
        self._events: list[Any] = []
        self._changed = threading.Condition()
        threading.Thread(target=self._run, args=(work, on_error), daemon=True).start()

    def _add(self, event: Any) -> None:
        with self._changed:
            self._events.append(event)
            self._changed.notify_all()

    def _run(
        self, work: Callable[[], Iterable[Any]], on_error: Callable[[Exception], Any] | None
    ) -> None:
        try:
            for event in work():
                self._add(event)
        except Exception as error:
            self.failed = True
            # Where it happened, without the message: that can quote what the user wrote.
            frames = "".join(traceback.format_tb(error.__traceback__))
            logger.warning("A turn failed with %s\n%s", type(error).__name__, frames)
            if on_error:
                self._add(on_error(error))
        finally:
            with self._changed:
                self.finished = True
                self._changed.notify_all()

    def read(self, *, quiet_s: float | None = None, waiting: Any = None) -> Iterator[Any]:
        """Every event so far and to come; `waiting` whenever nothing came for `quiet_s`."""
        position = 0
        while True:
            with self._changed:
                came = self._changed.wait_for(
                    lambda seen=position: len(self._events) > seen or self.finished,
                    timeout=quiet_s,
                )
                new = self._events[position:]
                over = self.finished
            if not came:
                yield waiting
                continue
            yield from new
            position += len(new)
            if over and position == len(self._events):
                return


@dataclass
class Conversation:
    id: str = field(default_factory=lambda: uuid4().hex)
    description: str = ""
    history: list[Exchange] = field(default_factory=list)
    used: float = 0.0
    turns: dict[str, Recording] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def start(
        self,
        turn_id: str,
        work: Callable[[], Iterable[Any]],
        on_error: Callable[[Exception], Any] | None = None,
    ) -> Recording:
        """The recording of a turn: a new one, or the one that exists unless it failed."""
        with self._lock:
            known = self.turns.get(turn_id)
            if known and not known.failed:
                return known
            if any(not recording.finished for recording in self.turns.values()):
                raise BusyError
            self.turns[turn_id] = Recording(work, on_error)
            return self.turns[turn_id]


class ConversationStore:
    def __init__(
        self,
        *,
        clock: Callable[[], float] = time.monotonic,
        lifetime_s: float = config.CONVERSATION_LIFETIME_S,
        limit: int = config.MAX_CONVERSATIONS,
    ) -> None:
        self._conversations: dict[str, Conversation] = {}
        self._lock = threading.Lock()
        self._clock = clock
        self._lifetime_s = lifetime_s
        self._limit = limit

    def _forget_old(self) -> None:
        oldest = self._clock() - self._lifetime_s
        kept = {key: item for key, item in self._conversations.items() if item.used >= oldest}
        by_use = sorted(kept.values(), key=lambda item: item.used, reverse=True)
        self._conversations = {item.id: item for item in by_use[: self._limit]}

    def create(self) -> Conversation:
        conversation = Conversation(used=self._clock())
        with self._lock:
            self._conversations[conversation.id] = conversation
            self._forget_old()
        return conversation

    def get(self, conversation_id: str) -> Conversation:
        with self._lock:
            self._forget_old()
            conversation = self._conversations.get(conversation_id)
            if conversation is None:
                raise ConversationGoneError(conversation_id)
            conversation.used = self._clock()
            return conversation

    def remove(self, conversation_id: str) -> None:
        with self._lock:
            self._conversations.pop(conversation_id, None)
