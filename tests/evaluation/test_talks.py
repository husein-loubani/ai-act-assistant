from ai_act_assistant.evaluation import talks
from ai_act_assistant.evaluation.cache import ResultCache
from ai_act_assistant.evaluation.cases import Case, Conversation


def turn(ask):
    return Case(ask, "conversation", ask, (), (), "sealed")


def test_each_turn_sees_the_answers_before_it_and_not_the_refused_ones(
    corpus, tmp_path, monkeypatch
):
    seen = []

    def record(assistant, ask, model_id, *, history, description):
        seen.append(([exchange.answer for exchange in history], description))
        return {"refused": "attack" if ask == "b" else "", "labeled": f"answer {ask}"}

    class Assistant:
        toolbox = type("Box", (), {"corpus": corpus})()

        def accept_description(self, text):
            return f"checked: {text}"

    monkeypatch.setattr(talks, "record_answer", record)
    talk = Conversation("Test", "We sell a chatbot.", (turn("a"), turn("b"), turn("c")))

    records = talks.hold(talk, Assistant(), "main", 0, ResultCache(tmp_path))

    assert len(records) == 3
    assert [history for history, _ in seen] == [[], ["answer a"], ["answer a"]]
    assert seen[0][1] == "checked: We sell a chatbot."
