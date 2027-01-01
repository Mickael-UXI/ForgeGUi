"""Ready games: what is written, and that it plays in the stand-in for Roblox (tests/luau/play.luau)."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from xml.etree import ElementTree

import pytest

from forge_studio import starters
from forge_studio.context import AppContext
from forge_studio.errors import ValidationFailed
from forge_studio.roblox import rojo
from tests.conftest import make_settings
from tests.helpers import call

ROOT = Path(__file__).parents[2]
PACK = ROOT / "src/forge_studio/skillpack"
LUAU = sorted((ROOT / "src/forge_studio/starters/luau").rglob("*.luau"))


def _in_place(xml: str) -> dict[str, tuple[str, str]]:
    """Each script of a place file: its path in the game, its class and its source."""
    found: dict[str, tuple[str, str]] = {}

    def look(item: ElementTree.Element, path: str) -> None:
        properties = item.find("Properties")
        assert properties is not None
        name = properties.findtext("string[@name='Name']") or ""
        here = f"{path}/{name}".strip("/")
        source = properties.findtext("ProtectedString[@name='Source']")
        if source is not None:
            found[here] = (item.get("class", ""), source)
        for child in item.findall("Item"):
            look(child, here)

    for service in ElementTree.fromstring(xml).findall("Item"):
        look(service, "")
    return found


@pytest.mark.parametrize("kind", starters.KINDS)
def test_a_starter_is_a_rojo_project_and_a_place(kind: str) -> None:
    game = starters.build(kind, theme="candy", title="Doce Dia")
    assert game.name == "Doce Dia"
    for needed in (rojo.PROJECT, "README.md", "map/Map.rbxmx", "src/server/Main.server.luau",
                   "src/client/Main.client.luau", "src/shared/Config.luau", "Doce_Dia.rbxlx"):  # fmt: skip
        assert needed in game.files, needed
    where = rojo.mounts(game.files[rojo.PROJECT])
    assert where == {
        "src/shared": "ReplicatedStorage/Shared",
        "src/server": "ServerScriptService/Server",
        "src/client": "StarterPlayer/StarterPlayerScripts/Client",
        "map/Map.rbxmx": "Workspace/Map",
        **{f: p for f, p in where.items() if f.startswith("map/") and f != "map/Map.rbxmx"},
    }
    scripts = rojo.scripts(game.files, where)
    assert len(scripts) > 8
    place = _in_place(game.files["Doce_Dia.rbxlx"])
    assert {s.path: (s.kind, s.source) for s in scripts} == place
    json.loads(game.files[rojo.PROJECT])


@pytest.mark.parametrize(
    ("kind", "pt", "en"), [("tycoon", "Loja", "Shop"), ("obby", "Trilhas", "Trails")]
)
def test_the_words_of_the_game_follow_the_language(kind: str, pt: str, en: str) -> None:
    portuguese = starters.build(kind, theme="snow", language="pt")
    english = starters.build(kind, theme="snow", language="en")
    assert pt in portuguese.files["src/shared/Texts.luau"]
    assert en in english.files["src/shared/Texts.luau"]
    assert portuguese.name and english.name


def test_unknown_kinds_and_themes_are_refused() -> None:
    with pytest.raises(ValidationFailed):
        starters.build("racing", theme="candy")
    with pytest.raises(ValidationFailed):
        starters.build("tycoon", theme="pizza")


@pytest.mark.parametrize("kind", starters.KINDS)
def test_the_kits_are_the_ones_of_the_skills(kind: str) -> None:
    files = starters.build(kind, theme="candy").files
    for written, kit in (
        ("src/server/Saves.luau", "forge-roblox-saves/assets/luau/server/Saves.luau"),
        ("src/server/Guard.luau", "forge-roblox-remotes/assets/luau/server/Guard.luau"),
        ("src/shared/Economy.luau", "forge-game-economy/assets/luau/shared/Economy.luau"),
    ):
        assert files[written] == (PACK / kit).read_text("utf-8"), written


def test_writing_never_replaces_a_game(tmp_path: Path) -> None:
    game = starters.build("tycoon", theme="candy", title="Fabrica")
    first = starters.write(game, tmp_path)
    (first / "README.md").write_text("mine", encoding="utf-8")
    second = starters.write(game, tmp_path)
    assert first.name == "Fabrica" and second.name == "Fabrica-2"
    assert (first / "README.md").read_text("utf-8") == "mine"
    assert (second / "src/server/Main.server.luau").is_file()


@pytest.mark.parametrize(
    "path", LUAU, ids=lambda p: f"{p.parent.parent.name}/{p.parent.name}/{p.name}"
)
def test_the_code_of_the_starters_keeps_its_rules(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    code = re.sub(
        r"--.*", "", re.sub(r'"[^"\n]*"', '""', re.sub(r"--\[\[.*?\]\]", "", text, flags=re.S))
    )
    assert text.startswith("--!strict\n") and text.endswith("\n")
    assert not re.search(r"(?<![\w.:])(wait|spawn|delay)\(", code), "the library task is used"
    assert not re.search(r"\b(_G|loadstring|getfenv|setfenv)\b", code)
    assert "TODO" not in text and not re.search(r"rbxassetid://\d", text)
    assert ":SetAsync(" not in code
    assert max(map(len, text.splitlines())) <= 130


@pytest.mark.parametrize("kind", starters.KINDS)
def test_the_game_plays_in_the_simulation(kind: str, tmp_path: Path) -> None:
    lune = os.environ.get("FORGE_TEST_LUNE")
    if not lune:
        pytest.skip("set FORGE_TEST_LUNE to the lune program to play the games in tests/luau")
    folder = starters.write(starters.build(kind, theme="candy", title="Teste"), tmp_path)
    done = subprocess.run(
        [lune, "run", f"tests/luau/play_{kind}.luau", str(folder)],
        check=False,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=600,
    )
    assert done.returncode == 0, done.stdout[-6000:] + done.stderr[-3000:]


@pytest.fixture
async def app(forge_home: Path) -> AppContext:
    return AppContext(make_settings(forge_home))


async def test_the_tool_writes_a_game_into_the_project_and_never_over_another(
    app: AppContext,
) -> None:
    made = await call(
        app, "forge_create_game_starter", game="tycoon", theme="snow", title="Gelo Rico"
    )
    assert made.ok, made.summary
    folder, place = Path(made.data.folder), Path(made.data.place_file)
    assert folder.name == "Gelo_Rico" and folder.parent.name == "games"
    assert app.settings.resolved_home in folder.parents
    assert place == folder / "Gelo_Rico.rbxlx" and place.stat().st_size > 100_000
    assert (folder / "src/server/Main.server.luau").is_file()
    assert made.data.files == len([f for f in folder.rglob("*") if f.is_file()])
    assert "Gelo_Rico.rbxlx" in made.summary
    assert made.artifacts[0].path == str(place)
    again = await call(
        app, "forge_create_game_starter", game="tycoon", theme="snow", title="Gelo Rico"
    )
    assert Path(again.data.folder).name == "Gelo_Rico-2"
    assert app.backend.info().running is False, "writing a game needs no Blender"


async def test_a_title_cannot_leave_the_projects_folder(app: AppContext) -> None:
    made = await call(app, "forge_create_game_starter", game="tycoon", title="../../Fora")
    assert made.ok, made.summary
    folder = Path(made.data.folder)
    assert folder.parent.name == "games" and app.settings.resolved_home in folder.parents
