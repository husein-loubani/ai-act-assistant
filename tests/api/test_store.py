import threading

import pytest

from ai_act_assistant.api.store import (
    BusyError,
    Conversation,
    ConversationGoneError,
    ConversationStore,
    Recording,
)


def test_a_second_reader_gets_everything_from_the_start():
    runs = []

    def work():
        runs.append(1)
        yield from ("a", "b", "c")

    recording = Recording(work)

    assert list(recording.read()) == ["a", "b", "c"]
    assert list(recording.read()) == ["a", "b", "c"]
    assert runs == [1]


def test_the_work_goes_on_when_the_reader_leaves():
    gate, finished = threading.Event(), threading.Event()

    def work():
        yield "a"
        gate.wait(5)
        yield "b"
        finished.set()

    reader = Recording(work).read()
    assert next(reader) == "a"
    reader.close()
    gate.set()

    assert finished.wait(5)


def test_a_quiet_time_is_filled_so_the_connection_stays_open():
    gate = threading.Event()

    def work():
        gate.wait(5)
        yield "a"

    reader = Recording(work).read(quiet_s=0.01, waiting="...")

    assert next(reader) == "..."
    gate.set()
    assert "a" in list(reader)


def test_the_same_turn_sent_twice_runs_once():
    conversation, runs = Conversation(), []

    def work():
        runs.append(1)
        yield "a"

    first = conversation.start("t1", work)
    list(first.read())

    assert conversation.start("t1", work) is first
    assert runs == [1]


def test_a_failed_turn_may_be_sent_again():
    conversation = Conversation()

    def broken():
        yield "a"
        raise RuntimeError

    failed = conversation.start("t1", broken)
    list(failed.read())

    assert failed.failed
    assert list(conversation.start("t1", lambda: iter("b")).read()) == ["b"]


def test_another_turn_has_to_wait_for_the_running_one():
    conversation, gate = Conversation(), threading.Event()

    def slow():
        gate.wait(5)
        yield "a"

    running = conversation.start("t1", slow)
    with pytest.raises(BusyError):
        conversation.start("t2", slow)
    gate.set()
    list(running.read())
    assert list(conversation.start("t2", lambda: iter("b")).read()) == ["b"]


def test_old_conversations_are_forgotten():
    now = [0.0]
    store = ConversationStore(clock=lambda: now[0], lifetime_s=10, limit=2)
    first = store.create()
    now[0] = 11

    with pytest.raises(ConversationGoneError):
        store.get(first.id)


def test_the_least_used_conversation_makes_room():
    now = [0.0]
    store = ConversationStore(clock=lambda: now[0], lifetime_s=100, limit=2)
    first, second = store.create(), store.create()
    now[0] = 1
    store.get(first.id)
    now[0] = 2
    store.create()

    assert store.get(first.id) is first
    with pytest.raises(ConversationGoneError):
        store.get(second.id)
