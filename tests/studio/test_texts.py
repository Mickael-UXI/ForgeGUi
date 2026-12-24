"""The page's texts, without a browser."""

from __future__ import annotations

import ast
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from forge_studio.media.sounds import SOUNDS
from forge_studio.media.uikit import LOOKS, readability
from forge_studio.studio import server
from forge_studio.studio.desk import (
    ask_tool,
    attachment_tools,
    code_tools,
    skill_copy_tool,
    skill_tool,
    vault_tools,
)
from forge_studio.studio.providers import PROVIDERS

STUDIO = Path(__file__).parents[2] / "src/forge_studio/studio"
WEB = STUDIO / "web"
SCRIPTS = [p for p in (WEB / "js").rglob("*.js") if p.name != "pt.js"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_every_script_of_the_page_can_be_read(tmp_path: Path) -> None:
    for script in [*SCRIPTS, WEB / "js" / "pt.js"]:
        module = tmp_path / f"{script.stem}.mjs"  # without it node may take it for an older kind
        module.write_bytes(script.read_bytes())
        done = subprocess.run(
            ["node", "--check", str(module)], capture_output=True, text=True, check=False
        )
        assert done.returncode == 0, f"{script.name}: {done.stderr}"


def _portuguese() -> set[str]:
    text = (WEB / "js" / "pt.js").read_text(encoding="utf-8")
    found = re.findall(r'^\s+(?:"((?:[^"\\]|\\.)*)"|(\w+)):', text, re.M)
    return {(quoted or bare).replace('\\"', '"') for quoted, bare in found}


def test_every_text_of_the_page_has_a_translation() -> None:
    code = "".join(p.read_text(encoding="utf-8") for p in SCRIPTS)
    called = set(re.findall(r'\bt\("([^"]+)"', code))
    chosen = set(re.findall(r'\bt\([^()"]*\? "([^"]+)" : "([^"]+)"', code))
    assert len(called) > 300
    assert (called | {text for pair in chosen for text in pair}) - _portuguese() == set()


def test_every_word_of_a_tool_form_has_a_translation() -> None:
    words: set[str] = set()

    def read(part: object) -> None:
        if isinstance(part, dict):
            words.update((part.get("properties") or {}).keys())
            choices = part.get("enum")
            if isinstance(choices, list):
                words.update(c for c in choices if isinstance(c, str))
            for inner in part.values():
                read(inner)
        elif isinstance(part, list):
            for inner in part:
                read(inner)

    # The tools for the open folders are not in the server's list.
    titles = {
        t.title
        for t in [
            *attachment_tools(None, None, ""),
            *code_tools(None),
            *vault_tools(None),
            ask_tool(),
            skill_tool(None),
            skill_copy_tool(None, None),
        ]
    }  # type: ignore[arg-type]
    for tool in server.tools_in("full"):
        if tool.name != server.DISPATCHER:
            titles.add(tool.title)
            read(tool.input_model.model_json_schema())
    spoken = {w.replace("_", " ") for w in words}
    missing = {w for w in spoken - _portuguese() if len(w) > 2 and w not in SAME_WORDS}
    groups = {s.group for s in SOUNDS.values()} | {
        k.replace("_", " ") for k in readability(LOOKS["wood"])
    }
    assert groups - _portuguese() == set()
    assert missing == set()
    assert titles - _portuguese() == set()


# The names of formats and of programs are the same in both languages.
SAME_WORDS = {
    "catmull clark", "srgb", "opengl", "directx", "orm", "png", "exr", "tga", "engine", "clip",
    "glb", "fbx", "obj", "stl", "json", "markdown", "cycles cpu", "workbench", "eevee",
    "Bungee", "Cinzel", "Creepster", "Fredoka", "Inter", "LilitaOne", "PressStart2P", "RussoOne",
}  # fmt: skip


def test_the_words_about_providers_and_the_servers_messages_have_a_translation() -> None:
    known = _portuguese()
    assert {p.note for p in PROVIDERS.values() if p.note} - known == set()
    said = set()
    for path in STUDIO.rglob("*.py"):
        for call in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(call, ast.Call) and getattr(call.func, "id", "") in MESSAGES:
                values = [*call.args, *(k.value for k in call.keywords if k.arg == "hint")]
                said |= {
                    str(v.value)
                    for v in values
                    if isinstance(v, ast.Constant) and isinstance(v.value, str)
                }
    assert len(said) > 30
    assert said - known - {"Forge Studio could not start; see the log."} == set()


MESSAGES = {"StudioError", "NotFound"}


def test_what_the_roblox_parts_say_has_a_translation() -> None:
    """These errors reach the page from outside of the studio's own folder too."""
    said, kinds = set(), {*MESSAGES, "AccountError", "ValidationFailed", "_Busy", "LostAnswer"}
    parts = [
        *(STUDIO.parent / "roblox").glob("*.py"), STUDIO / "accounts/roblox.py", STUDIO / "uploads.py",
        STUDIO / "studio_link.py", STUDIO / "game.py", STUDIO / "bridge.py",
    ]  # fmt: skip
    for path in parts:
        for call in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(call, ast.Call) and getattr(call.func, "id", "") in kinds:
                values = [*call.args, *(k.value for k in call.keywords if k.arg == "hint")]
                said |= {v.value for v in values if isinstance(v, ast.Constant)}
            if isinstance(call, ast.Call) and getattr(call.func, "id", "") in (
                "_tool",
                "ToolDefinition",
            ):
                titles = [*call.args[1:2], *(k.value for k in call.keywords if k.arg == "title")]
                said |= {v.value for v in titles if isinstance(v, ast.Constant)}
    said = {s for s in said if isinstance(s, str)}
    assert len(said) > 40
    assert said - _portuguese() == set()


def test_every_shipped_skill_has_a_name_in_both_languages() -> None:
    code = (WEB / "js/areas/skills.js").read_text(encoding="utf-8")
    named = dict(re.findall(r'"([\w-]+)": "(Roblox: [^"]+)"', code))
    upper = {"uv": "UV", "qc": "QC", "pbr": "PBR", "ai": "AI", "lods": "LODs", "3d": "3D"}
    for path in (STUDIO.parent / "skillpack").glob("*/SKILL.md"):
        words = path.parent.name.removeprefix("forge-").split("-")
        said = " ".join(upper.get(w, w) for w in words)
        name = named.get(path.parent.name, said[0].upper() + said[1:])
        assert name in _portuguese(), name


def test_every_icon_that_is_used_is_drawn() -> None:
    code = "".join(p.read_text(encoding="utf-8") for p in SCRIPTS)
    drawn = set(re.findall(r'<symbol id="i-([\w-]+)"', (WEB / "index.html").read_text("utf-8")))
    assert set(re.findall(r'\bicon\("([\w-]+)"', code)) <= drawn


def test_the_page_loads_nothing_from_elsewhere() -> None:
    for name in ["index.html", "app.css", "areas.css", "callback.css"]:
        text = (WEB / name).read_text(encoding="utf-8").replace("http://www.w3.org/2000/svg", "")
        assert not re.search(r"(src|href)=.https?:|url\(.?https?:|@import", text), name
