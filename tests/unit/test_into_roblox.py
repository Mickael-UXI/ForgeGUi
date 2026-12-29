"""Where scripts belong in a game, and the small helpers between the app and the open game."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from forge_studio.errors import ValidationFailed
from forge_studio.roblox import rojo, studio_plugin
from forge_studio.studio.game import MOST_LINES, Thing, lines_of, nested

PROJECT = json.dumps({
    "name": "Pets",
    "tree": {
        "$className": "DataModel",
        "ReplicatedStorage": {"Shared": {"$path": "src/shared"}},
        "ServerScriptService": {"Server": {"$path": "./src/server/"}},
        "StarterPlayer": {
            "StarterPlayerScripts": {"$className": "StarterPlayerScripts", "Client": {"$path": "src/client"}}
        },
        "ServerStorage": {"Prices": {"$path": "data/prices.luau"}},
    },
})  # fmt: skip


@pytest.mark.parametrize(
    ("file", "place"),
    [
        ("src/shared/Types.luau", ("ReplicatedStorage/Shared/Types", "ModuleScript")),
        ("src/shared/Config/Eggs.lua", ("ReplicatedStorage/Shared/Config/Eggs", "ModuleScript")),
        ("src/shared/Config/init.luau", ("ReplicatedStorage/Shared/Config", "ModuleScript")),
        ("src/server/Main.server.luau", ("ServerScriptService/Server/Main", "Script")),
        ("src/server/init.server.lua", ("ServerScriptService/Server", "Script")),
        ("src/client/Main.client.luau",
         ("StarterPlayer/StarterPlayerScripts/Client/Main", "LocalScript")),
        ("src/shared/a.b.luau", ("ReplicatedStorage/Shared/a.b", "ModuleScript")),
        ("data/prices.luau", ("ServerStorage/Prices", "ModuleScript")),
        ("data/other.luau", None),
        ("src/shared/readme.md", None),
        ("tests/run.luau", None),
    ],
)  # fmt: skip
def test_a_file_belongs_where_the_project_says(file: str, place: tuple[str, str] | None) -> None:
    assert rojo.place_of(file, rojo.mounts(PROJECT)) == place


def test_folders_come_before_what_is_in_them() -> None:
    files = {
        "src/shared/Config/Eggs.luau": "eggs",
        "src/shared/Config/init.luau": "config",
        "src/shared/notes.txt": "not a script",
    }
    found = rojo.scripts(files, rojo.mounts(PROJECT))
    assert [(s.path, s.source) for s in found] == [
        ("ReplicatedStorage/Shared/Config", "config"),
        ("ReplicatedStorage/Shared/Config/Eggs", "eggs"),
    ]


def test_the_whole_folder_may_be_one_place() -> None:
    where = rojo.mounts('{"tree": {"ReplicatedStorage": {"Lib": {"$path": "."}}}}')
    assert rojo.place_of("deep/One.luau", where) == (
        "ReplicatedStorage/Lib/deep/One",
        "ModuleScript",
    )


@pytest.mark.parametrize("text", ["", "[]", "{}", '{"tree": ', "null"])
def test_a_damaged_project_is_named(text: str) -> None:
    with pytest.raises(ValidationFailed, match=r"default\.project\.json"):
        rojo.mounts(text)


def test_things_go_inside_of_each_other() -> None:
    things = [
        Thing(kind="Folder", name="Shop"),
        Thing(kind="Part", name="Stand", inside="Shop"),
        Thing(kind="PointLight", name="Glow", inside="Stand"),
        Thing(kind="Part", name="Sign"),
    ]
    shop, sign = nested(things)
    assert (shop["name"], sign["name"], sign["children"]) == ("Shop", "Sign", [])
    assert shop["children"][0]["children"][0]["name"] == "Glow"
    with pytest.raises(ValidationFailed, match="does not come before it"):
        nested([Thing(kind="Part", name="Stand", inside="Shop")])


def test_a_big_game_is_told_in_few_lines() -> None:
    told = {"name": "Shop", "class": "Folder", "more": 3,
            "children": [{"name": "Stand", "class": "Part"}, "damaged"]}  # fmt: skip
    assert lines_of(told) == ["Shop (Folder)", "  Stand (Part)", "  … 3 more"]
    many = [{"name": f"P{n}", "class": "Part"} for n in range(5000)]
    assert len(lines_of({"name": "Map", "class": "Model", "children": many})) == MOST_LINES + 1


@pytest.mark.parametrize(
    ("system", "folder"),
    [("win32", "Local/Roblox/Plugins"), ("darwin", "Documents/Roblox/Plugins"), ("linux", None)],
)
def test_where_studio_looks_for_plugins(
    system: str, folder: str | None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.platform", system)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "Local"))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert studio_plugin.plugins_folder() == (tmp_path / folder if folder else None)
    monkeypatch.delenv("LOCALAPPDATA")
    if system == "win32":
        assert studio_plugin.plugins_folder() is None


def test_the_plugin_brings_all_of_its_parts(tmp_path: Path) -> None:
    path = studio_plugin.install(tmp_path / "Plugins", "secret", [38917])
    text = path.read_text(encoding="utf-8")
    for part in ("Config", "Build", "Jobs", "Link", "Panel", "Texts", "Tree", "Values"):
        assert f">{part}<" in text
    assert studio_plugin.installed(path.parent, "secret", [38917]) == "yes"
    assert studio_plugin.installed(path.parent, "another", [38917]) == "old"
    assert studio_plugin.installed(tmp_path, "secret", [38917]) == "no"
