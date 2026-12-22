"""Sounds, music, sprites and effect sheets."""

from __future__ import annotations

import io
import json
import struct
import wave
import zlib
from pathlib import Path

import pytest
from pydantic import ValidationError

from forge_studio.context import AppContext
from forge_studio.media import effects, music, synth
from forge_studio.models.media import CreateSpriteInput, CreateVfxInput, SoundPreset
from tests.conftest import make_settings
from tests.helpers import call


def pixels_of(path: Path) -> tuple[int, int, bytes]:
    """Reads the PNGs that Forge writes: RGBA, one block, no filters."""
    data = path.read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    width, height, depth, kind = struct.unpack(">IIBB", data[16:26])
    assert (depth, kind) == (8, 6)
    at = data.index(b"IDAT")
    size = struct.unpack(">I", data[at - 4 : at])[0]
    raw = zlib.decompress(data[at + 4 : at + 4 + size])
    row = width * 4 + 1
    return width, height, b"".join(raw[y * row + 1 : (y + 1) * row] for y in range(height))


@pytest.mark.parametrize("name", synth.PRESETS)
def test_every_preset_is_heard_and_does_not_clip(name: str) -> None:
    recipe = synth.PRESETS[name]
    samples = synth.render(recipe)
    loudest = max(abs(s) for s in samples)
    assert 0.5 < loudest <= 1.0
    assert len(samples) / synth.RATE == pytest.approx(recipe.seconds, abs=0.3)
    assert synth.render(recipe) == samples, "the same recipe has to give the same sound"
    if not recipe.loop:
        assert abs(samples[-1]) < 0.02, "a sound that stops suddenly clicks"


def test_presets_and_schema_agree() -> None:
    assert {p.value for p in SoundPreset} == set(synth.PRESETS)
    assert set(CreateVfxInput.model_json_schema()["properties"]["effect"]["enum"]) == set(
        effects.EFFECTS
    )


def test_seeds_vary_a_sound() -> None:
    coin = synth.PRESETS["coin"]
    assert synth.varied(coin, 1) == coin
    assert synth.varied(coin, 2) != synth.varied(coin, 3)


@pytest.mark.parametrize("mood", music.MOODS)
def test_a_tune_has_the_length_of_its_bars(mood: str) -> None:
    samples = music.compose(mood, bars=4, tempo=200)
    assert len(samples) / synth.RATE == pytest.approx(4 * 4 * 60 / 200, abs=0.01)
    assert 0.5 < max(abs(s) for s in samples) <= 1.0


@pytest.fixture
async def app(forge_home: Path) -> AppContext:
    return AppContext(make_settings(forge_home))


async def test_sound_files_are_versioned_and_listed_with_their_recipe(app: AppContext) -> None:
    for _ in range(2):
        made = await call(
            app, "forge_create_sound", preset="laser", name="../Zap", settings={"pitch": 900}
        )
        assert made.ok, made.summary
    path = Path(made.data.file.path)
    assert path.parent.name == "sound" and app.settings.resolved_home in path.parents
    with wave.open(io.BytesIO(path.read_bytes())) as file:
        assert (file.getnchannels(), file.getsampwidth(), file.getframerate()) == (1, 2, 44_100)
    assert json.loads(path.with_suffix(".json").read_text())["recipe"]["pitch"] == 900
    listed = await call(app, "forge_list_media", kind="sound")
    assert len(listed.data.files) == 2 and len({f.name for f in listed.data.files}) == 2
    assert (await call(app, "forge_list_media", kind="vfx")).data.files == []


async def test_a_sprite_has_the_drawn_pixels(app: AppContext) -> None:
    made = await call(
        app, "forge_create_sprite", name="dot", palette={"r": "#FF0000"}, frames=[["r."], [".r"]],
        scale=2, mirror=True,
    )  # fmt: skip
    assert made.ok, made.summary
    width, height, rgba = pixels_of(Path(made.data.file.path))
    assert (width, height) == (16, 2)  # two frames of four mirrored pixels, twice as large
    first_row = [rgba[i * 4 : i * 4 + 4] for i in range(width)]
    red, clear = b"\xff\x00\x00\xff", b"\x00\x00\x00\x00"
    assert first_row == [red] * 2 + [clear] * 4 + [red] * 2 + [clear] * 2 + [red] * 4 + [clear] * 2


async def test_an_outline_surrounds_the_shape(app: AppContext) -> None:
    made = await call(
        app, "forge_create_sprite", name="o", palette={"r": "#FF0000"}, frames=[["r"]], scale=1,
        outline="#000000",
    )  # fmt: skip
    width, height, rgba = pixels_of(Path(made.data.file.path))
    solid = [rgba[i * 4 + 3] == 255 for i in range(9)]
    assert (width, height) == (3, 3)
    assert solid == [False, True, False, True, True, True, False, True, False]


def test_uneven_or_unknown_pixels_are_refused() -> None:
    with pytest.raises(ValidationError, match="same length"):
        CreateSpriteInput(name="x", palette={"r": "#FF0000"}, frames=[["rr", "r"]])
    with pytest.raises(ValidationError, match="palette"):
        CreateSpriteInput(name="x", palette={"r": "#FF0000"}, frames=[["rz"]])
    with pytest.raises(ValidationError, match="too large"):
        CreateVfxInput(effect="fire", frames=64, frame_px=256)


@pytest.mark.parametrize("effect", effects.EFFECTS)
async def test_every_effect_has_something_in_its_frames(app: AppContext, effect: str) -> None:
    made = await call(app, "forge_create_vfx", effect=effect, frames=9, frame_px=32)
    assert made.ok, made.summary
    width, height, rgba = pixels_of(Path(made.data.file.path))
    assert (width, height) == (96, 96)
    middle = [rgba[(y * width + x) * 4 + 3] for y in range(32, 64) for x in range(32, 64)]
    assert max(middle) > 60, "the frame in the middle of the effect is empty"
    assert min(middle) == 0, "the background has to stay transparent"


async def test_files_do_not_start_blender_and_the_project_stays_the_same(app: AppContext) -> None:
    await call(app, "forge_create_sound", preset="coin")
    assert not app.backend.info().running
    assert app.projects.active is not None and app.projects.active.slug == "scratch"
    again = AppContext(app.settings)
    made = await call(again, "forge_create_sound", preset="coin")
    assert made.ok and not made.warnings, "the project of last time is used, not a new one"
    assert again.projects.active == app.projects.active
