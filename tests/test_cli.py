import pytest

from ai_act_assistant import cli
from ai_act_assistant.corpus.sources import LawStatus, SourceError


def test_the_check_says_that_the_law_is_current(monkeypatch, capsys):
    monkeypatch.setattr(cli, "check_law", lambda: LawStatus("2026-07-27", "2026-07-27"))

    assert cli.main(["check"]) == 0
    assert "current" in capsys.readouterr().out


def test_a_newer_law_ends_the_check_with_an_error_a_scheduler_sees(monkeypatch, capsys):
    monkeypatch.setattr(cli, "check_law", lambda: LawStatus("2026-07-27", "2027-01-15"))

    assert cli.main(["check"]) == 1
    assert "2027-01-15" in capsys.readouterr().out


def test_a_source_that_fails_is_explained_without_a_traceback(monkeypatch, capsys):
    def broken():
        raise SourceError("The Publications Office did not answer.")

    monkeypatch.setattr(cli, "check_law", broken)

    assert cli.main(["check"]) == 2
    assert "did not answer" in capsys.readouterr().err


def test_an_unknown_command_is_refused():
    with pytest.raises(SystemExit):
        cli.main(["dance"])
