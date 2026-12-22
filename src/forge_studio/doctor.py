"""``doctor``: diagnose the installation. Every check is real (no canned "OK")."""

from __future__ import annotations

import importlib.metadata
import os
import platform
import shutil
import sqlite3
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from forge_studio import __version__
from forge_studio.backends.discovery import resolve_launch
from forge_studio.config import MIN_TESTED_BLENDER, LoadedConfig
from forge_studio.errors import BlenderNotFound, ForgeError

OK, WARN, FAIL = "ok", "warn", "fail"
MIN_PYTHON = (3, 11)
MIN_FREE_GB = 1.0


@dataclass
class Check:
    name: str
    status: str
    detail: str
    hint: str | None = None
    data: dict[str, object] = field(default_factory=dict)


def check_python() -> Check:
    version = sys.version_info[:3]
    text = ".".join(map(str, version))
    if version[:2] < MIN_PYTHON:
        return Check("python", FAIL, f"Python {text} is too old.", "Install Python 3.11 or newer.")
    return Check(
        "python", OK, f"Python {text} ({platform.python_implementation()}) on {platform.platform()}"
    )


def check_mcp_sdk() -> Check:
    try:
        version = importlib.metadata.version("mcp")
        from mcp.server.mcpserver import MCPServer  # noqa: F401  (import is the check)
    except (importlib.metadata.PackageNotFoundError, ImportError) as exc:
        return Check("mcp-sdk", FAIL, f"MCP SDK unusable: {exc}", "pip install 'mcp>=2.3,<3'")
    return Check("mcp-sdk", OK, f"mcp {version}")


def check_home(home: Path) -> Check:
    try:
        home.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=home, prefix=".doctor-", delete=True) as handle:
            handle.write(b"ok")
        free_gb = shutil.disk_usage(home).free / 1e9
    except OSError as exc:
        return Check(
            "forge-home",
            FAIL,
            f"{home} is not writable: {exc}",
            "Set FORGE_HOME to a writable folder.",
        )
    status = OK if free_gb >= MIN_FREE_GB else WARN
    hint = None if status == OK else "Less than 1 GB free: renders and exports may fail."
    return Check("forge-home", status, f"{home} is writable; {free_gb:.1f} GB free", hint)


def check_sqlite() -> Check:
    """Open a real temp database file: WAL is not available for ``:memory:`` databases."""
    try:
        with tempfile.TemporaryDirectory(prefix="forge-doctor-") as tmp:
            conn = sqlite3.connect(Path(tmp) / "probe.db")
            try:
                conn.execute("select json_extract('{\"a\":1}', '$.a')").fetchone()
                row = conn.execute("pragma journal_mode=wal").fetchone()
            finally:
                conn.close()
    except sqlite3.Error as exc:
        return Check(
            "sqlite", FAIL, f"SQLite problem: {exc}", "Use a Python build with SQLite JSON1."
        )
    mode = str(row[0]) if row else "unknown"
    status = OK if mode == "wal" else WARN
    hint = (
        None
        if status == OK
        else "WAL journaling is unavailable here; the database still works but is slower."
    )
    return Check(
        "sqlite", status, f"SQLite {sqlite3.sqlite_version}; JSON1 ok; journal mode {mode}", hint
    )


def check_blender(loaded: LoadedConfig) -> tuple[Check, bool]:
    """Discovery only; returns the check and whether a launch spec exists."""
    try:
        spec = resolve_launch(loaded.settings)
    except BlenderNotFound as exc:
        return Check(
            "blender", FAIL, exc.message, _install_hint(), {"searched": exc.details}
        ), False
    except ForgeError as exc:
        return Check("blender", FAIL, exc.message, exc.hint), False
    version = ".".join(map(str, spec.version)) if spec.version else "unknown (bpy module)"
    detail = f"{spec.mode}: {spec.executable} (found via {spec.source}); version {version}"
    status, hint = OK, None
    if spec.version and spec.version[:2] < MIN_TESTED_BLENDER:
        status, hint = (
            WARN,
            spec.notes[0] if spec.notes else "Blender is older than the tested range.",
        )
    return Check("blender", status, detail, hint, {"mode": spec.mode, "version": version}), True


