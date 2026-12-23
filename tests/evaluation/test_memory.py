from fakes import ScriptedChat

from ai_act_assistant.evaluation.cache import ResultCache
from ai_act_assistant.evaluation.cases import Case
from ai_act_assistant.evaluation.memory import ask_from_memory
from ai_act_assistant.ledger import SpendLedger


def test_the_baseline_sees_the_question_and_no_sources(tmp_path):
    case = Case("x-1", "x", "Must it?", (), ("Yes.",), "choosing", None)
    model = ScriptedChat(script=["From memory."], seen=[])

    record = ask_from_memory(case, lambda _: model, SpendLedger(), "main", 0, ResultCache(tmp_path))

    assert record["text"] == "From memory."
    assert "Must it?" in model.seen[0][-1].text
    assert "<sources>" not in model.seen[0][-1].text
