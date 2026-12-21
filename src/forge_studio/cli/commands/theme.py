"""``forge theme``: list, preview and choose a colour theme."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated

import typer

from forge_studio.cli.commands.common import JsonOption
from forge_studio.cli.exitcodes import Exit
from forge_studio.cli.runner import CliError, Outcome, command
from forge_studio.cli.runtime import CliState

if TYPE_CHECKING:
    from pathlib import Path

    from forge_studio.cli.ui.theme import Theme

ThemeArgument = Annotated[str, typer.Argument(help="Theme name")]


def _folder(state: CliState) -> Path:
    return state.load_config().settings.resolved_home / "themes"


def _find(state: CliState, name: str) -> Theme:
    from forge_studio.cli.ui.theme import all_themes

    themes = all_themes(_folder(state))
    if name not in themes:
        raise CliError(
            "THEME_NOT_FOUND",
            f"There is no theme called {name!r}.",
            hint=f"Choose one of: {', '.join(sorted(themes))}.",
            exit_code=Exit.NOT_FOUND,
        )
    return themes[name]


def register(app: typer.Typer) -> None:
    group = typer.Typer(help="List, preview and choose a colour theme.", no_args_is_help=True)
    app.add_typer(group, name="theme")

    @group.command("list")
    @command("theme list")
    def list_(ctx: typer.Context, json_out: JsonOption = False) -> Outcome:
        """List the built-in themes and your own (FORGE_HOME/themes/*.toml)."""
        from forge_studio.cli.ui.theme import all_themes, invalid_user_themes

        folder = _folder(ctx.obj)
        active = ctx.obj.load_config().settings.cli.theme
        themes = [all_themes(folder)[name] for name in sorted(all_themes(folder))]
        rows = [
            {
                "name": t.name,
                "description": t.description,
                "source": "built-in" if t.builtin else str(t.path),
                "active": t.name == active,
            }
            for t in themes
        ]

        def human(state: CliState) -> None:
            from forge_studio.cli.ui.widgets import make_table

            cells = [
                ("active" if r["active"] else "", str(r["name"]), str(r["description"]))
                for r in rows
            ]
            state.console.print(make_table(state, ("", "Theme", "Description"), cells))

        problems = [f"{name}: {why}" for name, why in invalid_user_themes(folder).items()]
        return Outcome(data={"themes": rows, "folder": str(folder)}, human=human, warnings=problems)

    @group.command("set")
    @command("theme set")
    def set_(ctx: typer.Context, name: ThemeArgument, json_out: JsonOption = False) -> Outcome:
        """Make a theme the default."""
        from forge_studio.cli.userconfig import set_value

        _find(ctx.obj, name)
        change = set_value("cli.theme", name)
        return Outcome(
            data={"theme": name, "changed": change.changed, "path": str(change.path)},
            human=lambda st: st.console.print(f"{st.icon('ok')} theme set to {name}", markup=False),
        )

    @group.command("preview")
    @command("theme preview")
    def preview(ctx: typer.Context, name: ThemeArgument, json_out: JsonOption = False) -> Outcome:
        """Show the styles of a theme without choosing it."""
        theme = _find(ctx.obj, name)

        def human(state: CliState) -> None:
            from rich.text import Text

            from forge_studio.cli.runtime import make_console
            from forge_studio.cli.ui.widgets import key_values

            console = make_console(state.caps, theme)
            samples = {
                "ok": f"{state.icon('ok')} exported chest.glb",
                "warn": f"{state.icon('warn')} 1 object has unapplied scale",
                "error": f"{state.icon('fail')} Blender was not found",
            }
            console.print(
                key_values(
                    [
                        (key, Text(samples.get(key, f"{key} text"), style=f"forge.{key}"))
                        for key in theme.styles
                    ]
                )
            )

        return Outcome(
            data={
                "name": theme.name,
                "description": theme.description,
                "background": theme.background,
                "styles": theme.styles,
                "gradient": list(theme.gradient),
            },
            human=human,
        )
