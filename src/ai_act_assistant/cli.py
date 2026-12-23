"""
The command line: `ai-act ingest`, `check`, `ask` and `serve`.

`check` is made for a scheduler. It ends with 0 when the law in use is the newest text, with
1 when there is a newer one and with 2 when the question could not be answered.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

import httpx
import uvicorn

from ai_act_assistant import config
from ai_act_assistant.assistant import AssistantError, InputError
from ai_act_assistant.corpus import Corpus, load_sources
from ai_act_assistant.corpus.sources import SourceError
from ai_act_assistant.events import Done, Refused, Step, ToolUse
from ai_act_assistant.ledger import BudgetError
from ai_act_assistant.openrouter import ServiceError
from ai_act_assistant.search.index import IndexUnavailableError
from ai_act_assistant.services import (
    build_assistant,
    build_ledger,
    build_searcher,
    build_service,
    check_law,
)
from ai_act_assistant.tools.checks import check_rules

EXPECTED = (
    AssistantError,
    BudgetError,
    FileNotFoundError,
    IndexUnavailableError,
    InputError,
    ServiceError,
    SourceError,
)


def ingest(_: argparse.Namespace) -> int:
    """Download what is missing, check the tools against the law, and fill the database."""
    with httpx.Client(timeout=config.DOWNLOAD_TIMEOUT_S) as client:
        corpus = load_sources(config.RAW_DIR, client)
    problems = check_rules(corpus)
    if problems:
        raise SourceError("The tools no longer match the law: " + "; ".join(problems))
    corpus.save(config.CORPUS_PATH)
    print(f"{len(corpus.provisions):,} provisions in {len(corpus.passages):,} passages.")
    searcher = build_searcher(corpus, build_service(build_ledger()))
    print(f"{searcher.index.fill(corpus.passages, searcher.embeddings):,} passages embedded.")
    return 0


def check(_: argparse.Namespace) -> int:
    status = check_law()
    if status.is_current:
        print(f"The text of {status.used} is current.")
        return 0
    print(
        f"There is a newer text of {status.latest}; this app uses {status.used}. Set LAW_CELEX in "
        "config.py and run: ai-act ingest"
    )
    return 1


def ask(arguments: argparse.Namespace) -> int:
    assistant = build_assistant(Corpus.load(config.CORPUS_PATH), build_ledger())
    for event in assistant.answer(arguments.question, model_id=arguments.model):
        if isinstance(event, Step) and event.status == "done":
            print(f"{event.name}: {event.seconds:.1f} s", file=sys.stderr)
        elif isinstance(event, ToolUse) and event.result:
            print(f"tool: {event.title}", file=sys.stderr)
        elif isinstance(event, (Refused, Done)):
            print(event.text)
        if isinstance(event, Done):
            print("\n".join(event.problems + event.notices), file=sys.stderr)
            print(f"${event.cost_usd:.4f}, {event.seconds:.1f} s", file=sys.stderr)
    return 0


def serve(arguments: argparse.Namespace) -> int:
    uvicorn.run("ai_act_assistant.api.app:app", host=config.API_HOST, port=arguments.port)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ai-act", description="Assistant for the EU AI Act.")
    commands = parser.add_subparsers(required=True)
    for function, text in (
        (ingest, "load the law and the guidelines into the knowledge base"),
        (check, "ask whether a newer text of the law exists"),
        (ask, "answer one question"),
        (serve, "start the server of the web app"),
    ):
        command = commands.add_parser(function.__name__, help=text)
        command.set_defaults(run=function)
        if function is ask:
            command.add_argument("question")
            command.add_argument("--model", choices=config.CHAT_MODELS, default=config.ANSWER_MODEL)
        elif function is serve:
            command.add_argument("--port", type=int, default=config.API_PORT)
    arguments = parser.parse_args(argv)
    try:
        return arguments.run(arguments)
    except EXPECTED as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
