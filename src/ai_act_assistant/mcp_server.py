"""
The six tools for any MCP client, such as Claude Desktop or VS Code: `ai-act-mcp`.

The server offers what the assistant itself uses, from the same descriptions, so another
model can check a risk class, a date or a fine without this app.
"""

from __future__ import annotations

import inspect
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from ai_act_assistant import config
from ai_act_assistant.corpus import Corpus
from ai_act_assistant.services import build_ledger, build_searcher, build_service
from ai_act_assistant.sources import SourceList
from ai_act_assistant.tools.toolbox import Toolbox, ToolSpec


def _function(toolbox: Toolbox, spec: ToolSpec):
    """A function with one parameter per argument, which is where MCP reads the schema."""

    def call(**arguments: object) -> str:
        text, _ = toolbox.run(spec.name, arguments, SourceList(toolbox.corpus))
        return text

    call.__signature__ = inspect.Signature(
        [
            inspect.Parameter(
                name,
                inspect.Parameter.KEYWORD_ONLY,
                default=inspect.Parameter.empty if field.is_required() else field.default,
                annotation=Annotated[field.annotation, field],
            )
            for name, field in spec.arguments.model_fields.items()
        ],
        return_annotation=str,
    )
    return call


def build_server(toolbox: Toolbox) -> MCPServer:
    server = MCPServer("ai_act_mcp", instructions=config.MCP_INSTRUCTIONS)
    for spec in toolbox.specs:
        server.add_tool(
            _function(toolbox, spec),
            name=spec.name,
            title=spec.title,
            description=spec.description,
            annotations=ToolAnnotations(
                read_only_hint=True, idempotent_hint=True, open_world_hint=False
            ),
            structured_output=False,
        )
    return server


def main() -> None:
    corpus = Corpus.load(config.CORPUS_PATH)
    searcher = build_searcher(corpus, build_service(build_ledger()))
    build_server(Toolbox(corpus, searcher)).run()


if __name__ == "__main__":
    main()
