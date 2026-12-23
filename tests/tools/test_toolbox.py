from datetime import date

import pytest

from ai_act_assistant.search.searcher import Hit, SearchResult
from ai_act_assistant.sources import SourceList
from ai_act_assistant.tools.toolbox import Toolbox

TODAY = date(2026, 12, 23)


class FixedSearcher:
    def __init__(self, corpus, *references):
        self.hits = [Hit(corpus.holding(r)[0], ("words",)) for r in references]
        self.requests = []

    def search(self, request, settings=None):
        self.requests.append(request)
        return SearchResult(tuple(self.hits))


@pytest.fixture
def toolbox(corpus):
    return Toolbox(corpus, FixedSearcher(corpus, "art_50.1"), today=TODAY)


@pytest.fixture
def sources(corpus):
    return SourceList(corpus)


def test_a_search_returns_numbered_sources(toolbox, sources):
    text, result = toolbox.run("search_law", {"query": "chatbot"}, sources)

    assert "[1] Article 50(1)" in text
    assert result.facts[0].references == ["art_50.1"]


def test_a_provision_is_read_in_full_however_it_is_written(toolbox, sources):
    text, _ = toolbox.run("read_provision", {"reference": "Article 5(1)(f)"}, sources)

    assert "social scoring" in text
    assert "authorization" in text
    assert "[1]" in text


def test_a_provision_that_does_not_exist_is_an_error_the_model_can_read(toolbox, sources):
    with pytest.raises(ValueError, match="no Article 77"):
        toolbox.run("read_provision", {"reference": "Article 77"}, sources)


def test_dates_are_seen_from_today(toolbox, sources):
    text, result = toolbox.run("check_dates", {"provisions": ["Article 50(1)"]}, sources)

    assert "since 2 August 2026" in result.facts[0].value
    assert "[1]" in text


def test_a_fine_comes_with_its_source(toolbox, sources):
    arguments = {"infringement": "prohibited_practice", "company_size": "large"}

    text, result = toolbox.run("calculate_fine", {**arguments, "annual_turnover_eur": 1e9}, sources)

    assert result.facts[0].value == "EUR 70,000,000"
    assert "[1]" in text
    assert [item.passage.label for item in sources] == ["Article 99(3)"]


def test_duties_and_risk_class_are_part_of_the_toolbox(toolbox, sources):
    duties = {"role": "deployer", "risk_class": "minimal"}
    facts = {"prohibited_practice": "none", "annex_iii_use": "none"}

    assert toolbox.run("list_duties", duties, sources)[1].title == "Duties"
    assert toolbox.run("classify_system", facts, sources)[1].title == "Risk class"


def test_wrong_arguments_are_refused_with_the_name_of_the_field(toolbox, sources):
    with pytest.raises(ValueError, match="infringement"):
        toolbox.run("calculate_fine", {"infringement": "theft"}, sources)


def test_every_tool_says_when_to_use_it(toolbox):
    for tool in toolbox.specs:
        assert "Use" in tool.description
        assert tool.arguments.model_json_schema()["properties"]
