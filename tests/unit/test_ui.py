"""Interface kits and screens: what is drawn, what is measured, and the code that comes out."""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
from itertools import product
from pathlib import Path
from typing import Any

import pytest
from PIL import Image
from pydantic import ValidationError

from forge_studio.context import AppContext
from forge_studio.errors import NotFound, ValidationFailed
from forge_studio.media import draw, icons, screen, screen_code, screens, uikit
from forge_studio.models.ui import CreateUiKitInput, CreateUiScreenInput
from forge_studio.services import ui_making
from tests.conftest import make_settings
from tests.helpers import call

STAND_IN = Path(__file__).parents[1] / "data" / "roblox_stand_in.luau"
STYLES = list(uikit.LOOKS)


def nothing(name: str) -> draw.Pixels:
    raise NotFound(name)


def designed(**about: Any) -> ui_making.Design:
    return ui_making.designed(CreateUiScreenInput(name="x", **about), nothing)


def rules(it: ui_making.Design) -> set[tuple[str, str]]:
    return {(f.part, f.rule) for f in it.findings}


# --- the kit ---


@pytest.mark.parametrize("style", STYLES)
def test_a_kit_can_be_read_and_stretched(style: str) -> None:
    look = uikit.LOOKS[style]
    assert min(uikit.readability(look).values()) >= 4.4
    parts = {p.name: p for p in uikit.parts(look, 2)}
    for role, state in product(
        ["primary", "secondary"], ["normal", "hover", "pressed", "disabled"]
    ):
        assert f"button_{role}_{state}" in parts
    for part in parts.values():
        high, wide = part.pixels.shape[:2]
        assert part.pixels.min() >= 0
        assert part.pixels.max() <= 1
        if part.slice:  # something has to be left in the middle to stretch
            left, top, right, bottom = part.slice
            assert left + right < wide
            assert top + bottom < high
    assert {f"icon_{name}" for name in icons.ICONS} <= set(parts)


