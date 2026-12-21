"""``forge init``: first-run setup. Shows the plan, then writes; running it again changes nothing."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

import typer

from forge_studio.cli.commands.common import DryRunOption, JsonOption, YesOption, require_consent
from forge_studio.cli.exitcodes import Exit
from forge_studio.cli.runner import CliError, Outcome, command
from forge_studio.cli.runtime import CliState

INSTALL_HELP = (
    "Install Blender 4.2 or newer from https://www.blender.org/download/ (or your package "
    "manager), then run `forge init` again."
)


def _wanted_changes(state: CliState, theme: str | None) -> dict[str, Any]:
    """Settings that should be in the user file and are not there yet (dotted key -> value)."""
    from forge_studio.cli.userconfig import lookup, read_user_config

    wanted: dict[str, Any] = {}
    if state.overrides.get("home"):
        wanted["home"] = str(Path(state.overrides["home"]).expanduser().absolute())
    if state.overrides.get("blender"):
        wanted["blender.path"] = str(
            Path(state.overrides["blender"]["path"]).expanduser().absolute()
        )
    wanted["cli.theme"] = theme or state.load_config().settings.cli.theme
    current = read_user_config()
    changes: dict[str, Any] = {}
    for key, value in wanted.items():
        try:
            if lookup(current, key) == value:
                continue
        except KeyError:
            pass
        changes[key] = value
    return changes


def register(app: typer.Typer) -> None:
    @app.command("init")
    @command("init")
    def init(
        ctx: typer.Context,
        theme: Annotated[str | None, typer.Option(help="Colour theme to save.")] = None,
        yes: YesOption = False,
        dry_run: DryRunOption = False,
        json_out: JsonOption = False,
    ) -> Outcome:
        """Set up forge: data folder, Blender and theme.

        Global flags are saved too: `forge --home DIR --blender-path FILE init`.
        """
        from forge_studio.cli.commands.status import blender_summary
        from forge_studio.cli.ui.theme import all_themes
        from forge_studio.cli.userconfig import set_value
        from forge_studio.config import user_config_path

        state: CliState = ctx.obj
        home = state.load_config().settings.resolved_home
        themes = sorted(all_themes(home / "themes"))
        if theme is None and state.can_prompt and not yes and not dry_run:
            theme = typer.prompt(
                f"Theme ({', '.join(themes)})", default=state.theme.name, err=True
            ).strip()
        if theme is not None and theme not in themes:
            raise CliError(
                "THEME_NOT_FOUND",
                f"There is no theme called {theme!r}.",
                hint=f"Choose one of: {', '.join(themes)}.",
                exit_code=Exit.NOT_FOUND,
            )
        blender = blender_summary(state, probe=True)
        changes = _wanted_changes(state, theme)
        config_file = user_config_path()
        plan = [] if home.is_dir() else [f"create the folder {home}"]
        plan += [f"set {key} = {value} in {config_file}" for key, value in changes.items()]
        data: dict[str, Any] = {
            "home": str(home),
            "config_file": str(config_file),
            "blender": blender,
            "plan": plan,
            "applied": False,
        }
        warnings = [] if blender["found"] else [f"{blender['problem']} {INSTALL_HELP}"]

        def human(st: CliState) -> None:
            if blender["found"]:
                version = blender["version"] or "bpy module"
                text = f"{st.icon('ok')} Blender {version}: {blender['executable']}"
                st.console.print(text, markup=False, soft_wrap=True)
            verb = "done" if data["applied"] else "would"
            for step in plan:
                text = f"{st.icon('ok' if data['applied'] else 'bullet')} {verb}: {step}"
                st.console.print(text, markup=False, soft_wrap=True)
            if not plan:
                st.console.print(f"{st.icon('ok')} Already set up; nothing to change.")
            if data["applied"] or not plan:
                st.console.print("Next: forge doctor, then forge connect")

        if plan and not dry_run:
            question = "Set up forge now?\n" + "\n".join(f"  - {step}" for step in plan) + "\n"
            require_consent(
                state, question, yes=yes, how="Run `forge init --yes`, or --dry-run to look first."
            )
            home.mkdir(parents=True, exist_ok=True)
            for key, value in changes.items():
                set_value(key, value)
            data["applied"] = True
        return Outcome(data=data, human=human, warnings=warnings)
