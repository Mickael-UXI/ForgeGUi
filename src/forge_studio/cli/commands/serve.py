"""``forge serve``: run the MCP server (same code path as ``forge-studio-mcp serve``)."""

from __future__ import annotations

from argparse import Namespace
from enum import StrEnum
from typing import Annotated

import typer

from forge_studio.cli.commands.common import ToolProfile
from forge_studio.cli.runner import CliError, emit, error_outcome, from_forge_error
from forge_studio.cli.runtime import CliState
from forge_studio.errors import ForgeError


class Transport(StrEnum):
    stdio = "stdio"
    http = "http"


def register(app: typer.Typer) -> None:
    @app.command("serve")
    def serve(
        ctx: typer.Context,
        transport: Annotated[
            Transport, typer.Option(help="stdio for local clients, http for a loopback URL.")
        ] = Transport.stdio,
        host: Annotated[str | None, typer.Option(help="HTTP bind address (127.0.0.1).")] = None,
        port: Annotated[
            int | None, typer.Option(min=1, max=65535, help="HTTP port (8765).")
        ] = None,
        profile: Annotated[
            ToolProfile | None, typer.Option(help="Which tools clients are shown (full).")
        ] = None,
    ) -> None:
        """Run the MCP server. With stdio, stdout carries only the protocol."""
        from forge_studio.cli.legacy import cmd_serve

        state: CliState = ctx.obj
        blender = state.overrides.get("blender") or {}
        logging = state.overrides.get("logging") or {}
        args = Namespace(
            transport=transport.value,
            host=host,
            port=port,
            profile=profile.value if profile else None,
            home=state.overrides.get("home"),
            blender_path=blender.get("path"),
            log_level=logging.get("level"),
        )
        state.json_mode = False  # stdout belongs to the protocol; errors go to stderr as text
        try:
            code = cmd_serve(args)
        except ForgeError as exc:
            code = emit(state, "serve", error_outcome(from_forge_error(exc)))
        except OSError as exc:
            error = CliError("SERVE_FAILED", str(exc), hint="Try another --port.")
            code = emit(state, "serve", error_outcome(error))
        raise typer.Exit(code)
