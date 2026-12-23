from uuid import uuid4

import psycopg
import pytest
import yaml

from ai_act_assistant import config
from ai_act_assistant.events import Done, SourcesFound, Step, ToolUse
from ai_act_assistant.kept import KeptAnswers, as_cases, content_of
from ai_act_assistant.search.index import IndexUnavailableError

SOURCE = {
    "document": "ai_act",
    "document_title": "AI Act",
    "rank": "law",
    "provision": "art_50",
    "heading": "Transparency",
    "text": "Providers tell people.",
    "about": "law",
    "amended": False,
    "applies": "",
    "page": None,
    "found_by": ["words"],
}


def source(number, ref):
    return {**SOURCE, "number": number, "id": ref, "label": ref, "refs": [f"ai_act/{ref}"]}


def done(**more):
    values = {
        "question": "Must my bot say so?",
        "text": "Yes [2].",
        "for_history": "Yes (Art. 50(1)).",
        "cited": [2],
        "problems": [],
        "notices": [],
        "model": config.ANSWER_MODEL,
        "input_tokens": 1,
        "cached_tokens": 0,
        "output_tokens": 1,
        "cost_usd": 0.001,
        "seconds": 2.0,
    }
    return Done(**{**values, **more})


EVENTS = [
    Step(name="translate", status="running"),
    Step(name="translate", status="done", details=["chatbot informs natural persons"]),
    SourcesFound(sources=[source(1, "art_13.1")]),
    ToolUse(id="a", name="check_dates", title="Dates", arguments={}),
    ToolUse(id="a", name="check_dates", title="Dates", arguments={}, error="no date"),
    SourcesFound(sources=[source(1, "art_13.1"), source(2, "art_50.1"), source(3, "art_50.1")]),
    done(cited=[2, 3]),
]


def test_what_is_kept_shows_how_the_answer_came_about():
    kept = content_of(EVENTS, "A chatbot for a shop.")

    assert kept["question"] == "Must my bot say so?"
    assert kept["answer"] == "Yes (Art. 50(1))."
    assert kept["description"] == "A chatbot for a shop."
    assert kept["searches"] == ["chatbot informs natural persons"]
    assert kept["tools"] == ["check_dates"]
    assert [(item["ref"], item["cited"]) for item in kept["sources"]] == [
        ("ai_act/art_13.1", False),
        ("ai_act/art_50.1", True),
        ("ai_act/art_50.1", True),
    ]


def test_a_turn_without_an_answer_has_nothing_to_keep():
    assert content_of(EVENTS[:-1], "") is None


@pytest.fixture
def kept(database_url):
    store = KeptAnswers(database_url)
    key = uuid4().hex
    yield store, key
    store.delete(key)


def mine(store, key):
    return next((row for row in store.all() if row["id"] == key), None)


def test_an_answer_is_kept_with_its_note_until_it_is_deleted(kept):
    store, key = kept
    store.save(key, content_of(EVENTS, ""), "Forgets the exception.")

    row = mine(store, key)

    assert row["content"]["question"] == "Must my bot say so?"
    assert (row["note"], row["cause"]) == ("Forgets the exception.", "")
    assert store.delete(key)
    assert mine(store, key) is None
    assert not store.delete(key)


def test_a_note_and_its_cause_can_be_changed(kept):
    store, key = kept
    store.save(key, content_of(EVENTS, ""), "")

    assert store.judge(key, note="Art. 50(7) is missing.", cause="left_out")
    assert not store.judge("never kept", note="", cause="")
    # Keeping it again must not lose what was written in the meantime.
    store.save(key, content_of(EVENTS, ""), "")

    assert (mine(store, key)["note"], mine(store, key)["cause"]) == (
        "Art. 50(7) is missing.",
        "left_out",
    )


def test_a_database_that_is_off_is_named():
    with pytest.raises(IndexUnavailableError):
        KeptAnswers("postgresql://nobody@127.0.0.1:1/none").all()


def test_a_kept_answer_becomes_a_test_question_to_complete():
    row = {"content": content_of(EVENTS, ""), "note": "Says: always", "cause": "wrong"}

    text = as_cases([row])

    assert "# A statement is wrong. Says: always" in text
    assert yaml.safe_load(text) == {
        "kept": [{"ask": "Must my bot say so?", "needs": ["art_50.1"], "facts": []}]
    }


def test_a_note_over_several_lines_stays_a_comment():
    row = {"content": content_of(EVENTS, ""), "note": "One\nask: evil", "cause": ""}

    assert yaml.safe_load(as_cases([row]))["kept"][0]["ask"] == "Must my bot say so?"


def test_errors_of_the_driver_other_than_a_missing_database_are_not_hidden(database_url):
    with pytest.raises(psycopg.Error):
        KeptAnswers(database_url).save("x", {"bad": "\x00"}, "")