def _install_hint() -> str:
    return (
        "Install Blender 4.2+ from blender.org and set FORGE_BLENDER_PATH, or `pip install "
        "'forge-studio-mcp[bpy]'` (Python 3.11/3.13) to use the bpy module."
    )


def check_render_display(loaded: LoadedConfig) -> Check:
    """Workbench/Eevee need OpenGL; Cycles CPU (the default) does not."""
    if not sys.platform.startswith("linux"):
        return Check(
            "opengl", OK, "Desktop OS: Workbench/Eevee previews should work if a GPU/driver exists."
        )
    if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
        return Check("opengl", OK, "A display is available for Workbench/Eevee previews.")
    prefix = loaded.settings.worker.launch_prefix
    if prefix:
        return Check("opengl", OK, f"Headless Linux with launch prefix {prefix}.")
    has_xvfb = shutil.which("xvfb-run") is not None
    hint = (
        'Set FORGE_WORKER_LAUNCH_PREFIX="xvfb-run -a" to enable Workbench/Eevee previews.'
        if has_xvfb
        else 'Install xvfb and libegl1, then set FORGE_WORKER_LAUNCH_PREFIX="xvfb-run -a" for Workbench/Eevee.'
    )
    return Check(
        "opengl", WARN, "No display: only the default Cycles (CPU) previews will work.", hint
    )


def check_config(loaded: LoadedConfig) -> Check:
    http = loaded.settings.http
    detail = "config layers: " + " -> ".join(loaded.sources)
    if http.token is None:
        return Check("config", OK, detail + "; HTTP token not set (fine for stdio and loopback)")
    return Check("config", OK, detail + "; HTTP token is set (value hidden)")


async def check_worker(loaded: LoadedConfig) -> Check:
    """Start the real worker, ping it and read the scene; then stop it."""
    from forge_studio.backends.headless import HeadlessBackend

    backend = HeadlessBackend(
        loaded.settings, allowed_roots=lambda: [str(loaded.settings.resolved_home)]
    )
    try:
        await backend.start()
        await backend.execute("scene.info", {})
        pong = await backend.ping()
        info = backend.info()
        return Check(
            "worker", OK,
            f"Worker started: Blender {info.blender_version_string}, {len(info.commands)} commands, ping ok",
            data={"ping": pong},
        )  # fmt: skip
    except ForgeError as exc:
        return Check(
            "worker",
            FAIL,
            f"Worker did not start: {exc.message}",
            exc.hint,
            {"code": exc.code, **exc.details},
        )
    finally:
        await backend.stop()


def summarize(checks: list[Check]) -> str:
    marks = {OK: "[ OK ]", WARN: "[WARN]", FAIL: "[FAIL]"}
    lines = [f"Forge Studio MCP {__version__} doctor", ""]
    for check in checks:
        lines.append(f"{marks[check.status]} {check.name}: {check.detail}")
        if check.hint:
            lines.append(f"         -> {check.hint}")
    failed = sum(c.status == FAIL for c in checks)
    warned = sum(c.status == WARN for c in checks)
    lines += ["", f"{len(checks) - failed - warned} ok, {warned} warning(s), {failed} failure(s)."]
    return "\n".join(lines)


def to_json(checks: list[Check]) -> list[dict[str, object]]:
    return [asdict(c) for c in checks]


async def run_doctor(loaded: LoadedConfig, *, start_worker: bool = True) -> list[Check]:
    checks = [
        check_python(),
        check_mcp_sdk(),
        check_home(loaded.settings.resolved_home),
        check_sqlite(),
        check_config(loaded),
    ]
    blender, found = check_blender(loaded)
    checks.append(blender)
    checks.append(check_render_display(loaded))
    if start_worker and found:
        checks.append(await check_worker(loaded))
    return checks
