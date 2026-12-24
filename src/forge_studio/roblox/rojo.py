"""Where files belong in a game, by the rules of Rojo (https://rojo.space/docs/v7/sync-details/).

Only what scripts need: ``$path`` entries of ``default.project.json`` and the names of files.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

from forge_studio.errors import ValidationFailed

PROJECT = "default.project.json"
_FILE = re.compile(r"(?P<name>.+?)(?P<kind>\.server|\.client)?\.luau?$")
_KINDS = {".server": "Script", ".client": "LocalScript", None: "ModuleScript"}


@dataclass(frozen=True)
class Script:
    path: str  # in the game, such as "ReplicatedStorage/Shared/Config"
    kind: str
    source: str

    def as_json(self) -> dict[str, str]:
        return {"path": self.path, "class": self.kind, "source": self.source}


def kind_of(file: str) -> tuple[str, str] | None:
    """The class of a script file and the name of its instance."""
    found = _FILE.fullmatch(PurePosixPath(file).name)
    return (_KINDS[found["kind"]], found["name"]) if found else None


def mounts(project: str) -> dict[str, str]:
    """Which folder of the disk is which place in the game."""
    try:
        tree = json.loads(project)["tree"]
    except (ValueError, KeyError, TypeError) as exc:
        raise ValidationFailed(f"{PROJECT} cannot be read.", hint="It is the project file of Rojo.") from exc  # fmt: skip
    found: dict[str, str] = {}

    def look(node: Any, place: str, depth: int = 0) -> None:
        if not isinstance(node, dict) or depth > 20:
            return
        path = node.get("$path")
        if isinstance(path, str) and place:
            found[str(PurePosixPath(path))] = place
        for name, below in node.items():
            if not name.startswith("$"):
                look(below, f"{place}/{name}".strip("/"), depth + 1)

    look(tree, "")
    return found


def place_of(file: str, where: Mapping[str, str]) -> tuple[str, str] | None:
    """The path and the class that a file has in the game, or None when it is no part of it."""
    kind = kind_of(file)
    path = PurePosixPath(file)
    here = next((p for p in (path, *path.parents) if str(p) in where), None)
    if kind is None or here is None:
        return None
    place = where[str(here)]
    if here == path:  # the file itself is mounted under a name
        return place, kind[0]
    between = path.relative_to(here).parts[:-1]
    names = [place, *between, *([] if kind[1] == "init" else [kind[1]])]
    return "/".join(names), kind[0]


def scripts(files: Mapping[str, str], where: Mapping[str, str]) -> list[Script]:
    """Every script of a folder with its place, those above before those below."""
    found = [
        Script(place[0], place[1], text)
        for name, text in files.items()
        if (place := place_of(name, where)) is not None
    ]
    return sorted(found, key=lambda s: (s.path.count("/"), s.path))
