import io
import wave

import pytest

from ai_act_assistant import config, voice


class Segment:
    def __init__(self, text):
        self.text = text


class FakeWhisper:
    """Returns fixed segments and keeps what it was asked."""

    def __init__(self, *texts):
        self.texts, self.asked = texts, {}

    def transcribe(self, sound, **options):
        self.asked = {"samples": len(sound), **options}
        return (Segment(text) for text in self.texts), None


@pytest.fixture
def whisper(monkeypatch):
    def use(*texts):
        model = FakeWhisper(*texts)
        monkeypatch.setattr(voice, "speech_model", lambda: model)
        return model

    return use


def recording(seconds):
    file = io.BytesIO()
    with wave.open(file, "wb") as sound:
        sound.setparams((1, 2, config.SPEECH_RATE, 0, "NONE", ""))
        sound.writeframes(b"\0\0" * int(config.SPEECH_RATE * seconds))
    return file.getvalue()


def test_the_parts_of_a_recording_become_one_text(whisper):
    model = whisper(" Is a chatbot ", " high-risk? ")

    assert voice.transcribe(recording(1)) == "Is a chatbot high-risk?"
    assert model.asked["samples"] == config.SPEECH_RATE
    assert model.asked["vad_filter"] is True
    assert "deployer" in model.asked["hotwords"]


def test_what_came_before_the_question_is_left_out(whisper):
    model = whisper("And the fine?")

    voice.transcribe(recording(3), from_s=2.5)

    assert model.asked["samples"] == config.SPEECH_RATE / 2


def test_silence_is_an_empty_text(whisper):
    whisper()

    assert voice.transcribe(recording(1)) == ""


@pytest.mark.parametrize("sound", [b"", b"not a recording"])
def test_an_unreadable_recording_is_an_error_with_a_way_out(whisper, sound):
    whisper("never heard")

    with pytest.raises(voice.VoiceError, match="Try again or type"):
        voice.transcribe(sound)


@pytest.mark.parametrize("error", [ValueError("x"), RuntimeError("x"), OSError("x")])
def test_a_failing_model_is_an_error_with_a_way_out(monkeypatch, error):
    def fail():
        raise error

    monkeypatch.setattr(voice, "speech_model", fail)

    with pytest.raises(voice.VoiceError, match="Try again or type"):
        voice.transcribe(recording(1))


def test_the_model_understands_more_than_english():
    assert not config.SPEECH_MODEL.endswith(".en")
