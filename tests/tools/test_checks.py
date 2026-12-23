import pytest

from ai_act_assistant import config
from ai_act_assistant.corpus import Corpus
from ai_act_assistant.tools.checks import check_rules, used_references


def test_a_reference_the_law_does_not_have_is_reported(corpus):
    problems = check_rules(corpus)

    assert "art_26.7" in " ".join(problems)


def test_the_rules_match_the_law_in_use():
    if not config.CORPUS_PATH.exists():
        pytest.skip("needs the knowledge base: ai-act ingest")

    assert check_rules(Corpus.load(config.CORPUS_PATH)) == []


def test_every_tool_names_its_references():
    references = used_references()

    assert {"art_5.1.f", "anx_III.4.a", "art_99.6a", "art_26.7", "art_111.4"} <= references
