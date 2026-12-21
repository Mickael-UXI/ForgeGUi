"""``forge doctor``: run every diagnostic; ``--fix`` repairs the few things that are safe to fix."""

from __future__ import annotations

import asyncio
import shutil
import socket
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any

import typer

from forge_studio.cli.commands.common import JsonOption
from forge_studio.cli.exitcodes import Exit
from forge_studio.cli.runner import CliError, Outcome, command
from forge_studio.cli.runtime import CliState

if TYPE_CHECKING:
    from forge_studio.config import LoadedConfig
    from forge_studio.doctor import Check


def _check_path() -> Check:
    from forge_studio.doctor import OK, WARN, Check

    found = shutil.which("forge")
    if found:
        return Check("path", OK, f"`forge` resolves to {found}")
    folder = Path(sys.argv[0]).absolute().parent
    return Check(
        "path",
        WARN,
        "`forge` is not on PATH; it only works with its full path.",
        f"Add {folder} to PATH.",
    )


def _check_port(host: str, port: int) -> Check:
    from forge_studio.doctor import OK, WARN, Check

    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as probe:
        if sys.platform != "win32":  # on Windows SO_REUSEADDR would hide a port in use
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((host, port))
        except OSError as exc:
            return Check(
                "http-port",
                WARN,
                f"{host}:{port} cannot be used right now ({exc.strerror or exc}).",
                "Only matters for the HTTP transport: stop the other program or set http.port.",
            )
    return Check("http-port", OK, f"{host}:{port} is free for the HTTP transport")


def _check_gateway(home: Path) -> Check:
    from forge_studio.doctor import OK, WARN, Check
    from forge_studio.errors import GatewayError
    from forge_studio.gateway.state import RunState

    if not (home / "gateway").is_dir():  # looking must not create anything
        return Check("gateway", OK, "the remote gateway is not running")
    try:
        info = RunState(home).current()
    except GatewayError as exc:
        return Check("gateway", WARN, exc.message, exc.hint or "")
    if info is None:
        return Check("gateway", OK, "the remote gateway is not running")
    if not info.exposed:
        return Check("gateway", OK, f"running at {info.url}, for this machine only")
    return Check(
        "gateway",
        WARN,
        f"Other machines can reach Forge at {info.public_url or info.url}.",
        "Stop it when you do not need it: forge gateway stop",
    )


def _check_theme(loaded: LoadedConfig) -> Check:
    from forge_studio.cli.ui.theme import all_themes
    from forge_studio.doctor import OK, WARN, Check

    name = loaded.settings.cli.theme
    if name in all_themes(loaded.settings.resolved_home / "themes"):
        return Check("theme", OK, f"theme {name}")
    return Check(
        "theme",
        WARN,
        f"Theme {name!r} does not exist; the default is used instead.",
        "Run `forge doctor --fix` or `forge theme set forge-dark`.",
    )


def _check_clients() -> list[Check]:
    """Connected clients whose entry can no longer start (a moved or deleted environment)."""
    from forge_studio.clients import all_adapters
    from forge_studio.clients.base import Host
    from forge_studio.doctor import OK, WARN, Check

    host = Host.current()
    connected, checks = [], []
    for adapter in all_adapters().values():
        seen = adapter.detect(host)
        if seen.problem:
            checks.append(Check("client", WARN, f"{adapter.display_name}: {seen.problem}"))
        if seen.entry is None:
            continue
        connected.append(adapter.id)
        program = str(seen.entry.get("command", ""))
        if program and shutil.which(program) is None:
            detail = f"{adapter.display_name} is set to start {program}, which does not exist."
            checks.append(Check("client", WARN, detail, f"Run `forge connect {adapter.id}`."))
    names = ", ".join(connected) or "none yet (forge connect)"
    return [Check("clients", OK, f"connected AI clients: {names}"), *checks]


def _apply_fixes() -> list[str]:
    """Repair stale values in the *user* config file. Each write keeps a backup.

    Only settings that are provably broken are touched: a theme that does not exist, and a Blender
    path that is not a file. Removing them falls back to the default and to discovery.
    """
    from forge_studio.cli.ui.theme import all_themes
    from forge_studio.cli.userconfig import read_user_config, set_value, unset_value
    from forge_studio.config import ForgeSettings

    done: list[str] = []
    raw = read_user_config()
    path = (raw.get("blender") or {}).get("path")
    if path and not Path(str(path)).expanduser().is_file():
        change = unset_value("blender.path")
        done.append(f"removed the stale blender.path {path} (backup: {change.backup})")
    settings = ForgeSettings.model_validate(read_user_config())
    if settings.cli.theme not in all_themes(settings.resolved_home / "themes"):
        change = set_value("cli.theme", "forge-dark")
        done.append(f"theme reset to forge-dark (backup: {change.backup})")
    return done


def register(app: typer.Typer) -> None:
    @app.command("doctor")
    @command("doctor")
    def doctor(
        ctx: typer.Context,
        fix: Annotated[
            bool, typer.Option("--fix", help="Repair stale settings in your config (with backup).")
        ] = False,
        worker: Annotated[
            bool, typer.Option("--worker/--no-worker", help="Also start a real Blender worker.")
        ] = True,
        json_out: JsonOption = False,
    ) -> Outcome:
        """Check Python, the SDK, Blender, storage, ports and configuration."""
        from forge_studio.doctor import FAIL, OK, WARN, run_doctor, to_json
        from forge_studio.logging_setup import setup_logging

        state: CliState = ctx.obj
        fixed = _apply_fixes() if fix else []
        loaded = state.load_config()
        quiet_logs = loaded.settings.logging.model_copy(
            update={
                "to_file": False,
                "level": "WARNING"
                if "logging" not in state.overrides
                else loaded.settings.logging.level,
            }
        )
        setup_logging(quiet_logs, None)
        checks = asyncio.run(run_doctor(loaded, start_worker=worker))
        http = loaded.settings.http
        checks += [_check_path(), _check_port(http.host, http.port), _check_theme(loaded)]
        checks.append(_check_gateway(loaded.settings.resolved_home))
        checks += _check_clients()
        counts = {s: sum(c.status == s for c in checks) for s in (OK, WARN, FAIL)}
        data: dict[str, Any] = {"checks": to_json(checks), "counts": counts, "fixed": fixed}

        def human(st: CliState) -> None:
            from forge_studio.cli.ui.widgets import make_table, status_cell

            rows = [
                (
                    status_cell(st, c.status),
                    c.name,
                    c.detail + (f"\n{st.icon('arrow')} {c.hint}" if c.hint else ""),
                )
                for c in checks
            ]
            st.console.print(make_table(st, ("Status", "Check", "Details"), rows))
            for line in fixed:
                st.console.print(f"{st.icon('ok')} fixed: {line}", markup=False)
            st.console.print(
                f"{counts[OK]} ok, {counts[WARN]} warning(s), {counts[FAIL]} failure(s)"
            )

        if counts[FAIL]:
            names = ", ".join(c.name for c in checks if c.status == FAIL)
            error = CliError(
                "CHECKS_FAILED", f"Failed checks: {names}.", hint="Follow the hints above."
            )
            return Outcome(data=data, human=human, exit_code=Exit.FAILED, error=error)
        return Outcome(data=data, human=human)
