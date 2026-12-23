from ai_act_assistant import config
from ai_act_assistant.corpus import Corpus, build_corpus, compare
from ai_act_assistant.corpus.provisions import Line, Provision


def article(number: str, text: str) -> Provision:
    name = f"Article {number}"
    return Provision(config.LAW, f"art_{number}", name, "Title", ("Chapter I: X",), (Line(text),))


def test_a_corpus_is_read_back_as_it_was_written(tmp_path):
    corpus = build_corpus([article("1", "Purpose."), article("2", "Scope.")])

    corpus.save(tmp_path / "corpus.json")

    assert Corpus.load(tmp_path / "corpus.json") == corpus
    assert [p.id for p in corpus.passages] == ["ai_act/art_1", "ai_act/art_2"]


def test_the_version_follows_the_text():
    first = build_corpus([article("1", "Purpose.")])
    second = build_corpus([article("1", "Another purpose.")])

    assert first.version != second.version
    assert first.version == build_corpus([article("1", "Purpose.")]).version


def test_a_provision_and_its_passages_are_found_by_name():
    corpus = build_corpus([article("1", "Purpose."), article("2", "Scope.")])

    assert corpus.provision("ai_act", "art_2").lines[0].text == "Scope."
    assert corpus.provision("ai_act", "art_9") is None


def test_two_versions_are_compared_by_provision():
    old = [article("1", "Same."), article("2", "Old."), article("3", "Gone.")]
    new = [article("1", "Same."), article("2", "New."), article("4", "Added.")]

    assert compare(old, new) == {
        "added": ["Article 4"],
        "changed": ["Article 2"],
        "removed": ["Article 3"],
    }
