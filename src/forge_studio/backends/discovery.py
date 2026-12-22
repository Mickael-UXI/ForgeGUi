"""Find Blender (binary or bpy module) and decide how the worker will be launched.

Search order for a Blender executable: ``FORGE_BLENDER_PATH`` -> ``PATH`` -> standard install
locations per platform. If none is found, an interpreter that can import ``bpy`` is used.
"""

from __future__ import annotations

import glob
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from forge_studio.config import MIN_TESTED_BLENDER, ForgeSettings
from forge_studio.errors import BlenderNotFound, ConfigError
from forge_studio.outside import outside_program

_VERSION_RE = re.compile(r"Blender\s+(\d+)\.(\d+)(?:\.(\d+))?")


@dataclass(frozen=True)
class LaunchSpec:
    """How to start the worker. ``argv`` is a fixed list; nothing is ever run through a shell."""

    mode: str  # "blender_binary" | "bpy_module"
    executable: Path
    argv: list[str]
    source: str  # where the executable came from, for diagnostics
    version: tuple[int, int, int] | None = None
    notes: list[str] = field(default_factory=list)


def worker_script() -> Path:
    """Locate ``forge_worker.py`` inside the installed ``blender_runtime`` package."""
    spec = importlib.util.find_spec("blender_runtime")
    if spec is None or not spec.submodule_search_locations:
        raise ConfigError("The blender_runtime package is missing from this installation.")
    script = Path(next(iter(spec.submodule_search_locations))) / "forge_worker.py"
    if not script.is_file():
        raise ConfigError(f"Worker script not found at {script}.")
    return script


def standard_locations(
    platform: str | None = None, env: Mapping[str, str] | None = None
) -> list[str]:
    """Glob patterns for common Blender installs. Pure function so it is testable per OS."""
    plat = platform or sys.platform
    env = os.environ if env is None else env
    home = env.get("HOME") or env.get("USERPROFILE") or str(Path.home())
    if plat.startswith("win"):
        roots = [
            env.get("ProgramFiles", r"C:\Program Files"),
            env.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        ]
        patterns = [rf"{r}\Blender Foundation\Blender*\blender.exe" for r in roots]
        patterns += [rf"{r}\Steam\steamapps\common\Blender\blender.exe" for r in roots]
        patterns.append(rf"{home}\AppData\Local\Programs\Blender Foundation\Blender*\blender.exe")
        return patterns
    if plat == "darwin":
        return [
            "/Applications/Blender.app/Contents/MacOS/Blender",
            "/Applications/Blender*.app/Contents/MacOS/Blender",
            f"{home}/Applications/Blender.app/Contents/MacOS/Blender",
            f"{home}/Library/Application Support/Steam/steamapps/common/Blender/Blender.app/Contents/MacOS/Blender",
        ]
    return [
        "/usr/bin/blender",
        "/usr/local/bin/blender",
        "/opt/blender*/blender",
        "/opt/Blender*/blender",
        "/snap/bin/blender",
        "/var/lib/flatpak/exports/bin/org.blender.Blender",
        f"{home}/blender*/blender",
        f"{home}/Blender*/blender",
        f"{home}/.local/share/flatpak/exports/bin/org.blender.Blender",
        f"{home}/.steam/steam/steamapps/common/Blender/blender",
    ]


def parse_version(output: str) -> tuple[int, int, int] | None:
    match = _VERSION_RE.search(output)
    if not match:
        return None
    major, minor, patch = match.group(1), match.group(2), match.group(3) or "0"
    return int(major), int(minor), int(patch)


def probe_version(executable: Path, timeout_s: float = 30.0) -> tuple[int, int, int] | None:
    """Run ``blender --version`` (fixed argv, no shell) and parse the result."""
    try:
        with outside_program():
            completed = subprocess.run(  # noqa: S603 - fixed argv, executable chosen by the operator
                [str(executable), "--version"],
                capture_output=True,
                text=True,
                timeout=timeout_s,
                check=False,
                stdin=subprocess.DEVNULL,
            )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return parse_version(completed.stdout + completed.stderr)


def find_blender_executable(
    settings: ForgeSettings, env: Mapping[str, str] | None = None
) -> tuple[Path, str] | None:
    """Return ``(path, source)`` of a Blender executable, or ``None``."""
    if settings.blender.path is not None:
        path = settings.blender.path.expanduser()
        if not path.is_file():
            raise ConfigError(
                f"FORGE_BLENDER_PATH / [blender].path does not point to a file: {path}",
                hint="Point it at the Blender executable itself (blender, blender.exe or Blender.app/Contents/MacOS/Blender).",
            )
        return path.resolve(), "FORGE_BLENDER_PATH"
    on_path = shutil.which("blender")
    if on_path:
        return Path(on_path).resolve(), "PATH"
    for pattern in standard_locations(env=env):
        matches = sorted(glob.glob(pattern), reverse=True)  # newest-looking folder first
        for match in matches:
            if os.path.isfile(match):
                return Path(match).resolve(), "standard location"
    return None


def bpy_interpreter(settings: ForgeSettings) -> tuple[Path, str] | None:
    """An interpreter that has the ``bpy`` module: configured one, or the current one."""
    if settings.blender.bpy_python is not None:
        py = settings.blender.bpy_python.expanduser()
        if not py.is_file():
            raise ConfigError(f"[blender].bpy_python does not exist: {py}")
        return py, "FORGE_BPY_PYTHON"
    if importlib.util.find_spec("bpy") is not None:
        return Path(sys.executable), "current interpreter (bpy extra)"
    return None


def resolve_launch(settings: ForgeSettings, *, probe: bool = True) -> LaunchSpec:
    """Decide how to launch the worker. Raises :class:`BlenderNotFound` with install help."""
    script = worker_script()
    prefix = list(settings.worker.launch_prefix)

    mode = settings.blender.mode
    found = find_blender_executable(settings) if mode != "bpy" else None
    if found is not None:
        exe, source = found
        version = probe_version(exe) if probe else None
        notes = []
        if version is not None and version[:2] < MIN_TESTED_BLENDER:
            notes.append(
                f"Blender {'.'.join(map(str, version))} is older than the tested range "
                f"({MIN_TESTED_BLENDER[0]}.{MIN_TESTED_BLENDER[1]}+); some formats (e.g. STL) may be unavailable."
            )
        argv = [
            *prefix, str(exe), "--background", "--factory-startup", "--disable-autoexec",
            "-noaudio", "--python-exit-code", "3", "--python", str(script),
        ]  # fmt: skip
        return LaunchSpec("blender_binary", exe, argv, source, version, notes)

    interp = bpy_interpreter(settings) if mode != "binary" else None
    if interp is not None:
        py, source = interp
        return LaunchSpec("bpy_module", py, [*prefix, str(py), str(script)], source, None, [])

    raise BlenderNotFound(
        "No Blender installation or bpy module was found"
        + ("" if mode == "auto" else f" (blender.mode is forced to '{mode}')")
        + ".",
        details={"searched": ["FORGE_BLENDER_PATH", "PATH", *standard_locations()[:4]]},
    )
