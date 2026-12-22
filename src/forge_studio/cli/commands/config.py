"""``forge config``: read and edit the per-user configuration file."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
from typing import Annotated, Any

import typer

from forge_studio.cli.commands.common import DryRunOption, JsonOption
from forge_studio.cli.exitcodes import Exit
from forge_studio.cli.runner import CliError, Outcome, command
from forge_studio.cli.runtime import CliState
from forge_studio.outside import outside_program

KeyArgument = Annotated[str, typer.Argument(help="Dotted key, for example blender.path")]


def _flatten(data: dict[str, Any], prefix: str = "") -> list[tuple[str, Any]]:
    rows: list[tuple[str, Any]] = []
    for name, value in data.items():
        key = f"{prefix}{name}"
        if isinstance(value, dict):
            rows += _flatten(value, f"{key}.")
        else:
            rows.append((key, value))
    return rows


def _effective(state: CliState) -> tuple[dict[str, Any], list[str]]:
    loaded = state.load_config()
    data = loaded.settings.redacted()
    data["home"] = data.pop("resolved_home")  # show the directory really in use
    return data, loaded.sources


def register(app: typer.Typer) -> None:
    group = typer.Typer(help="Read and change settings.", no_args_is_help=True)
    app.add_typer(group, name="config")

    @group.command("list")
    @command("config list")
    def list_(ctx: typer.Context, json_out: JsonOption = False) -> Outcome:
        """Show every setting in effect (secrets hidden) and where it comes from."""
        data, sources = _effective(ctx.obj)

        def human(state: CliState) -> None:
            from forge_studio.cli.ui.widgets import make_table

            rows = [(k, "" if v is None else str(v)) for k, v in _flatten(data)]
            state.console.print(make_table(state, ("Setting", "Value"), rows))
            state.console.print(f"layers, last one wins: {', '.join(sources)}", markup=False)

        return Outcome(data={"settings": data, "sources": sources}, human=human)

    @group.command("get")
    @command("config get")
    def get(ctx: typer.Context, key: KeyArgument, json_out: JsonOption = False) -> Outcome:
        """Print one setting."""
        from forge_studio.cli.userconfig import lookup, unknown_key

        data, _ = _effective(ctx.obj)
        try:
            value = lookup(data, key)
        except KeyError:
            raise unknown_key(key) from None
        return Outcome(
            data={"key": key, "value": value},
            human=lambda st: st.console.print(
                "" if value is None else str(value), markup=False, soft_wrap=True
            ),
        )

    @group.command("set")
    @command("config set")
    def set_(
        ctx: typer.Context,
        key: KeyArgument,
        value: Annotated[str, typer.Argument(help='Text, a number, true/false or ["a", "b"].')],
        json_out: JsonOption = False,
    ) -> Outcome:
        """Validate and save one setting in your config file (a backup is kept)."""
        from forge_studio.cli.userconfig import parse_value, set_value

        change = set_value(key, parse_value(value))
        return _change_outcome(change)

    @group.command("unset")
    @command("config unset")
    def unset(ctx: typer.Context, key: KeyArgument, json_out: JsonOption = False) -> Outcome:
        """Remove one setting from your config file, so the default applies again."""
        from forge_studio.cli.userconfig import unset_value

        return _change_outcome(unset_value(key))

    @group.command("path")
    @command("config path")
    def path(ctx: typer.Context, json_out: JsonOption = False) -> Outcome:
        """Print the location of your config file."""
        from forge_studio.config import user_config_path

        file = user_config_path()
        return Outcome(
            data={"path": str(file), "exists": file.is_file()},
            human=lambda st: st.console.print(str(file), markup=False, soft_wrap=True),
        )

    @group.command("edit")
    @command("config edit")
    def edit(ctx: typer.Context, dry_run: DryRunOption = False) -> Outcome:
        """Open your config file in $VISUAL or $EDITOR and check it afterwards."""
        from forge_studio.config import user_config_path

        state: CliState = ctx.obj
        argv = _editor()
        file = user_config_path()
        if dry_run:
            return Outcome(
                data={"command": [*argv, str(file)]},
                human=lambda st: st.console.print(
                    f"would run: {shlex.join([*argv, str(file)])}", markup=False, soft_wrap=True
                ),
            )
        if not state.can_prompt:
            raise CliError(
                "NOT_INTERACTIVE",
                "An editor needs a terminal.",
                hint="Use `forge config set KEY VALUE` in scripts.",
                exit_code=Exit.REFUSED,
            )
        file.parent.mkdir(parents=True, exist_ok=True)
        with outside_program():
            subprocess.run([*argv, str(file)], check=False)  # noqa: S603 - the user's own editor
        state.load_config()  # raises CONFIG_INVALID with the exact problem
        return Outcome(human=lambda st: st.console.print("The configuration is valid."))


def _editor() -> list[str]:
    configured = os.environ.get("VISUAL") or os.environ.get("EDITOR")
    if configured:
        return shlex.split(configured, posix=sys.platform != "win32")
    fallbacks = ("notepad",) if sys.platform == "win32" else ("nano", "vim", "vi")
    for name in fallbacks:
        if shutil.which(name):
            return [name]
    raise CliError(
        "NO_EDITOR",
        "No text editor was found.",
        hint="Set EDITOR, or use `forge config set KEY VALUE`.",
        exit_code=Exit.UNAVAILABLE,
    )


def _change_outcome(change: Any) -> Outcome:
    def human(state: CliState) -> None:
        if not change.changed:
            state.console.print(f"{change.key} already has that value.", markup=False)
            return
        new = "(default)" if change.new is None else change.new
        state.console.print(f"{state.icon('ok')} {change.key} = {new}", markup=False)
        if change.backup:
            state.console.print(f"  backup: {change.backup}", markup=False, soft_wrap=True)

    return Outcome(
        data={
            "key": change.key,
            "old": change.old,
            "new": change.new,
            "changed": change.changed,
            "path": str(change.path),
            "backup": str(change.backup) if change.backup else None,
        },
        human=human,
    )
