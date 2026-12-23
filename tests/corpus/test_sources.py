import httpx
import pytest

from ai_act_assistant import config
from ai_act_assistant.corpus.sources import SourceError, fetch, latest_law, law_versions

XHTML = b"<html><body>law</body></html>"
PDF = b"%PDF-1.7 content"


def client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_every_file_of_a_document_is_downloaded_once(tmp_path):
    asked = []

    def answer(request):
        asked.append(str(request.url))
        return httpx.Response(200, content=PDF)

    first = fetch("high_risk", tmp_path, client(answer))
    second = fetch("high_risk", tmp_path, client(answer))

    assert first == second == [PDF, PDF, PDF]
    assert asked == [config.GUIDELINE_URL.format(number=n) for n in ("128559", "128560", "128561")]


def test_an_error_page_is_not_kept_and_names_the_way_around(tmp_path):
    def answer(request):
        return httpx.Response(200, content=b"<html>Please wait</html>")

    with pytest.raises(SourceError, match=r"definition_1\.pdf"):
        fetch("definition", tmp_path, client(answer))

    assert list(tmp_path.iterdir()) == []


def test_a_failed_request_is_a_source_error(tmp_path):
    def answer(request):
        raise httpx.ConnectError("offline")

    with pytest.raises(SourceError, match="offline"):
        fetch(config.LAW, tmp_path, client(answer))


def test_the_law_is_asked_for_as_english_xhtml(tmp_path):
    def answer(request):
        assert request.headers["accept"] == "application/xhtml+xml"
        assert request.headers["accept-language"] == "eng"
        assert config.LAW_CELEX in str(request.url)
        return httpx.Response(200, content=XHTML)

    assert fetch(config.LAW, tmp_path, client(answer)) == [XHTML]


def versions(*names: str):
    rows = [{"celex": {"type": "literal", "value": name}} for name in names]
    return lambda request: httpx.Response(200, json={"results": {"bindings": rows}})


def test_the_versions_of_the_law_are_listed_oldest_first():
    found = law_versions(client(versions("02024R1689-20260727", "02024R1689-20240712")))

    assert found == ["02024R1689-20240712", "02024R1689-20260727"]


def test_a_newer_version_is_noticed():
    status = latest_law(client(versions("02024R1689-20260727", "02024R1689-20270301")))

    assert (status.used, status.latest, status.is_current) == (
        "2026-07-27",
        "2027-03-01",
        False,
    )


def test_an_empty_list_of_versions_is_an_error_and_not_good_news():
    with pytest.raises(SourceError):
        latest_law(client(versions()))