def test_a_kit_takes_other_colours_and_writes_what_an_engine_needs() -> None:
    params = CreateUiKitInput(name="Forest", colors={"primary": "#7AC74F"}, scale=1)
    overview, info, files = ui_making.kit(params)
    assert Image.open(io.BytesIO(overview)).width > 600
    facts = json.loads(files["kit.json"])
    assert facts["colors"]["primary"] == "#7AC74F"
    assert info["parts"] == len(facts["parts"])
    button = facts["parts"]["button_primary_normal"]
    picture = Image.open(io.BytesIO(files[button["file"]]))
    assert list(picture.size) == button["size"]
    middle = picture.convert("RGB").getpixel((picture.width // 2, picture.height // 2))
    assert middle[1] > middle[0] > middle[2]  # green
    fonts = {name for name in files if name.endswith(".ttf")}
    assert fonts
    assert all(name.replace(".ttf", "-OFL.txt") in files for name in fonts)


# --- screens ---


@pytest.mark.parametrize("name", list(screens.TEMPLATES))
def test_a_template_has_nothing_wrong_anywhere(name: str) -> None:
    """On every device, in both languages and in every style."""
    for device, language, style in product(screen.DEVICES, ["en", "pt"], STYLES):
        params = CreateUiScreenInput(
            name="x", template=name, device=device, language=language, style=style
        )
        root, look, _ = ui_making.tree(params, nothing)
        wrong = [f for f in screen.check(root, look, device) if f.level == "wrong"]
        assert wrong == [], (device, language, style)


def test_mistakes_are_found_and_named() -> None:
    it = designed(
        parts=[
            {"id": "tiny", "kind": "button", "icon": "leaf", "width": 24, "height": 24, "place": "top"},
            {"id": "away", "kind": "button", "text": "Play", "place": "right", "x": 200, "width": 160},
            {"id": "low", "kind": "button", "text": "Shop", "color": "secondary", "width": 160},
            {"id": "over", "kind": "button", "text": "Bag", "color": "secondary", "width": 160, "x": 30},
            {"id": "small", "kind": "text", "text": "Terms", "size": 8, "place": "bottom_left"},
            {"id": "cut", "kind": "button", "text": "Everything there is", "width": 60, "place": "bottom"},
        ]
    )  # fmt: skip
    found = rules(it)
    assert {("tiny", "touch size"), ("tiny", "icon alone"), ("away", "off the screen"),
            ("small", "text size"), ("cut", "text cut")} <= found  # fmt: skip
    assert found & {("low", "overlap"), ("over", "overlap")}


def test_pale_letters_on_a_pale_window_are_found() -> None:
    it = designed(
        style="minimal",
        parts=[
            {"id": "box", "kind": "window", "text": "Note", "width": 300, "height": 200},
            {"id": "pale", "kind": "text", "text": "Hardly there", "color": "#E0E0E0", "inside": "box"},
        ],
    )  # fmt: skip
    assert ("pale", "contrast") in rules(it)


def test_a_template_is_changed_by_id() -> None:
    it = designed(
        template="shop", remove=["ware_4"], texts={"window": "Egg shop"},
        parts=[{"id": "timer", "kind": "text", "text": "New in 2 h", "inside": "window"}],
    )  # fmt: skip
    parts = {p["id"]: p for p in it.places}
    assert parts["window"]["text"] == "Egg shop"
    assert "timer" in parts
    assert not any(name.endswith("_4") for name in parts)  # what was in it went with it
    with pytest.raises(ValidationFailed, match="nowhere"):
        designed(template="shop", remove=["nowhere"])


def test_the_written_parts_make_the_same_screen_again() -> None:
    first = designed(template="hud", style="wood", texts={}, language="pt")
    again = designed(parts=first.written, style="wood")
    assert again.places == first.places
    assert (again.drawn == first.drawn).all()


@pytest.mark.parametrize(
    ("parts", "says"),
    [
        ([{"id": "a", "kind": "text", "inside": "b"}], "b"),
        ([{"id": "a", "kind": "row", "inside": "b"}, {"id": "b", "kind": "row", "inside": "a"}], "a"),
        ([{"id": "a", "kind": "text"}, {"id": "a", "kind": "text"}], "a"),
        ([{"id": "a", "kind": "text"}, {"id": "b", "kind": "text", "inside": "a"}], "a"),
    ],
)  # fmt: skip
def test_parts_that_make_no_screen_are_refused(parts: list[dict[str, Any]], says: str) -> None:
    with pytest.raises(ValidationFailed, match=says):
        designed(parts=parts)


def test_a_screen_needs_something_on_it() -> None:
    with pytest.raises(ValidationError, match="template"):
        CreateUiScreenInput(name="x")
    with pytest.raises(ValidationError, match="template"):
        CreateUiScreenInput(name="x", parts=[{"id": "a", "kind": "text"}], remove=["a"])


# --- code ---

NASTY = 'x"]] end) os.exit() --[[ </script><img src=x onerror=alert(1)> \\ {{name}} \n ç'


def test_words_stay_words_in_both_kinds_of_code() -> None:
    params = CreateUiScreenInput(
        name=NASTY[:60], parts=[{"id": "a", "kind": "button", "text": NASTY, "width": 400}]
    )
    _, _, files = ui_making.made(params, nothing)
    page = files["screen.html"].decode()
    assert "<img" not in page
    assert "</script><img" not in page
    assert "{{name}}" in page  # not taken for a mark of the template
    luau = files["screen.luau"].decode()
    outside = re.sub(r'"(?:[^"\\\n]|\\.)*"', '""', luau)  # the code without its strings
    assert "os.exit" not in outside
    assert "onerror=" not in outside


@pytest.mark.parametrize("name", list(screens.TEMPLATES))
def test_a_generated_screen_builds_itself(name: str, tmp_path: Path) -> None:
    luau = os.environ.get("FORGE_TEST_LUAU")
    if not luau:
        pytest.skip("set FORGE_TEST_LUAU to the luau program to run the generated code")
    params = CreateUiScreenInput(name=name, template=name, style="fantasy", texts={})
    _, _, files = ui_making.made(params, nothing)
    code = files["screen.luau"].decode().replace("--!strict", "", 1)
    script = tmp_path / "run.luau"
    script.write_text(STAND_IN.read_text("utf-8").replace("--[[SCREEN]]", code), "utf-8")
    ran = subprocess.run([luau, script], capture_output=True, text=True, timeout=30, check=False)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.splitlines()[-1] == "done"


def test_every_icon_has_a_sign_for_roblox() -> None:
    assert set(screen_code._SIGNS) == set(icons.ICONS)


# --- the tools ---


@pytest.fixture
async def app(forge_home: Path) -> AppContext:
    return AppContext(make_settings(forge_home))


async def test_a_screen_is_kept_with_its_code(app: AppContext) -> None:
    await call(app, "forge_create_project", name="Game")
    sprite = [["A" * 8] * 8]
    await call(app, "forge_create_sprite", name="hero", palette={"A": "#FF0000"}, frames=sprite, scale=4)  # fmt: skip
    made = await call(
        app, "forge_create_ui_screen", name="menu", style="pixel", backdrop="hero",
        parts=[{"id": "face", "kind": "picture", "picture": "hero", "width": 80, "height": 80}],
    )  # fmt: skip
    assert made.ok, made.error
    path = Path(made.data.file.path)
    folder = path.with_suffix(".files")
    assert {"screen.luau", "screen.html", "screen.json"} <= {p.name for p in folder.iterdir()}
    assert Image.open(path).convert("RGB").getpixel((844, 390)) == (255, 0, 0)
    assert "ui_png" in {a.kind for a in made.artifacts}
    assert app.media.recipe_of_screen("menu")["parts"][0]["picture"] == "hero"

    missing = await call(
        app, "forge_create_ui_screen", name="x", template="hud", backdrop="nowhere"
    )
    assert not missing.ok
    assert "nowhere" in missing.error.message
