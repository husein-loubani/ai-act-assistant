from concurrent.futures import ThreadPoolExecutor
from time import sleep

import pytest

from ai_act_assistant import config
from ai_act_assistant.evaluation import cache as cache_module
from ai_act_assistant.evaluation.cache import ResultCache, code_fingerprint

GUARD = "ai_act_assistant.guard"


@pytest.fixture(autouse=True)
def fresh_fingerprints():
    code_fingerprint.cache_clear()
    yield
    code_fingerprint.cache_clear()


@pytest.fixture
def results(tmp_path):
    return ResultCache(tmp_path)


def test_the_same_inputs_run_once(results):
    calls = []

    def run():
        calls.append(1)
        return {"text": "Ja, für alle."}

    first = results.get_or_run("answers", GUARD, {"ask": "a"}, run)
    second = results.get_or_run("answers", GUARD, {"ask": "a"}, run)

    assert first == second == {"text": "Ja, für alle."}
    assert len(calls) == 1


def test_threads_that_ask_the_same_at_once_run_it_once(results):
    calls = []

    def run():
        calls.append(1)
        sleep(0.05)
        return "one answer"

    with ThreadPoolExecutor(8) as threads:
        asked = [
            threads.submit(results.get_or_run, "answers", GUARD, {"ask": "a"}, run)
            for _ in range(8)
        ]

    assert [each.result() for each in asked] == ["one answer"] * 8
    assert len(calls) == 1


def test_another_input_runs_again(results):
    results.get_or_run("answers", GUARD, {"ask": "a"}, lambda: 1)

    assert results.get_or_run("answers", GUARD, {"ask": "b"}, lambda: 2) == 2


def test_a_failure_is_not_stored(results):
    def fail():
        raise RuntimeError("no answer")

    with pytest.raises(RuntimeError):
        results.get_or_run("answers", GUARD, {"ask": "a"}, fail)

    assert results.get_or_run("answers", GUARD, {"ask": "a"}, lambda: "better") == "better"


def changed_source(monkeypatch, module, change):
    real = cache_module._source
    monkeypatch.setattr(
        cache_module, "_source", lambda name: change(real(name)) if name == module else real(name)
    )


def test_a_changed_comment_or_docstring_keeps_the_fingerprint(monkeypatch):
    before = code_fingerprint(GUARD)
    code_fingerprint.cache_clear()
    changed_source(monkeypatch, GUARD, lambda text: text.replace("Sort every", "# x\nSort all"))

    assert code_fingerprint(GUARD) == before


def test_changed_code_in_an_imported_module_changes_the_fingerprint(monkeypatch):
    before = code_fingerprint(GUARD)
    code_fingerprint.cache_clear()
    changed_source(monkeypatch, "ai_act_assistant.texts", lambda text: f"{text}\nEXTRA = 1\n")

    assert code_fingerprint(GUARD) != before


def test_a_setting_counts_only_for_the_code_that_reads_it(monkeypatch):
    before = code_fingerprint(GUARD)
    code_fingerprint.cache_clear()
    monkeypatch.setattr(config, "JUDGE_MODEL", "another/judge")
    assert code_fingerprint(GUARD) == before

    code_fingerprint.cache_clear()
    monkeypatch.setattr(config, "GUARD_BLOCK_AT", 0.123)
    assert code_fingerprint(GUARD) != before


def test_a_changed_prompt_changes_the_fingerprint(monkeypatch):
    before = code_fingerprint(GUARD)
    code_fingerprint.cache_clear()
    monkeypatch.setattr(cache_module, "load_prompt", lambda name: "new words")

    assert code_fingerprint(GUARD) != before
