import json

import pytest
from fakes import ScriptedChat
from langfuse import Langfuse
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from ai_act_assistant import tracing


@pytest.fixture(scope="module")
def langfuse_and_exporter():
    """One for all tests, because Langfuse keeps a single client per key."""
    exporter = InMemorySpanExporter()
    langfuse = Langfuse(
        public_key="pk-test",
        secret_key="sk-test",
        mask=tracing.leave_out,
        span_exporter=exporter,
        tracer_provider=TracerProvider(),
    )
    return langfuse, exporter


@pytest.fixture
def exported(langfuse_and_exporter, monkeypatch):
    langfuse, exporter = langfuse_and_exporter
    exporter.clear()
    monkeypatch.setattr(tracing, "client", lambda: langfuse)

    def spans():
        langfuse.flush()
        return [json.loads(span.to_json()) for span in exporter.get_finished_spans()]

    return spans


def test_without_keys_nothing_is_traced(monkeypatch):
    for name in tracing.LANGFUSE_KEYS:
        monkeypatch.delenv(name, raising=False)
    tracing.client.cache_clear()

    with tracing.trace("s1"):
        assert ScriptedChat(script=["Yes."]).invoke("Must it?").text == "Yes."
    assert tracing.client() is None


def test_a_model_call_becomes_part_of_the_trace_without_its_texts(exported):
    with tracing.trace("s1"):
        ScriptedChat(script=["A secret answer."]).invoke("A secret question?")
    spans = exported()

    assert {span["name"] for span in spans} == {"answer", "ScriptedChat"}
    assert len({span["context"]["trace_id"] for span in spans}) == 1
    assert all(span["attributes"]["session.id"] == "s1" for span in spans)
    assert "secret" not in json.dumps(spans)


def test_after_the_answer_nothing_more_is_traced(exported):
    with tracing.trace("s1"):
        pass
    ScriptedChat(script=["Yes."]).invoke("Must it?")

    assert [span["name"] for span in exported()] == ["answer"]
