"""``forge studio``: the desktop app."""

from __future__ import annotations

from typing import Annotated

import typer

from forge_studio.cli.runner import CliError, Outcome, command
from forge_studio.cli.runtime import CliState


def missing_parts() -> list[str]:
    """Packages of the [studio] extra that are not installed."""
    from importlib.util import find_spec

    return [name for name in ("anthropic", "openai", "keyring") if find_spec(name) is None]


def register(app: typer.Typer) -> None:
    @app.command("studio")
    @command("studio")
    def studio(
        ctx: typer.Context,
        browser: Annotated[
            bool, typer.Option("--browser", help="Use the web browser instead of a window.")
        ] = False,
        no_open: Annotated[
            bool, typer.Option("--no-open", help="Only print the address; open nothing.")
        ] = False,
        port: Annotated[
            int | None, typer.Option(min=1, max=65535, help="Port on 127.0.0.1 (a free one).")
        ] = None,
    ) -> Outcome:
        """Open Forge Studio: a 3D stage and a conversation with Claude and ChatGPT."""
        from forge_studio.logging_setup import setup_logging

        state: CliState = ctx.obj
        missing = missing_parts()
        if missing:
            raise CliError(
                "STUDIO_NOT_INSTALLED",
                f"Forge Studio needs {', '.join(missing)}.",
                hint='Install it with: pip install "forge-studio-mcp[studio]"',
            )
        from forge_studio.studio.window import run_in_browser, run_in_window, web_view

        settings = state.load_config().settings
        if port is not None:
            settings.studio.port = port
        quiet = settings.logging.model_copy(update={"level": "WARNING"})
        chosen = settings.logging if "logging" in state.overrides else quiet
        setup_logging(chosen, settings.resolved_home / "logs")
        view = None if browser or no_open else web_view()
        if view is not None:
            run_in_window(view, settings)
        else:
            run_in_browser(settings, lambda url: _announce(state, url), show=not no_open)
        return Outcome({}, lambda _: None)


def _announce(state: CliState, address: str) -> None:
    state.console.print("Forge Studio is running. Open this address in a browser:", markup=False)
    state.console.print(f"  {address}", markup=False, soft_wrap=True)
    state.console.print("Press Ctrl-C to stop it.", markup=False)
