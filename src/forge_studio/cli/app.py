"""The ``forge`` Typer application: global options, command registration, invocation."""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any

import typer

from forge_studio import __version__
from forge_studio.cli.commands import (
    clients,
    completion,
    config,
    doctor,
    gateway,
    init,
    schema,
    serve,
    status,
    studio,
    theme,
    tools,
)
from forge_studio.cli.exitcodes import Exit
from forge_studio.cli.runner import CliError, emit, error_outcome, json_document, write_json
from forge_studio.cli.runtime import build_state, settings_overrides

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
# Typer vendors its own Click, so the class is taken from a public Typer exception's bases.
UsageError: Any = typer.BadParameter.__mro__[1]


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"forge {__version__}")
        raise typer.Exit


def _log_level(value: str | None) -> str | None:
    if value is not None and value.upper() not in LOG_LEVELS:
        raise typer.BadParameter(f"choose one of {', '.join(LOG_LEVELS)}")
    return value


def build_app() -> typer.Typer:
    app = typer.Typer(
        name="forge",
        help="Create, check and export 3D assets with Blender, from the shell or from any AI.",
        invoke_without_command=True,
        add_completion=False,  # `forge completion` does this without editing shell startup files
        rich_markup_mode=None,
        pretty_exceptions_enable=False,
        context_settings={"help_option_names": ["-h", "--help"]},
    )

    @app.callback()
    def root(
        ctx: typer.Context,
        json_out: Annotated[
            bool, typer.Option("--json", help="Print one JSON document instead of text.")
        ] = False,
        quiet: Annotated[
            bool, typer.Option("--quiet", "-q", help="Only warnings and errors.")
        ] = False,
        plain: Annotated[
            bool, typer.Option("--plain", help="Words only: no colour, symbols or boxes.")
        ] = False,
        no_color: Annotated[bool, typer.Option("--no-color", help="Disable colour.")] = False,
        no_input: Annotated[bool, typer.Option("--no-input", help="Never ask a question.")] = False,
        theme_name: Annotated[
            str | None, typer.Option("--theme", help="Theme for this run only.")
        ] = None,
        home: Annotated[Path | None, typer.Option(help="FORGE_HOME for this run.")] = None,
        blender_path: Annotated[
            Path | None, typer.Option(help="Blender executable for this run.")
        ] = None,
        log_level: Annotated[
            str | None, typer.Option(help="/".join(LOG_LEVELS), callback=_log_level)
        ] = None,
        version: Annotated[
            bool,
            typer.Option("--version", "-V", is_eager=True, callback=_version_callback,
                         help="Print the version."),
        ] = False,
    ) -> None:  # fmt: skip
        ctx.obj = build_state(
            json_mode=json_out,
            quiet=quiet,
            plain=plain,
            no_color=no_color,
            no_input=no_input,
            theme_name=theme_name,
            overrides=settings_overrides(home, blender_path, log_level),
        )
        if ctx.invoked_subcommand is None:
            raise typer.Exit(emit(ctx.obj, "status", status.overview(ctx.obj)))

    for module in (
        init,
        doctor,
        status,
        clients,
        config,
        tools,
        schema,
        serve,
        gateway,
        studio,
        theme,
        completion,
    ):
        module.register(app)
    return app


def invoke(argv: Sequence[str]) -> int:
    """Run the CLI and return the exit code. Usage errors honour ``--json`` too."""
    if "_FORGE_COMPLETE" in os.environ:  # the shell is asking for completions
        completion.register_shells()
        build_app()(args=list(argv), prog_name="forge", complete_var="_FORGE_COMPLETE")
        return Exit.OK
    try:
        code = build_app()(args=list(argv), prog_name="forge", standalone_mode=False)
    except UsageError as exc:
        error = CliError(
            "USAGE",
            exc.format_message(),
            hint=f"Run `{exc.ctx.command_path if exc.ctx else 'forge'} --help`.",
            exit_code=Exit.USAGE,
        )
        if "--json" in argv:
            write_json(json_document("usage", error_outcome(error)))
            return Exit.USAGE
        return emit(build_state(plain="--plain" in argv), "usage", error_outcome(error))
    except typer.Abort:  # Ctrl-C or end of input at a prompt
        sys.stderr.write("Aborted; nothing was changed.\n")
        return Exit.INTERRUPTED
    return code if isinstance(code, int) else Exit.OK
