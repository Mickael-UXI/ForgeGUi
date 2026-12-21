"""``forge`` without arguments, and ``forge version``."""

from __future__ import annotations

import importlib.metadata
import platform
import sys
from pathlib import Path
from typing import Annotated, Any

import typer

from forge_studio import __version__
from forge_studio.cli.commands.common import JsonOption
from forge_studio.cli.runner import Outcome, command
from forge_studio.cli.runtime import CliState

TAGLINE = "3D asset creation for any AI, on your own machine"
_PACKAGES = ("mcp", "pydantic", "typer", "rich", "uvicorn", "bpy")


def _package_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def blender_summary(state: CliState, *, probe: bool) -> dict[str, Any]:
    """Where Blender is. ``probe`` also runs ``blender --version`` (slower)."""
    from forge_studio.backends.discovery import resolve_launch
    from forge_studio.errors import ForgeError

    try:
        spec = resolve_launch(state.load_config().settings, probe=probe)
    except ForgeError as exc:
        return {"found": False, "problem": exc.message}
    version = ".".join(map(str, spec.version)) if spec.version else None
    return {
        "found": True,
        "launcher": spec.mode,
        "executable": str(spec.executable),
        "source": spec.source,
        "version": version,
    }


def overview(state: CliState) -> Outcome:
    from forge_studio.clients import record
    from forge_studio.config import user_config_path

    blender = blender_summary(state, probe=False)
    config_file = user_config_path()
    home = None if state.config_error else str(state.load_config().settings.resolved_home)
    if state.config_error:
        next_step = "forge doctor"
    elif not blender["found"] or not config_file.is_file():
        next_step = "forge init"
    elif not record.load(Path(home or "")):
        next_step = "forge connect"
    else:
        next_step = "forge doctor"
    data = {
        "version": __version__,
        "home": home,
        "config_file": str(config_file),
        "config_file_exists": config_file.is_file(),
        "config_error": state.config_error,
        "blender": blender,
        "next_step": next_step,
    }

    def human(st: CliState) -> None:
        from rich.text import Text

        from forge_studio.cli.ui.banner import wordmark
        from forge_studio.cli.ui.widgets import key_values, status_cell

        if st.show_banner and st.caps.decorations and not st.plain:
            st.console.print(
                wordmark(
                    st.theme,
                    unicode=st.caps.unicode,
                    width=st.caps.width,
                    tagline=f"{TAGLINE}  v{__version__}\n",
                )
            )
        else:
            st.console.print(Text(f"forge {__version__}", style="forge.heading"))
        found = status_cell(st, "ok" if blender["found"] else "fail")
        found.append(
            f"  {blender['executable']}" if blender["found"] else f"  {blender['problem']}",
            style="default",
        )
        st.console.print(
            key_values(
                [
                    ("Blender", found),
                    ("Home", home or "unknown (the configuration is invalid)"),
                    ("Config", f"{config_file}{'' if config_file.is_file() else ' (not created)'}"),
                ]
            )
        )
        line = Text("\nNext: ", style="forge.muted")
        line.append(next_step, style="forge.accent")
        line.append("   all commands: ", style="forge.muted")
        line.append("forge --help", style="forge.accent")
        st.console.print(line)

    warnings = [f"The configuration is invalid: {state.config_error}"] if state.config_error else []
    return Outcome(data=data, human=human, warnings=warnings)


def register(app: typer.Typer) -> None:
    @app.command("version")
    @command("version")
    def version(
        ctx: typer.Context,
        verbose: Annotated[
            bool, typer.Option("--verbose", "-v", help="Add libraries, platform and Blender.")
        ] = False,
        json_out: JsonOption = False,
    ) -> Outcome:
        """Show the version of forge and, with --verbose, of everything it uses."""
        data: dict[str, Any] = {"version": __version__}
        if verbose:
            data |= {
                "python": platform.python_version(),
                "platform": platform.platform(),
                "frozen": bool(getattr(sys, "frozen", False)),
                "executable": sys.executable,
                "packages": {name: _package_version(name) for name in _PACKAGES},
                "blender": blender_summary(ctx.obj, probe=True),
            }

        def human(state: CliState) -> None:
            from forge_studio.cli.ui.widgets import key_values

            if not verbose:
                state.console.print(f"forge {__version__}", markup=False)
                return
            blender = data["blender"]
            pairs = [
                ("forge", __version__),
                ("python", data["python"]),
                ("platform", data["platform"]),
                ("build", "standalone executable" if data["frozen"] else "Python package"),
            ]
            pairs += [(k, v or "not installed") for k, v in data["packages"].items()]
            pairs.append(
                (
                    "blender",
                    f"{blender['version'] or 'bpy module'} ({blender['executable']})"
                    if blender["found"]
                    else blender["problem"],
                )
            )
            state.console.print(key_values(pairs))

        return Outcome(data=data, human=human)
