"""
Spoken questions to text with Whisper, on this computer and without a file on the disk.

The recording is personal data of another kind than text: a voice identifies its owner. So it
goes to no service, and nothing of it is kept once the text is there.
"""

from __future__ import annotations

import io
import threading
from functools import lru_cache
from typing import TYPE_CHECKING

from ai_act_assistant import config

if TYPE_CHECKING:
    from faster_whisper import WhisperModel

# What the decoder and the model raise for a recording they cannot read.
BROKEN = (ValueError, RuntimeError, OSError)
# One recording at a time: two at once would only make both slower.
_one_at_a_time = threading.Lock()


class VoiceError(RuntimeError):
    """The recording could not be read; the message is written for the user."""


@lru_cache(maxsize=1)
def speech_model() -> WhisperModel:
    """Loaded on first use; the weights are downloaded once, about 480 MB."""
    from faster_whisper import WhisperModel

    return WhisperModel(config.SPEECH_MODEL, device="cpu", compute_type="int8")


def transcribe(audio: bytes, *, from_s: float = 0.0) -> str:
    """The text spoken from `from_s` on. Silence is cut, because Whisper invents words for it."""
    from faster_whisper.audio import decode_audio

    try:
        with _one_at_a_time:
            sound = decode_audio(io.BytesIO(audio), sampling_rate=config.SPEECH_RATE)
            segments, _ = speech_model().transcribe(
                sound[int(from_s * config.SPEECH_RATE) :],
                vad_filter=True,
                hotwords=config.SPEECH_HOTWORDS,
            )
            return " ".join(segment.text.strip() for segment in segments).strip()
    except BROKEN as error:
        raise VoiceError(config.RECORDING_FAILED) from error
