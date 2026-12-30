"""Maps for games: planned, built in Blender, and written for Roblox Studio in one call."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pytest

from forge_studio.context import AppContext
from forge_studio.errors import NotFound, ValidationFailed
from forge_studio.maps import GAMES
from forge_studio.maps.roblox import model
from forge_studio.roblox.tree import to_xml
from tests.helpers import call

pytestmark = pytest.mark.blender
SMALL: dict[str, Any] = {
    "game": "steal", "places": 2, "slots": 4, "density": 0.2, "size": "compact", "name": "Candies",
}  # fmt: skip


async def build(app: AppContext, theme: str = "candy", **more: Any) -> Any:
    return await call(app, "forge_create_game_map", **{**SMALL, "theme": theme, **more})


async def test_one_call_builds_the_map_and_writes_it_for_roblox(app: AppContext) -> None:
    made = await build(app, language="pt", title="Roube um Doce")
    assert made.ok, made.summary
    data = made.data
    assert (data.collection, data.game, data.theme, data.look) == ("Candies", "steal", "candy", "day")  # fmt: skip
    assert data.snapshot_id and data.tris > 1000 and data.roblox_parts > 700

    model, place = Path(data.roblox_model), Path(data.roblox_place)
    assert (model.name, place.name) == ("Candies.rbxmx", "Candies.rbxlx")
    assert {Path(a.path) for a in made.artifacts} == {model, place}
    text = model.read_text("utf-8")
    assert "ROUBE UM DOCE" in text and "Atmosphere" not in text
    assert "Atmosphere" in place.read_text("utf-8")

    scene = (await call(app, "forge_inspect_scene", limit=500)).data
    assert scene.total_object_count == data.objects
    where = {o.name: o.location for o in scene.objects}
    # A slot is where the plan says, and what stands on it looks at the aisle of the base.
    x, y, z, turn = data.places["Base1Slot1"]
    assert (x, y) == pytest.approx(where["Candies_Base1_Slot1"][:2], abs=0.02)
    assert z == pytest.approx(1.92 * 0.28, abs=0.02)
    assert math.sin(math.radians(turn)) * (data.places["Base1"][0] - x) > 0


async def test_a_picture_shows_where_one_plays_and_not_the_sea_around(app: AppContext) -> None:
    data = (await build(app)).data
    width, depth = (n * 0.28 for n in data.size_studs)
    scene = (await call(app, "forge_inspect_scene", limit=1)).data
    low, high = scene.bounds_world["min"], scene.bounds_world["max"]
    # The land and the cliffs around it. The sea is four times as wide.
    assert width - 2 < high[0] - low[0] < 1.5 * width
    assert depth - 2 < high[1] - low[1] < 1.5 * depth
    shot = await call(app, "forge_render_preview", width=64, height=64, samples=1)
    assert shot.ok, shot.summary
    assert not {"Candies_Sea", "Candies_Mountain"} & set(shot.data.framed_objects)


@pytest.mark.parametrize("game", GAMES)
async def test_every_kind_of_game_is_built_and_written(app: AppContext, game: str) -> None:
    made = await build(app, game=game, places=None, slots=5)
    assert made.ok, made.summary
    assert made.data.game == game and "Spawn" in made.data.places
    assert "SpawnLocation" in Path(made.data.roblox_place).read_text("utf-8")
    assert app.game_maps.again("Candies").count() == made.data.roblox_parts
    shot = await call(app, "forge_render_preview", width=64, height=64, samples=1)
    assert shot.ok, shot.summary


async def test_the_themes_of_zones_are_kept_and_only_a_simulator_has_them(app: AppContext) -> None:
    made = await build(app, game="simulator", places=None, zones=["snow", "neon"])
    assert made.ok and not any("zones" in w for w in made.warnings)
    assert {"Zone1", "Zone2"} <= set(made.data.places) and "Zone3" not in made.data.places
    assert app.game_maps.again("Candies").count() == made.data.roblox_parts
    other = await build(app, zones=["snow"], replace=True)
    assert any("zones" in w for w in other.warnings)


async def test_a_map_takes_the_place_of_the_one_before_only_when_asked(app: AppContext) -> None:
    first = (await build(app)).data
    again = await build(app, "snow")
    assert not again.ok and "replace" in f"{again.error.message} {again.error.hint}"
    await call(app, "forge_create_prop", kind="chest", name="Mine")

    second = await build(app, "snow", replace=True)
    assert second.ok, second.summary
    scene = (await call(app, "forge_inspect_scene", limit=1)).data
    assert scene.total_object_count == second.data.objects + 1, "the chest stays"
    assert "Candies" in scene.collections and "Candies.001" not in scene.collections

    assert (await call(app, "forge_undo")).ok
    scene = (await call(app, "forge_inspect_scene", limit=1)).data
    assert scene.total_object_count == first.objects + 1


async def test_a_file_that_somebody_changed_is_kept(app: AppContext) -> None:
    path = Path((await build(app)).data.roblox_model)
    same = await build(app, replace=True)
    assert not [w for w in same.warnings if "changed" in w], "the same map gives the same file"
    path.write_text("mine", encoding="utf-8")
    again = await build(app, replace=True)
    kept = [p for p in path.parent.glob("*.rbxmx") if p.read_text("utf-8") == "mine"]
    assert again.ok and len(kept) == 1 and kept[0] != path
    assert any(kept[0].name in w for w in again.warnings)


async def test_a_map_can_be_planned_again_from_its_recipe(app: AppContext) -> None:
    assert app.game_maps.names() == []
    path = Path((await build(app, name="Doces & Balas")).data.roblox_model)
    assert app.game_maps.names() == ["Doces & Balas"]
    plan = app.game_maps.again("Doces & Balas")
    assert to_xml([model(plan, "Doces & Balas")]) == path.read_text("utf-8")
    with pytest.raises(NotFound, match="no map"):
        app.game_maps.again("Another")
    # A recipe is a file that anybody can write, so it is checked like any other wish.
    recipe = next(path.parent.glob("*.json"))
    recipe.write_text('{"game_map": {"name": "Doces & Balas", "game": "steal", "theme": "lava"}}')
    with pytest.raises(ValidationFailed):
        app.game_maps.again("Doces & Balas")
    recipe.write_text("[]")
    assert app.game_maps.names() == []


async def test_a_map_that_is_too_large_leaves_nothing_behind(app: AppContext) -> None:
    app.limits.s.max_tris = 1000
    made = await build(app)
    assert not made.ok and made.error.code == "LIMIT_EXCEEDED"
    assert (await call(app, "forge_inspect_scene", limit=1)).data.total_object_count == 0
    project = app.projects.active
    assert project is not None
    assert not list(app.projects_manager.directory(project).glob("exports/maps/*"))


async def test_toy_bricks_show_their_studs_in_the_picture_too(app: AppContext) -> None:
    lane: dict[str, Any] = {"game": "lane", "places": 2, "slots": 4, "theme": "meadow"}
    made = await build(app, **lane)
    assert made.ok, made.summary
    seen = (await call(app, "forge_inspect_material", objects=["Candies_Floor"])).data
    pictures = [t for m in seen.materials for t in m.textures]
    assert pictures and all(t.packed and "Base Color" in t.linked_to for t in pictures)
    assert all(o.uv_maps for o in seen.objects)

    plain = await build(app, **lane, studs=False, replace=True)
    assert plain.ok, plain.summary
    seen = (await call(app, "forge_inspect_material", objects=["Candies_Floor"])).data
    assert not [t for m in seen.materials for t in m.textures]
