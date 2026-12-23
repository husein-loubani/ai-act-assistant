import pytest

from ai_act_assistant.corpus.provisions import Line, Provision, sentence_case, squeeze


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("HIGH-RISK AI SYSTEMS", "High-risk AI systems"),
        ("ENFORCEMENT OF ARTICLE 50 AI ACT", "Enforcement of Article 50 AI Act"),
        ("Penalties", "Penalties"),
    ],
)
def test_a_title_in_capitals_becomes_a_sentence(title, expected):
    assert sentence_case(title) == expected


def test_squeeze_removes_the_space_before_punctuation():
    assert squeeze("providers \n , and (EU ) law .") == "providers, and (EU) law."


def test_a_provision_survives_the_way_to_json_and_back():
    provision = Provision("ai_act", "art_1", "Article 1", "Purpose", ("Chapter I",), (Line("x"),))

    assert Provision.from_dict(provision.to_dict()) == provision
