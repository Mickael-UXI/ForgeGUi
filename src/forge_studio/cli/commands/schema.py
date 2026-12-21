"""``forge schema``: tool definitions for AIs and programs that do not speak MCP."""

from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any

import typer

from forge_studio.cli.commands.common import JsonOption, ToolProfile
from forge_studio.cli.exitcodes import Exit
from forge_studio.cli.runner import CliError, Outcome, command
from forge_studio.cli.runtime import CliState


class SchemaFormat(StrEnum):
    openai = "openai"
    openai_chat = "openai-chat"
    gemini = "gemini"
    anthropic = "anthropic"
    openapi = "openapi"
    jsonschema = "jsonschema"


def build_document(format_: str, profile: str, server_url: str | None) -> tuple[Any, int]:
    from forge_studio.adapters_nonmcp.openapi import DEFAULT_SERVER_URL, build_openapi
    from forge_studio.adapters_nonmcp.schemas import export_tools
    from forge_studio.profiles import tools_in

    tools = tools_in(profile)
    if format_ == "openapi":
        return build_openapi(tools, server_url or DEFAULT_SERVER_URL), len(tools)
    if server_url:
        raise CliError("USAGE", "--server-url only goes with --format openapi.",
                       exit_code=Exit.USAGE)  # fmt: skip
    return export_tools(tools, format_), len(tools)


def register(app: typer.Typer) -> None:
    group = typer.Typer(help="Tool definitions for AIs without MCP.", no_args_is_help=True)
    app.add_typer(group, name="schema")

    @group.command("export")
    @command("schema export")
    def export(
        ctx: typer.Context,
        format_: Annotated[
            SchemaFormat,
            typer.Option("--format", "-f", help="openai is the Responses API; most local model "
                         "servers copy openai-chat."),
        ],
        profile: Annotated[
            ToolProfile, typer.Option(help="Which tools to include.")
        ] = ToolProfile.full,
        output: Annotated[
            Path | None, typer.Option("--output", "-o", help="Write to this file, not to stdout.")
        ] = None,
        overwrite: Annotated[bool, typer.Option(help="Replace an existing output file.")] = False,
        server_url: Annotated[
            str | None, typer.Option(help="The gateway's address, for --format openapi.")
        ] = None,
        json_out: JsonOption = False,
    ) -> Outcome:  # fmt: skip
        """Print the tools in the format a vendor's API expects."""
        document, count = build_document(format_.value, profile.value, server_url)
        data: dict[str, Any] = {"format": format_.value, "profile": profile.value, "tools": count}
        text = json.dumps(document, indent=2, ensure_ascii=True) + "\n"
        if output is None:

            def to_stdout(state: CliState) -> None:
                typer.echo(text, nl=False)  # exactly the document, so it can be piped

            return Outcome(data=data | {"document": document}, human=to_stdout)

        from forge_studio.security.paths import atomic_write_text

        path = output.expanduser().absolute()
        if not path.parent.is_dir():
            raise CliError("NOT_FOUND", f"There is no folder {path.parent}.",
                           exit_code=Exit.NOT_FOUND)  # fmt: skip
        atomic_write_text(path, text, overwrite=overwrite)
        return Outcome(
            data=data | {"path": str(path)},
            human=lambda st: st.console.print(f"{count} tools written to {path}", markup=False),
        )
