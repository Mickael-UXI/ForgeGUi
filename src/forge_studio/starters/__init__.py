"""Ready games to start from.

Each one is a folder that Rojo syncs into Roblox Studio, with a place file that Studio also opens
with a double click. It holds the map, saving, a shop, remotes that are checked and screens made
for phones. The Luau of a game is under ``luau/`` and the kits that it shares with the skills are
read from the skill pack, so that there is one copy of each.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from forge_studio.errors import ValidationFailed
from forge_studio.maps import THEMES, Plan, Wish, plan_map
from forge_studio.maps import roblox as map_roblox
from forge_studio.roblox import rojo
from forge_studio.roblox.tree import Node, Property, Value, script, to_xml
from forge_studio.security.paths import atomic_write_bytes, sanitize_filename

HERE = Path(__file__).parent
KITS = HERE.parent / "skillpack"
KINDS = ("tycoon", "obby")
LANGUAGES = ("pt", "en")
DEFAULT_NAMES = {
    "tycoon": {"pt": "Minha Fábrica", "en": "My Factory"},
    "obby": {"pt": "Meu Obby", "en": "My Obby"},
}
NAME_LENGTH = 28  # as much as a map writes on its title
SHARED_KITS = {
    "src/server/Saves.luau": "forge-roblox-saves/assets/luau/server/Saves.luau",
    "src/server/Guard.luau": "forge-roblox-remotes/assets/luau/server/Guard.luau",
    "src/shared/Economy.luau": "forge-game-economy/assets/luau/shared/Economy.luau",
}


@dataclass(frozen=True)
class Starter:
    kind: str
    name: str
    theme: str
    language: str
    files: dict[str, str]  # by their path in the folder, with forward slashes

    @property
    def stem(self) -> str:
        """The name as a folder and a file may have it."""
        return _stem(self.name)

    @property
    def place(self) -> str:
        return f"{self.stem}.rbxlx"


def build(
    kind: str, *, theme: str = "candy", title: str = "", language: str = "pt", seed: int = 1
) -> Starter:
    """Everything of a new game as texts. Nothing is written."""
    for value, allowed, what in (
        (kind, KINDS, "kind of game"),
        (theme, THEMES, "theme"),
        (language, LANGUAGES, "language"),
    ):
        if value not in allowed:
            raise ValidationFailed(
                f"There is no {what} {value!r}.", hint=f"Choose one of: {', '.join(allowed)}."
            )
    name = " ".join(title.split())[:NAME_LENGTH].strip() or DEFAULT_NAMES[kind][language]
    plan = plan_map(Wish(game=kind, theme=theme, title=name, language=language, seed=seed))
    files = _code(kind, language)
    files.update(_map_files(plan))
    light = map_roblox.light(plan.light)
    files[rojo.PROJECT] = _project(name, light)
    where = rojo.mounts(files[rojo.PROJECT])
    files[f"{_stem(name)}.rbxlx"] = _place(plan, rojo.scripts(files, where))
    readme = (HERE / "readme" / f"{kind}.{language}.md").read_text(encoding="utf-8")
    files["README.md"] = readme.format(name=name, place=f"{_stem(name)}.rbxlx")
    recipe = {"kind": kind, "theme": theme, "language": language, "title": name, "seed": seed}
    files["forge-starter.json"] = json.dumps(recipe, ensure_ascii=False, indent=2) + "\n"
    return Starter(kind, name, theme, language, files)


def write(starter: Starter, parent: Path) -> Path:
    """Writes the game into a new folder inside ``parent``. Nothing that is there is replaced."""
    parent.mkdir(parents=True, exist_ok=True)
    folder, number = parent / starter.stem, 1
    while True:
        try:
            folder.mkdir()  # making it takes the name, even against another call
            break
        except FileExistsError:
            number += 1
            folder = parent / f"{starter.stem}-{number}"
    for relative, text in starter.files.items():
        target = folder / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(target, text.encode("utf-8"))
    return folder


def _stem(name: str) -> str:
    return sanitize_filename(name, fallback="jogo")


def _code(kind: str, language: str) -> dict[str, str]:
    files = {
        target: (KITS / source).read_text(encoding="utf-8")
        for target, source in SHARED_KITS.items()
    }
    for folder in ("common", kind):
        for path in sorted((HERE / "luau" / folder).rglob("*.luau")):
            name = path.name
            if name.startswith("Texts."):
                if name != f"Texts.{language}.luau":
                    continue
                name = "Texts.luau"
            files[f"src/{path.parent.name}/{name}"] = path.read_text(encoding="utf-8")
    return files


def _map_files(plan: Plan) -> dict[str, str]:
    files = {"map/Map.rbxmx": to_xml([map_roblox.model(plan, "Map")])}
    for effect in map_roblox.light(plan.light).children:
        files[f"map/{effect.name}.rbxmx"] = to_xml([effect])
    return files


def _plain(value: Property) -> Any:
    """A property as the project file of Rojo writes it."""
    if not isinstance(value, Value):
        return value
    if value.kind == "Color3":
        return [round(part / 255, 6) for part in value.parts]
    if value.kind == "Enum":
        return value.parts[1]
    raise ValueError(f"a project file cannot hold a {value.kind}")


def _project(name: str, light: Node) -> str:
    lighting: dict[str, Any] = {"$properties": {k: _plain(v) for k, v in light.props.items()}}
    for effect in light.children:
        lighting[effect.name] = {"$path": f"map/{effect.name}.rbxmx"}
    tree = {
        "$className": "DataModel",
        "Workspace": {
            "$properties": {"StreamingEnabled": False},
            "Map": {"$path": "map/Map.rbxmx"},
        },
        "Lighting": lighting,
        "ReplicatedStorage": {"Shared": {"$path": "src/shared"}},
        "ServerScriptService": {"Server": {"$path": "src/server"}},
        "StarterPlayer": {"StarterPlayerScripts": {"Client": {"$path": "src/client"}}},
    }
    return json.dumps({"name": name, "tree": tree}, ensure_ascii=False, indent=2) + "\n"


def _place(plan: Plan, scripts: list[rojo.Script]) -> str:
    """The whole game in one file, with each script where Rojo would put it."""
    workspace, lighting = map_roblox.place(plan, "Map")
    workspace.props["StreamingEnabled"] = False
    starter = Node("StarterPlayer", "StarterPlayer").add(
        Node("StarterPlayerScripts", "StarterPlayerScripts")
    )
    services = [
        workspace,
        lighting,
        Node("ReplicatedStorage", "ReplicatedStorage"),
        Node("ServerScriptService", "ServerScriptService"),
        starter,
    ]
    for one in scripts:
        top, *middle, name = one.path.split("/")
        parent = next(service for service in services if service.name == top).at("/".join(middle))
        parent.add(script(one.kind, name, one.source))
    return to_xml(services)
