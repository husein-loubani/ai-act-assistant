import io
import wave

import pytest

from ai_act_assistant import config, voice


class Segment:
    def __init__(self, text):
        self.text = text


class FakeWhisper:
    """Returns fixed segments and keeps what it was asked."""

    def __init__(self, *texts, error=None):
        self.texts, self.error, self.asked = texts, error, {}

    def transcribe(self, audio, **options):
        if self.error:
            raise self.error
        self.asked = {"audio": audio.read(), **options}
        return (Segment(text) for text in self.texts), None


def use(monkeypatch, model):
    monkeypatch.setattr(voice, "speech_model", lambda: model)
    return model


def test_the_parts_of_a_recording_become_one_text(monkeypatch):
    model = use(monkeypatch, FakeWhisper(" Is a chatbot ", " high-risk? "))

    assert voice.transcribe(b"sound") == "Is a chatbot high-risk?"
    assert model.asked["audio"] == b"sound"
    assert model.asked["vad_filter"] is True
    assert "deployer" in model.asked["hotwords"]


def test_silence_is_an_empty_text(monkeypatch):
    use(monkeypatch, FakeWhisper())

    assert voice.transcribe(b"sound") == ""


@pytest.mark.parametrize("error", [ValueError("x"), RuntimeError("x"), OSError("x")])
def test_an_unreadable_recording_is_an_error_with_a_way_out(monkeypatch, error):
    use(monkeypatch, FakeWhisper(error=error))

    with pytest.raises(voice.VoiceError, match="Try again or type"):
        voice.transcribe(b"noise")


def test_a_recording_that_is_no_sound_never_reaches_the_model(monkeypatch):
    """The real decoder refuses it; a short silent file it can read."""
    from faster_whisper.audio import decode_audio

    file = io.BytesIO()
    with wave.open(file, "wb") as sound:
        sound.setparams((1, 2, 16_000, 0, "NONE", ""))
        sound.writeframes(b"\0\0" * 1600)
    assert len(decode_audio(io.BytesIO(file.getvalue()))) == 1600
    with pytest.raises(voice.BROKEN):
        decode_audio(io.BytesIO(b"not a recording"))


def test_the_model_understands_more_than_english():
    assert not config.SPEECH_MODEL.endswith(".en")
