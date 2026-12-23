"""The shipped skills follow the format's limits and only name tools that exist."""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

from forge_studio.errors import StudioError  # noqa: E402
from forge_studio.studio.skills import SkillShelf  # noqa: E402
from forge_studio.tools.registry import discover_tools  # noqa: E402
from tests.helpers import run_of  # noqa: E402

PACK = Path(__file__).parents[2] / "src/forge_studio/skillpack"
# Written elsewhere, kept in their author's own form.
GIVEN = {
    "forgegui-mega-studio": "models",
    "roblox-trailer-studio": "scenes",
    "animar-roblox-r6": "animation",
    "roblox-animacao-pro": "animation",
    "roblox-gui-pro": "2d",
    "roblox-modelagem-pro": "models",
    "roblox-vfx-pro": "2d",
}
SKILLS = sorted(p for p in PACK.glob("*/SKILL.md") if p.parent.name not in GIVEN)
ALLOWED = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}


@pytest.mark.parametrize("path", SKILLS, ids=lambda p: p.parent.name)
def test_a_skill_is_well_formed(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), "the header only counts from the first line"
    head, body = text[4:].split("\n---\n", 1)
    facts = yaml.safe_load(head)
    assert set(facts) <= ALLOWED
    assert facts["name"] == path.parent.name and re.fullmatch(r"[a-z0-9-]{1,64}", facts["name"])
    assert 80 < len(facts["description"]) <= 1024
    assert "Use when" in facts["description"] and "Do not use" in facts["description"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", facts["metadata"]["version"])
    assert facts["metadata"]["area"]
    assert len(text.splitlines()) < 500
    for part in ("## Procedure", "## Done means", "## Do not", "## Examples", "## Changes"):
        assert part in body, part
    assert len(re.findall(r"^\*\*.+?\*\*", body.split("## Examples")[1], re.M)) >= 3


@pytest.mark.parametrize("path", SKILLS, ids=lambda p: p.parent.name)
def test_a_skill_names_only_tools_that_exist(path: Path) -> None:
    named = set(re.findall(r"`(forge_[a-z0-9_]+)`", path.read_text(encoding="utf-8")))
    assert named, "a skill that names no tool does not help"
    assert not named - {t.name for t in discover_tools()}


@pytest.mark.parametrize("path", SKILLS, ids=lambda p: p.parent.name)
def test_the_run_of_a_skill_has_valid_arguments(path: Path) -> None:
    """tests/blender/test_skill_runs.py runs them; here only the names and values are checked."""
    tools = {t.name: t for t in discover_tools()}
    for step in run_of(path):
        tools[step["tool"]].input_model.model_validate(step["arguments"])


@pytest.mark.parametrize("name", GIVEN)
def test_a_given_skill_is_complete(name: str) -> None:
    shelf = SkillShelf(PACK / "nowhere", lambda: [])
    skill = next(s for s in shelf.all() if s.name == name)
    assert skill.area == GIVEN[name]
    named = set(re.findall(r"`((?:references|scripts|assets)/[^`*]+\.\w+)`", skill.body))
    assert named and named <= set(skill.files)
    for file in skill.files:  # nothing is cut off, and an agent can read all texts
        assert file.endswith((".jpg", ".png", ".ttf", ".fbx", ".rbxm")) or skill.read(file)
    texts = [skill.body, *(skill.read(f) for f in skill.files if f.endswith(".md"))]
    tools = set(re.findall(r"`(forge_[a-z0-9_]+)`", "\n".join(texts)))
    assert not tools - {t.name for t in discover_tools()}


def test_every_shipped_skill_can_be_used() -> None:
    shelf = SkillShelf(PACK / "nowhere", lambda: [])
    assert {s.name for s in shelf.all()} == {p.parent.name for p in PACK.glob("*/SKILL.md")}


def test_every_tool_that_makes_something_is_taught() -> None:
    taught = set(re.findall(r"forge_[a-z0-9_]+", "".join(p.read_text("utf-8") for p in SKILLS)))
    makers = {
        t.name
        for t in discover_tools()
        if re.match(r"forge_(create|build|compose|edit|render)_", t.name)
    }
    assert not makers - taught


def pack(**files: str) -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as file:
        for name, text in files.items():
            file.writestr(name, text)
    return data.getvalue()


HEAD = "---\nname: my-dance\ndescription: Dances.\n---\n\nDance.\n"


def test_a_skill_file_is_installed_replaced_and_removed(tmp_path: Path) -> None:
    shelf = SkillShelf(tmp_path, lambda: [])
    shelf.install(pack(**{"my-dance/SKILL.md": HEAD, "my-dance/references/steps.md": "one two"}))
    mine = next(s for s in shelf.all() if s.name == "my-dance")
    assert mine.own and mine.read("references/steps.md") == "one two"
    with pytest.raises(StudioError, match="no file"):
        mine.read("../../secret")
    shelf.install(pack(**{"SKILL.md": HEAD}))
    assert next(s for s in shelf.all() if s.name == "my-dance").files == {}
    shelf.remove("my-dance")
    assert not (tmp_path / "my-dance").exists()


@pytest.mark.parametrize("name", ["../x.md", "a/../../x.md", "/etc/x", "a\\..\\x", "~/x"])
def test_a_skill_file_cannot_write_elsewhere(tmp_path: Path, name: str) -> None:
    with pytest.raises(StudioError, match="not allowed"):
        SkillShelf(tmp_path / "own", lambda: []).install(pack(**{"SKILL.md": HEAD, name: "x"}))
    assert not (tmp_path / "own").exists()


def test_other_files_are_refused(tmp_path: Path) -> None:
    shelf = SkillShelf(tmp_path, lambda: [])
    for data in (b"hello", pack(**{"README.md": "x"}), pack(**{"SKILL.md": "no header"})):
        with pytest.raises(StudioError):
            shelf.install(data)
