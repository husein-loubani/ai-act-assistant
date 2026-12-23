import asyncio

import pytest

from ai_act_assistant.mcp_server import build_server
from ai_act_assistant.search.searcher import SearchResult
from ai_act_assistant.tools.toolbox import Toolbox


class NoSearcher:
    def search(self, request, settings=None):
        return SearchResult(())


@pytest.fixture
def server(corpus):
    return build_server(Toolbox(corpus, NoSearcher()))


def test_the_server_offers_the_same_tools_as_the_app(server, corpus):
    tools = asyncio.run(server.list_tools())

    assert [tool.name for tool in tools] == [
        spec.name for spec in Toolbox(corpus, NoSearcher()).specs
    ]
    fine = next(tool for tool in tools if tool.name == "calculate_fine")
    schema = fine.model_dump(by_alias=True)["inputSchema"]
    assert "prohibited_practice" in str(schema)
    assert schema["required"] == ["infringement"]


def test_a_call_returns_the_result_with_its_source(server):
    result = asyncio.run(
        server.call_tool(
            "calculate_fine",
            {
                "infringement": "prohibited_practice",
                "company_size": "large",
                "annual_turnover_eur": 1_000_000_000,
            },
        )
    )

    assert "EUR 70,000,000" in str(result)
    assert "Article 99(3)" in str(result)
