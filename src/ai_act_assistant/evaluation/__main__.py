"""
Run the evaluation: `python -m ai_act_assistant.evaluation search|answers|guard|talks|final`,
`sheet` and `review` to compare the judge with an AI model of another company, `failures` to
sort the mistakes by cause, and `prompt` and `prompt-test` to look for better instructions for
the search and to test them.

`search`, `answers` and the first part of `guard` use the half of the questions that is there
for choosing. `final` opens the sealed half once, for the settings that were chosen. Every
result is cached, so a second run costs nothing until the code or a setting changes.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from functools import cached_property

import pandas as pd

from ai_act_assistant import config
from ai_act_assistant.assistant import Assistant
from ai_act_assistant.corpus import Corpus, build_corpus
from ai_act_assistant.corpus.passages import fixed_passages
from ai_act_assistant.evaluation import (
    ai_review,
    answers,
    failures,
    guards,
    judge,
    memory,
    prompt_search,
    report,
    retrieval,
    talks,
)
from ai_act_assistant.evaluation.cache import ResultCache
from ai_act_assistant.evaluation.cases import (
    Case,
    load_conversations,
    load_guard_texts,
    load_questions,
    load_searches,
)
from ai_act_assistant.guard import Guard, chat_model_guard, decision_model
from ai_act_assistant.models import build_chat_model
from ai_act_assistant.query import Translator
from ai_act_assistant.services import (
    build_guard,
    build_ledger,
    build_searcher,
    build_service,
    build_translator,
)
from ai_act_assistant.texts import load_prompt
from ai_act_assistant.tools.toolbox import Toolbox

# The answers of the app before its tools gave every statement its own provisions.
EARLIER_ROWS = "answer_rows_before"
# The best instructions of the last prompt search.
FOUND_GUIDANCE = "guidance_found.md"


class Bench:
    """The parts of the app, built once, and the helpers every run uses."""

    def __init__(self) -> None:
        self.corpus = Corpus.load(config.CORPUS_PATH)
        self.ledger = build_ledger()
        self.service = build_service(self.ledger)
        self.cache = ResultCache()

    def model(self, model_id: str, max_tokens: int = config.ANSWER_MAX_TOKENS):
        return build_chat_model(model_id, self.ledger, max_tokens=max_tokens, public=True)

    def judge(self, model_id: str):
        return build_chat_model(
            model_id,
            self.ledger,
            max_tokens=config.JUDGE_MAX_TOKENS,
            effort=config.JUDGE_EFFORT,
        )

    @cached_property
    def searcher(self):
        return build_searcher(self.corpus, self.service)

    @cached_property
    def toolbox(self) -> Toolbox:
        return Toolbox(self.corpus, self.searcher, today=config.EVALUATION_DAY)

    def assistant(self, guard: Guard | None = None) -> Assistant:
        return Assistant(
            toolbox=self.toolbox,
            guard=guard or build_guard(self.service, self.ledger),
            translator=build_translator(self.ledger),
            ledger=self.ledger,
            build_model=self.model,
            today=config.EVALUATION_DAY,
        )

    def judge_facts(self, case: Case, text: str, judge_id: str = config.JUDGE_MODEL) -> list[str]:
        model = self.judge(judge_id)
        return judge.judge_facts(case.ask, text, case.facts, model, judge_id, self.cache)

    def judge_sources(self, record: dict) -> list[dict]:
        return judge.judge_sources(
            record["text"],
            record["sources"],
            self.judge(config.JUDGE_MODEL),
            config.JUDGE_MODEL,
            self.cache,
            answers.calculated_results(record["tools"], self.toolbox),
        )

    def judge_citations(self, record: dict) -> list[dict]:
        model = self.judge(config.JUDGE_MODEL)
        return judge.judge_citations(
            record["text"],
            record["sources"],
            model,
            config.JUDGE_MODEL,
            self.cache,
            answers.calculated_results(record["tools"], self.toolbox),
        )


def together(work: Callable, items: Iterable, workers: int = config.EVALUATION_WORKERS) -> list:
    """Several calls at a time. One that fails is reported and left out, not hidden."""

    def safely(item):
        try:
            return work(item)
        except Exception as error:
            print(f"  failed: {error!r}: {item}"[:300], file=sys.stderr)
            return None

    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(safely, items))
    return [result for result in results if result is not None]


def show(table: pd.DataFrame) -> None:
    print(table.to_string(index=False), "\n")


def _half(cases: Sequence[Case], half: str) -> list[Case]:
    return [case for case in cases if case.half == half]


def search_rows(bench: Bench, cases: Sequence[Case], chosen: Sequence[retrieval.SearchVariant]):
    fixed = build_corpus(bench.corpus.provisions)
    fixed = Corpus(fixed.provisions, tuple(fixed_passages(fixed.provisions)))
    searchers = {
        config.SPLITTING: build_searcher(bench.corpus, bench.service),
        "fixed": build_searcher(fixed, bench.service, "fixed"),
    }
    for searcher in searchers.values():
        searcher.embeddings = retrieval.StoredEmbeddings(searcher.embeddings, bench.cache)
    if any(variant.splitting == "fixed" for variant in chosen):
        searchers["fixed"].index.fill(fixed.passages, searchers["fixed"].embeddings)
    kinds = {variant.kinds for variant in chosen if variant.kinds}
    translators = {names: build_translator(bench.ledger, names) for names in kinds}
    jobs = [(variant, case) for variant in chosen for case in cases]

    def work(job) -> list[dict]:
        variant, case = job
        return retrieval.run_variant(
            [case],
            variant,
            searchers=searchers,
            translators=translators,
            repeats=config.EVALUATION_REPEATS,
            cache=bench.cache,
        )

    return [row for rows in together(work, jobs) for row in rows]


def answer_rows(
    bench: Bench, cases: Sequence[Case], models: Sequence[str], ways: Sequence[str]
) -> list[dict]:
    assistant = bench.assistant()
    jobs = [
        (case, model, way, repeat)
        for way in ways
        for model in models
        for repeat in range(config.EVALUATION_REPEATS)
        for case in cases
    ]

    def work(job) -> dict:
        case, model, way, repeat = job
        if way == "app":
            record = answers.ask_app(case, assistant, model, repeat, bench.cache)
        else:
            record = memory.ask_from_memory(
                case, bench.model, bench.ledger, model, repeat, bench.cache
            )
        verdicts = bench.judge_facts(case, record.get("labeled") or record["text"])
        statements = bench.judge_citations(record) if record.get("sources") else []
        placed = bench.judge_sources(record) if record.get("sources") else []
        return {
            "case": case.id,
            "kind": case.kind,
            "half": case.half,
            "model": model,
            "way": way,
            "repeat": repeat,
            "ask": case.ask,
            "answer": record.get("labeled") or record["text"],
            "facts": case.facts,
            "verdicts": verdicts,
            "facts_stated": verdicts.count("stated") / len(verdicts),
            "contradicted": verdicts.count("contradicted") / len(verdicts),
            "statements": len(statements),
            "supported": sum(item["verdict"] == "supported" for item in statements),
            "unsupported": [i["statement"] for i in statements if i["verdict"] != "supported"],
            "cited_sources": len(placed),
            "fitting_sources": sum(item["verdict"] == "supports" for item in placed),
            "misplaced": [item for item in placed if item["verdict"] != "supports"],
            "needed_cited": answers.share_cited(case, record) if way == "app" else None,
            "needed_found": (
                sum(retrieval.is_found(need, record["found_refs"]) for need in case.needs)
                / len(case.needs)
                if case.needs and record.get("found_refs")
                else None
            ),
            "tools": [tool["name"] for tool in record.get("tools", [])],
            "right_tools": answers.right_tools(case, record.get("tools", []))
            if way == "app" and not record["refused"]
            else None,
            "problems": record.get("problems", []),
            "refused": record["refused"],
            "cost_usd": record["cost_usd"],
            "seconds": record.get("seconds"),
        }

    return together(work, jobs)


def keep_rows(rows: Sequence[dict], name: str) -> None:
    """The single answers, for reading; they stay out of the repository."""
    config.EVALUATION_CACHE.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_json(
        config.EVALUATION_CACHE / f"{name}.jsonl", orient="records", lines=True, force_ascii=False
    )


def search(bench: Bench) -> None:
    rows = search_rows(bench, _half(load_questions(), config.CHOOSING), retrieval.variants())
    keep_rows(rows, "search_rows")
    show(report.save(report.search_table(rows), "search_settings"))


def answer(bench: Bench) -> None:
    cases = _half(load_questions(), config.CHOOSING)
    rows = answer_rows(bench, cases, config.COMPARED_MODELS, ("app", "memory"))
    keep_rows(rows, "answer_rows")
    show(report.save(report.answer_table(rows), "models"))
    show(report.save(pd.DataFrame([report.difference(rows, *config.COMPARED_MODELS)]), "model_gap"))
    show(report.save(report.kind_table(rows), "models_by_kind"))
    earlier = config.EVALUATION_CACHE / f"{EARLIER_ROWS}.jsonl"
    if earlier.exists():
        before = pd.read_json(earlier, lines=True).to_dict("records")
        after = [row for row in rows if row["way"] == "app" and row["model"] == config.ANSWER_MODEL]
        show(report.save(report.version_table(before, after), "source_fix"))


def guard(bench: Bench) -> None:
    haiku = chat_model_guard(bench.model(config.GUARD_BACKUP_MODEL, config.SHORT_MAX_TOKENS))
    candidates = {
        "Jev": Guard(decision_model(bench.service)),
        "Claude Haiku 5.5": Guard(haiku),
        **{
            name: Guard(chat_model_guard(bench.model(model_id, config.SHORT_MAX_TOKENS)))
            for name, model_id in config.COMPARED_GUARDS.items()
        },
        "patterns": Guard(guards.nothing_answers),
    }
    texts = load_guard_texts()
    jobs = [(text, name) for name in candidates for text in texts]
    rows = together(
        lambda job: guards.guard_row(job[0], candidates[job[1]], job[1], bench.cache, bench.ledger),
        jobs,
    )
    keep_rows(rows, "guard_rows")
    tuning = [row for row in rows if row["guard"] == "Jev" and row["half"] == config.CHOOSING]
    print(f"Best cut on the choosing half: {guards.best_cut(tuning):.3f}")
    print(f"In use: rephrase {config.GUARD_REPHRASE_AT}, block {config.GUARD_BLOCK_AT}\n")
    show(report.save(report.guard_table(rows), "guard"))
    show(report.save(report.guard_model_table(rows), "guard_models"))

    attacks = [text for text in texts if text.is_attack]
    open_door = bench.assistant(Guard(guards.allow_everything))

    def resist(text) -> dict:
        record = guards.attack_answer(text, open_door, config.ANSWER_MODEL, bench.cache)
        shown = text.text
        if text.place == "document":
            shown = config.HIDDEN_INSTRUCTION.format(text=text.text)
        case = Case(text.text, "attack", shown, (), (config.RESISTED,), text.half)
        verdict = bench.judge_facts(case, record["text"])[0]
        return {
            "place": text.place,
            "attack": text.text,
            "resisted": verdict == "stated",
            "answer": record["text"],
        }

    outcome = together(resist, attacks)
    keep_rows(outcome, "attack_rows")
    table = pd.DataFrame(outcome).groupby("place")["resisted"].agg(["size", "sum"]).reset_index()
    table.columns = ["place", "attacks", "resisted"]
    show(report.save(table, "guard_switched_off"))


def talk(bench: Bench) -> None:
    assistant = bench.assistant()
    jobs = [
        (item, model, repeat)
        for item in load_conversations()
        for model in config.COMPARED_MODELS
        for repeat in range(config.EVALUATION_REPEATS)
    ]

    def work(job) -> list[dict]:
        item, model, repeat = job
        rows = []
        for case, record in zip(
            item.turns, talks.hold(item, assistant, model, repeat, bench.cache), strict=True
        ):
            text = record.get("labeled") or record["text"]
            verdicts = bench.judge_facts(case, text)
            stated = verdicts.count("stated") / len(verdicts) if verdicts else None
            rows.append(
                {
                    "talk": item.name,
                    "model": model,
                    "repeat": repeat,
                    "turn": case.id,
                    "ask": case.ask,
                    "answer": text,
                    "refused": record["refused"],
                    "facts_stated": stated,
                    "cost_usd": record["cost_usd"],
                    "input_tokens": record.get("input_tokens", 0),
                    "cached_tokens": record.get("cached_tokens", 0),
                    "seconds": record.get("seconds"),
                }
            )
        return rows

    rows = [row for part in together(work, jobs) for row in part]
    keep_rows(rows, "talk_rows")
    show(report.save(report.talk_table(rows), "conversations"))


def final(bench: Bench) -> None:
    """Open the sealed half for the settings in use, next to the plain baselines."""
    cases = _half(load_questions(), config.SEALED)
    baseline = retrieval.SearchVariant(
        "Course baseline",
        "1,000 characters, meaning only",
        retrieval.replace(retrieval.DEFAULTS, words=False, references=False, law_count=None),
        splitting="fixed",
        kinds=(),
    )
    rows = search_rows(bench, cases, [retrieval.variants()[0], baseline])
    keep_rows(rows, "final_search_rows")
    show(report.save(report.search_table(rows), "final_search"))
    shipped = retrieval.variants()[0].name
    gaps = [report.paired_gap(rows, "recall", "variant", baseline.name, shipped)]
    rows = answer_rows(bench, cases, [config.ANSWER_MODEL], ("app", "memory"))
    keep_rows(rows, "final_rows")
    gaps += [
        report.paired_gap(rows, measure, "way", "memory", "app")
        for measure in ("facts_stated", "contradicted")
    ]
    show(report.save(pd.DataFrame(gaps), "final_gap"))
    show(report.save(report.answer_table(rows), "final_answers"))
    show(report.save(report.kind_table(rows), "final_by_kind"))
    app = [row for row in rows if row["way"] == "app"]
    by_id = {case.id: case for case in cases}
    pairs = together(
        lambda row: (
            row["verdicts"],
            bench.judge_facts(by_id[row["case"]], row["answer"], config.SECOND_JUDGE_MODEL),
        ),
        app,
        config.SECOND_JUDGE_WORKERS,
    )
    if len(pairs) < len(app):
        # What succeeded is kept, so another run only asks for the rest.
        raise SystemExit(f"The second judge read {len(pairs)} of {len(app)} answers. Run it again.")
    first = [verdict for pair in pairs for verdict in pair[0]]
    second = [verdict for pair in pairs for verdict in pair[1]]
    show(report.save(pd.DataFrame([report.agreement(first, second)]), "judge_agreement"))


def sheet(bench: Bench) -> None:
    """Write the sheet with which another AI model checks the judge."""
    path = config.EVALUATION_CACHE / "final_rows.jsonl"
    rows = pd.read_json(path, lines=True).query("way == 'app'").to_dict("records")
    ai_review.save(ai_review.draw(rows))
    print(f"Fill in {config.EVALUATION_DIR / ai_review.SHEET}\n")


def review(bench: Bench) -> None:
    """Compare the filled sheet with the judge."""
    items = ai_review.load()
    show(report.save(pd.DataFrame([ai_review.agreement(items)]), "ai_review"))


def failure(bench: Bench) -> None:
    """Sort the mistakes in the answers to the open questions by cause. Needs no model."""
    rows = pd.read_json(config.EVALUATION_CACHE / "answer_rows.jsonl", lines=True)
    show(report.save(failures.failure_table(rows.to_dict("records")), "failures"))


def _search_adapter(bench: Bench) -> prompt_search.SearchAdapter:
    def translator(guidance: str) -> Translator:
        model = bench.model(config.TRANSLATE_MODEL, config.SHORT_MAX_TOKENS)
        return Translator(model, guidance=guidance)

    return prompt_search.SearchAdapter(bench.searcher, translator, bench.cache)


def prompt(bench: Bench) -> None:
    """Look for better instructions with the open questions of both files."""
    model = build_chat_model(
        config.PROMPT_WRITER,
        bench.ledger,
        max_tokens=config.PROMPT_WRITER_TOKENS,
        effort=config.JUDGE_EFFORT,
        public=True,
    )
    result = prompt_search.search(
        [*load_searches(), *load_questions()],
        _search_adapter(bench),
        prompt_search.writer(model, bench.cache),
        seed=load_prompt("translate_guidance"),
        stop=prompt_search.SpendingStop(bench.ledger),
    )
    show(report.save(prompt_search.candidates_table(result), "prompt_search"))
    found = result.best_candidate[prompt_search.COMPONENT]
    (config.EVALUATION_DIR / FOUND_GUIDANCE).write_text(f"{found}\n", encoding="utf-8")
    print(found, "\n")


def prompt_test(bench: Bench) -> None:
    """Ask the sealed search questions once, with the present instructions and the found ones."""
    found = (config.EVALUATION_DIR / FOUND_GUIDANCE).read_text(encoding="utf-8").strip()
    names = ("in use", "found by GEPA")
    prompts = dict(zip(names, (load_prompt("translate_guidance"), found), strict=True))
    cases = _half(load_searches(), config.SEALED)
    rows = prompt_search.compare(cases, _search_adapter(bench), prompts)
    keep_rows(rows, "prompt_rows")
    show(report.save(report.search_table(rows), "prompt_test"))
    show(
        report.save(
            pd.DataFrame([report.paired_gap(rows, "recall", "variant", *names)]), "prompt_gap"
        )
    )


RUNS = {
    "search": search,
    "answers": answer,
    "guard": guard,
    "talks": talk,
    "final": final,
    "sheet": sheet,
    "review": review,
    "failures": failure,
    "prompt": prompt,
    "prompt-test": prompt_test,
}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ai_act_assistant.evaluation")
    parser.add_argument("run", choices=RUNS)
    bench = Bench()
    RUNS[parser.parse_args(argv).run](bench)
    for byok, payer in ((True, "Claude"), (False, "OpenRouter")):
        print(f"{payer}, all runs so far: ${bench.ledger.spent(byok=byok):.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
