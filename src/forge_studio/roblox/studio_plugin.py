"""The plugin for Roblox Studio as one file, and where Studio looks for it.

The file holds a secret of its own, made on this computer, so that only this plugin is listened to.
"""

from __future__ import annotations

import hashlib
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from forge_studio.roblox.luau import quoted
from forge_studio.roblox.tree import Node, script, to_xml
from forge_studio.security.paths import atomic_write_text

SOURCES = Path(__file__).parent / "plugin"
FILE = "ForgeStudio.rbxmx"
MAIN = "Main.server.luau"


def _sources() -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(SOURCES.glob("*.luau"))}


def version() -> str:
    """Changes whenever the plugin's code does."""
    code = "\0".join(f"{name}\0{text}" for name, text in _sources().items())
    return hashlib.sha256(code.encode()).hexdigest()[:12]


def packed(token: str, ports: Sequence[int]) -> str:
    """The whole plugin as the text of a model file."""
    config = "\n".join([
        "--!strict",
        "-- Written by Forge Studio when it installs the plugin. Give this file to nobody.",
        "return {",
        f"\tVERSION = {quoted(version())},",
        f"\tTOKEN = {quoted(token)},",
        f"\tPORTS = {{ {', '.join(map(str, ports))} }},",
        "}",
        "",
    ])  # fmt: skip
    sources = _sources()
    main: Node = script("Script", "ForgeStudio", sources.pop(MAIN))
    main.add(script("ModuleScript", "Config", config))
    main.add(*(script("ModuleScript", n.removesuffix(".luau"), t) for n, t in sources.items()))
    return to_xml([main])


def plugins_folder() -> Path | None:
    """Where Roblox Studio keeps the plugins of this person. None: there is no Studio here."""
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA")
        return Path(local) / "Roblox" / "Plugins" if local else None
    if sys.platform == "darwin":
        return Path.home() / "Documents" / "Roblox" / "Plugins"
    return None


def install(folder: Path, token: str, ports: Sequence[int]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / FILE
    atomic_write_text(path, packed(token, ports), overwrite=True)
    return path


def installed(folder: Path, token: str, ports: Sequence[int]) -> str:
    """'no', 'old' (another version, or of another computer's app) or 'yes'."""
    try:
        text = (folder / FILE).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return "no"
    return "yes" if text == packed(token, ports) else "old"
