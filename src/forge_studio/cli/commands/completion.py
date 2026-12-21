"""``forge completion``: generate shell completion without editing the user's shell startup files."""

from __future__ import annotations

import os
import sys
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

from forge_studio.cli.commands.common import JsonOption
from forge_studio.cli.exitcodes import Exit
from forge_studio.cli.runner import CliError, Outcome, command
from forge_studio.cli.runtime import CliState


class Shell(StrEnum):
    bash = "bash"
    zsh = "zsh"
    fish = "fish"
    powershell = "powershell"


ShellArgument = Annotated[
    Shell | None, typer.Argument(help="Defaults to the shell in $SHELL (PowerShell on Windows).")
]
_EXTENSION = {"bash": "bash", "zsh": "zsh", "fish": "fish", "powershell": "ps1"}


def script_for(shell: Shell) -> str:
    # Private Typer module: its public counterpart edits ~/.bashrc directly.
    from typer._completion_shared import get_completion_script

    return get_completion_script(
        prog_name="forge", complete_var="_FORGE_COMPLETE", shell=shell.value
    )


def register_shells() -> None:
    """Teach Typer how to answer each shell; it does so itself only with ``add_completion=True``."""
    from typer._completion_classes import completion_init

    completion_init()


def _current_shell(chosen: Shell | None) -> Shell:
    if chosen is not None:
        return chosen
    if sys.platform == "win32":
        return Shell.powershell
    name = Path(os.environ.get("SHELL", "")).name
    if name in Shell.__members__:
        return Shell(name)
    raise CliError(
        "UNKNOWN_SHELL",
        "Could not tell which shell you use.",
        hint="Name it: forge completion install bash|zsh|fish|powershell",
        exit_code=Exit.USAGE,
    )


def _activation(shell: Shell, file: Path) -> tuple[str, str]:
    """(startup file, line to add)."""
    return {
        Shell.bash: ("~/.bashrc", f"source '{file}'"),
        Shell.zsh: ("~/.zshrc, after compinit", f"source '{file}'"),
        Shell.fish: ("~/.config/fish/config.fish", f"source '{file}'"),
        Shell.powershell: ("$PROFILE", f". '{file}'"),
    }[shell]


def register(app: typer.Typer) -> None:
    group = typer.Typer(help="Tab completion for your shell.", no_args_is_help=True)
    app.add_typer(group, name="completion")

    @group.command("show")
    @command("completion show")
    def show(
        ctx: typer.Context, shell: ShellArgument = None, json_out: JsonOption = False
    ) -> Outcome:
        """Print the completion script."""
        script = script_for(_current_shell(shell))
        return Outcome(
            data={"shell": _current_shell(shell).value, "script": script},
            human=lambda st: st.console.print(script, markup=False, soft_wrap=True),
        )

    @group.command("install")
    @command("completion install")
    def install(
        ctx: typer.Context, shell: ShellArgument = None, json_out: JsonOption = False
    ) -> Outcome:
        """Write the script under FORGE_HOME and print the one line that activates it."""
        from forge_studio.security.paths import atomic_write_text

        state: CliState = ctx.obj
        chosen = _current_shell(shell)
        folder = state.load_config().settings.resolved_home / "completions"
        folder.mkdir(parents=True, exist_ok=True)
        file = folder / f"forge.{_EXTENSION[chosen.value]}"
        atomic_write_text(file, script_for(chosen), overwrite=True)  # our own generated file
        startup, line = _activation(chosen, file)

        def human(st: CliState) -> None:
            st.console.print(f"{st.icon('ok')} wrote {file}", markup=False, soft_wrap=True)
            st.console.print(f"Add this line to {startup}:", markup=False)
            st.console.print(f"  {line}", markup=False, soft_wrap=True)

        return Outcome(
            data={
                "shell": chosen.value,
                "path": str(file),
                "startup_file": startup,
                "activation_line": line,
            },
            human=human,
        )
