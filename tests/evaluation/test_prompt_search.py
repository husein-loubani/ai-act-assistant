import pytest
from fakes import ScriptedChat

from ai_act_assistant import config
from ai_act_assistant.evaluation import prompt_search
from ai_act_assistant.evaluation.cache import ResultCache
from ai_act_assistant.evaluation.cases import Case
from ai_act_assistant.ledger import SpendLedger
from ai_act_assistant.query import Translator
from ai_act_assistant.search.searcher import Hit, SearchResult


def case(number, *refs):
    needs = tuple((f"ai_act/{ref}",) for ref in refs)
    return Case(f"x-{number}", "x", f"Question {number}?", needs, (), config.CHOOSING)


class WordSearcher:
    """Finds Article 99 only when a search says "fines"; Article 50 always."""

    def __init__(self, corpus):
        self.corpus = corpus

    def search(self, request, settings=None):
        refs = ["art_50.1"]
        if any("fines" in text for text in request.variants):
            refs.append("art_99.3")
        return SearchResult(tuple(Hit(self.corpus.holding(ref)[0], ("words",)) for ref in refs))


class EchoTranslator(Translator):
    """Searches for its own guidance, so a test sees what the guidance does."""

    def __init__(self, guidance):
        super().__init__(ScriptedChat(script=[]), guidance=guidance)
        self.guidance = guidance

    def translate(self, question, history=()):
        found = super().translate(question)
        return type(found)(question, (self.guidance,))


@pytest.fixture
def adapter(corpus, tmp_path):
    return prompt_search.SearchAdapter(
        WordSearcher(corpus), EchoTranslator, ResultCache(tmp_path), workers=2
    )


def test_a_prompt_scores_the_share_of_provisions_its_searches_find(adapter):
    cases = [case(1, "art_50.1"), case(2, "art_50.1", "art_99.3")]

    batch = adapter.evaluate(cases, {prompt_search.COMPONENT: "be kind"}, capture_traces=True)

    assert batch.scores == [1.0, 0.5]
    better = adapter.evaluate(cases, {prompt_search.COMPONENT: "say fines"})
    assert better.scores == [1.0, 1.0]
    assert better.trajectories is None


def test_the_feedback_names_what_was_missed_and_what_it_says(adapter):
    cases = [case(1, "art_50.1"), case(2, "art_99.3")]
    guidance = {prompt_search.COMPONENT: "be kind"}
    batch = adapter.evaluate(cases, guidance, capture_traces=True)

    right, wrong = adapter.make_reflective_dataset(guidance, batch, [prompt_search.COMPONENT])[
        prompt_search.COMPONENT
    ]

    assert right["Feedback"] == prompt_search.ALL_FOUND
    assert "Prohibited practices: fines" in wrong["Feedback"]
    assert wrong["Searches written"] == "be kind"


def test_a_missed_guideline_is_quoted_too(adapter):
    need = (("prohibited/para_250",),)
    batch = adapter.evaluate(
        [Case("g", "x", "Q?", need, (), config.CHOOSING)],
        {prompt_search.COMPONENT: "be kind"},
        capture_traces=True,
    )

    assert "tracks the emotions of its employees" in adapter.feedback(batch.trajectories[0])


def test_the_open_questions_are_divided_and_sealed_ones_left_out():
    open_cases = [case(number, "art_50.1") for number in range(5)]
    sealed = Case("s", "x", "Sealed?", (("ai_act/art_9",),), (), config.SEALED)
    without_needs = Case("n", "x", "Price?", (), (), config.CHOOSING)

    parts = prompt_search.divide([*open_cases, sealed, without_needs])

    assert [len(part) for part in parts] == [3, 2]
    assert not {c.id for part in parts for c in part} & {"s", "n"}


def test_the_search_stops_when_its_money_is_spent():
    ledger = SpendLedger()
    ledger.record("before", 5.0, byok=True)
    stop = prompt_search.SpendingStop(ledger, {True: 1.0, False: 0.1})

    assert not stop(None)
    ledger.record("reranker", 0.1, byok=False)
    assert stop(None)


def test_gepa_finds_the_better_prompt(adapter):
    cases = [case(number, "art_99.3") for number in range(4)]
    asked = []

    def writer(prompt):
        asked.append(prompt)
        return "```\nAlways say fines.\n```"

    result = prompt_search.search(
        cases, adapter, writer, seed="be kind", stop=lambda state: len(asked) > 2
    )
    table = prompt_search.candidates_table(result)

    assert result.best_candidate[prompt_search.COMPONENT] == "Always say fines."
    assert "be kind" in asked[0]
    assert "Prohibited practices" in asked[0]
    assert table["recall"].tolist() == [0.0, 1.0]
    assert table["chosen"].tolist() == [False, True]


def test_the_comparison_asks_both_prompts_the_same_questions(adapter):
    cases = [case(1, "art_50.1"), case(2, "art_99.3")]

    rows = prompt_search.compare(cases, adapter, {"in use": "be kind", "found": "say fines"})

    assert len(rows) == 2 * 2 * config.EVALUATION_REPEATS
    means = {
        name: sum(row["recall"] for row in rows if row["variant"] == name) / 6
        for name in ("in use", "found")
    }
    assert means == {"in use": 0.5, "found": 1.0}


def test_a_translation_that_failed_is_not_scored(corpus, tmp_path):
    def broken(guidance):
        return Translator(ScriptedChat(script=[RuntimeError("down")], seen=[]), guidance=guidance)

    adapter = prompt_search.SearchAdapter(WordSearcher(corpus), broken, ResultCache(tmp_path))

    with pytest.raises(RuntimeError):
        adapter.evaluate([case(1, "art_50.1")], {prompt_search.COMPONENT: "x"})
