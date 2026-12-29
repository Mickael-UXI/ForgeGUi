"""The live link with Roblox Studio: the door, and the real plugin run outside of Studio."""

from __future__ import annotations

import asyncio
import json
import os
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx2
import pytest
import pytest_asyncio

from forge_studio.maps.roblox import view
from forge_studio.models.ui import CreateUiScreenInput, UiPart
from forge_studio.roblox import studio_plugin
from forge_studio.tools.runner import run_tool
from tests.studio.conftest import Window, free_port
from tests.studio.roblox_standin import Roblox
from tests.studio.standins import Say, Vendor
from tests.studio.test_roblox import coin, with_key
from tests.studio.test_working import CUBE, NEW_PROJECT, actions, finished, start, wait_for

HOST = Path(__file__).parents[1] / "luau" / "studio_host.luau"
LUNE = os.environ.get("FORGE_TEST_LUNE")
needs_lune = pytest.mark.skipif(LUNE is None, reason="needs FORGE_TEST_LUNE")
CANDIES = {
    "game": "steal", "theme": "candy", "places": 2, "slots": 4, "density": 0.2, "size": "compact", "name": "Candies",
}  # fmt: skip


async def with_map(window: Window) -> None:
    for name, params in (NEW_PROJECT, ("forge_create_game_map", CANDIES)):
        made = await window.post(f"/api/tools/{name}", arguments=params)
        assert made["ok"], made


@pytest.fixture
def plugin(window: Window, tmp_path: Path) -> Path:
    """Where Roblox Studio would look for the plugin."""
    window.studio.link.folder = tmp_path / "Plugins"
    return tmp_path / "Plugins" / studio_plugin.FILE


class Door:
    """The plugin's requests, made by hand."""

    def __init__(self, window: Window) -> None:
        self.at = f"http://127.0.0.1:{window.studio.bridge.port}/link"
        self.token = window.studio.link._token
        self.http = httpx2.AsyncClient(timeout=30)

    async def post(self, path: str, body: dict[str, Any], **headers: str) -> httpx2.Response:
        shown = {"X-Forge-Token": self.token, **headers}
        return await self.http.post(f"{self.at}/{path}", json=body, headers=shown)

    async def hello(self, name: str = "My game") -> str:
        body = {"name": name, "place": 5, "version": studio_plugin.version()}
        return str((await self.post("hello", body)).json()["session"])


async def test_the_plugin_is_installed_and_kept_up_to_date(window: Window, plugin: Path) -> None:
    link = window.studio.link
    assert (await window.get("/api/state"))["roblox"]["link"]["plugin"] == "no"
    await window.post("/api/roblox/plugin")
    assert link.state()["plugin"] == "yes" and window.studio.bridge.port
    text = plugin.read_text(encoding="utf-8")
    assert link._token in text and link._token not in json.dumps(await window.get("/api/state"))
    plugin.write_text(text.replace("--!strict", "-- an older one"), encoding="utf-8")
    assert link.state()["plugin"] == "old"
    await link.start()
    assert link.state()["plugin"] == "yes" and plugin.read_text(encoding="utf-8") == text
    await window.send("DELETE", "/api/roblox/plugin")
    assert not plugin.exists() and link._token == ""


async def test_only_the_plugin_is_listened_to(window: Window, plugin: Path) -> None:
    await window.post("/api/roblox/plugin")
    door = Door(window)
    assert (await door.post("hello", {}, **{"X-Forge-Token": "wrong"})).status_code == 403
    assert (await door.post("hello", {}, Origin="https://evil.example")).status_code == 403
    assert (await door.post("hello", {}, Host="evil.example")).status_code == 403
    assert (await door.http.post(f"{door.at}/hello", content="[]", headers={"X-Forge-Token": door.token})).status_code == 400  # fmt: skip
    assert (await door.post("next", {"session": "none"})).status_code == 410
    assert window.studio.link.state()["windows"] == []
    await window.send("DELETE", "/api/roblox/plugin")  # and then to nobody
    assert (await door.post("hello", {}, **{"X-Forge-Token": ""})).status_code == 403


async def test_work_goes_to_the_chosen_window(window: Window, plugin: Path) -> None:
    error = (await window.send("POST", "/api/roblox/game", what="ids")).json()["error"]
    assert error["code"] == "NO_STUDIO"
    await window.post("/api/roblox/plugin")
    door, link = Door(window), window.studio.link
    first, second = await door.hello("One"), await door.hello("Two")
    games = link.state()["windows"]
    assert [(w["name"], w["chosen"]) for w in games] == [("One", False), ("Two", True)]
    await window.send("PUT", f"/api/roblox/windows/{first}")

    asked = asyncio.create_task(link.ask("look", path="", depth=1, most=5))
    job = (await door.post("next", {"session": first})).json()["job"]
    assert (job["kind"], job["args"]["depth"]) == ("look", 1)
    done = {"id": job["id"], "ok": True, "value": {"name": "One"}}
    waiting = asyncio.create_task(door.post("next", {"session": first, "done": done}))
    assert await asked == {"name": "One"}

    asked = asyncio.create_task(link.ask("read", path="X"))
    job = (await waiting).json()["job"]
    bye = {"id": job["id"], "ok": False, "problem": "there is nothing at X"}
    waiting = asyncio.create_task(door.post("next", {"session": first, "done": bye}))
    with pytest.raises(Exception, match="Roblox Studio says: there is nothing at X"):
        await asked

    asked = asyncio.create_task(link.ask("read", path="Y"))
    assert (await waiting).json()["job"]["args"]["path"] == "Y"
    await door.post("bye", {"session": first})  # the window was closed meanwhile
    with pytest.raises(Exception, match="No game is connected"):
        await asked
    assert [w["id"] for w in link.state()["windows"]] == [second]


async def test_a_closed_window_is_noticed(
    window: Window, plugin: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("forge_studio.studio.studio_link.GONE_S", 0.3)
    await window.post("/api/roblox/plugin")
    await Door(window).hello()
    assert window.studio.link.connected
    await wait_for(lambda: not window.studio.link._windows, 5)


# --- with the plugin itself ---------------------------------------------------------------


class Studio:
    """Roblox Studio with one open game, as far as a stand-in goes."""

    def __init__(self, port: int) -> None:
        self.at = f"http://127.0.0.1:{port}"

    async def say(self, what: str) -> dict[str, Any]:
        async with httpx2.AsyncClient() as http:
            return dict((await http.post(f"{self.at}/{what}")).json())

    async def there(self) -> dict[str, dict[str, Any]]:
        return {one["path"]: one for one in (await self.say("look"))["all"]}


@pytest_asyncio.fixture
async def studio(window: Window, plugin: Path) -> AsyncIterator[Studio]:
    assert LUNE is not None
    await window.post("/api/roblox/plugin")
    port = free_port()
    process = await asyncio.create_subprocess_exec(LUNE, "run", str(HOST), str(plugin), str(port))
    try:
        await wait_for(lambda: window.studio.link.connected, 10)
        yield Studio(port)
    finally:
        process.kill()
        await process.wait()


@needs_lune
async def test_the_plugin_connects_and_says_so(window: Window, studio: Studio) -> None:
    game = window.studio.link.state()["windows"][0]
    assert (game["name"], game["current"], game["chosen"]) == ("Test place", True, True)
    seen = await studio.say("look")
    assert seen["active"] is True and "Ligado ao Forge Studio" in seen["words"][0]
    kept = (await studio.say("press"))["kept"]  # the button disconnects, and it is remembered
    assert kept == {"ForgeStudioOn": False}
    await wait_for(lambda: not window.studio.link.connected, 5)
    await studio.say("press")
    await wait_for(lambda: window.studio.link.connected, 5)


@needs_lune
async def test_a_screen_and_the_ids_go_into_the_game(
    window: Window, studio: Studio, roblox: Roblox
) -> None:
    params = CreateUiScreenInput(
        name="Pet shop", parts=[UiPart(id="main", kind="window", text="Pets")]
    )
    await window.studio.app.media.ui_screen(params)
    made = await window.post("/api/roblox/game", what="screen", name="Pet shop")
    assert (made["new"], made["changed"], made["same"]) == (2, 0, 0)
    there = await studio.there()
    module = there["ReplicatedStorage.Shared.UI.PetShop"]
    shower = there["StarterPlayer.StarterPlayerScripts.PetShopScreen"]
    assert module["class"] == "ModuleScript" and "A ModuleScript for the client" in module["source"]
    assert shower["class"] == "LocalScript" and 'onPressed("close"' in shower["source"]
    again = await window.post("/api/roblox/game", what="screen", name="Pet shop")
    assert (again["new"], again["changed"], again["same"]) == (0, 0, 2)

    await with_key(window)
    await window.post("/api/roblox/uploads", what=[await coin(window)])
    assert (await window.post("/api/roblox/game", what="ids"))["new"] == 1
    ids = (await studio.there())["ReplicatedStorage.Shared.Config.ForgeAssets"]["source"]
    assert '["Coin"] = "rbxassetid://9001",' in ids


@needs_lune
@pytest.mark.blender
async def test_the_scene_goes_into_the_game(window: Window, studio: Studio, roblox: Roblox) -> None:
    for name, params in (NEW_PROJECT, ("forge_create_3d_object", CUBE)):
        assert (await window.post(f"/api/tools/{name}", arguments=params))["ok"]
    await with_key(window)
    made = await window.post("/api/roblox/game", what="scene", name="Crate")
    assert made["paths"] == ["Workspace/Crate"]
    assert (roblox.uploads[0]["assetType"], roblox.uploads[0]["type"]) == (
        "Model",
        "model/gltf-binary",
    )
    seen = await studio.say("look")
    assert seen["moved"]["Crate"][1] == 8  # its lowest point stands on the ground, at 3
    assert seen["steps"][-1] == "Commit: Forge Studio: Crate"
    await window.post("/api/roblox/game", what="scene", name="Crate")  # nothing changed
    assert len(roblox.uploads) == 1 and "Workspace.Crate2" in await studio.there()


@needs_lune
@pytest.mark.blender
async def test_a_map_goes_into_an_empty_game(window: Window, studio: Studio) -> None:
    await with_map(window)
    await wait_for(lambda: window.studio.stage.state["maps"] == ["Candies"])
    await studio.say("template")
    made = await window.post("/api/roblox/game", what="map", name="Candies")
    assert made["paths"] == ["Workspace/Candies"]
    seen = await studio.say("look")
    there = {one["path"]: one for one in seen["all"]}
    assert there["Workspace.Candies.Bases.Base1.Slot1"]["class"] == "Model"
    plan = window.studio.app.game_maps.again("Candies")
    parts = [p for p in seen["all"] if p["path"].startswith("Workspace.Candies.") and "size" in p]
    walls = 4
    assert len(parts) == plan.count() + len(plan.places) + walls
    # The light of the theme. What the game has besides, such as its sky, stays.
    assert seen["light"] == {"TimeOfDay": "13:30:00", "Brightness": pytest.approx(2.6)}
    assert sorted(p["class"] for p in seen["all"] if p["path"].startswith("Lighting.")) == [
        "Atmosphere", "BloomEffect", "ColorCorrectionEffect", "DepthOfFieldEffect", "Sky", "SunRaysEffect",
    ]  # fmt: skip
    # The flat ground of an empty game would cover the sea, and one would start in two places.
    assert not {"Workspace.Baseplate", "Workspace.SpawnLocation"} & set(there)
    assert [n for n in made["notes"] if "baseplate" in n]
    assert seen["steps"] == ["Commit: Forge Studio: Candies"]
    assert seen["camera"] == pytest.approx(view(plan)[0].parts, abs=1e-3)


@needs_lune
@pytest.mark.blender
async def test_a_map_leaves_alone_what_somebody_built(window: Window, studio: Studio) -> None:
    await with_map(window)
    await studio.say("template")
    house = {"class": "Model", "name": "House"}
    await window.studio.link.ask("put", "House", parent="Workspace", nodes=[house])
    made = await window.post("/api/roblox/game", what="map", name="Candies")
    there = await studio.there()
    assert {"Workspace.House", "Workspace.Baseplate", "Workspace.SpawnLocation"} <= set(there)
    assert "still there" in made["notes"][0]
    # The same map again takes the place of the first, which Ctrl+Z has to bring back whole.
    first = await studio.say("hold/Workspace/Candies")
    await window.post("/api/roblox/game", what="map", name="Candies")
    seen = await studio.say("look")
    assert [p["path"] for p in seen["all"] if p["path"].count(".") == 1 and "Candies" in p["path"]] == ["Workspace.Candies"]  # fmt: skip
    assert seen["held"] == first["held"] > 700


@needs_lune
@pytest.mark.blender
async def test_an_agent_puts_a_map_into_the_game(window: Window, studio: Studio) -> None:
    await with_map(window)
    tool = next(t for t in window.studio.game.tools() if t.name == "roblox_insert_map")
    assert not tool.hints.read_only, "the user is asked first"
    done = await run_tool(tool, window.studio.app, tool.input_model(name="Candies", light=False))
    assert done.ok and done.data.paths == ["Workspace/Candies"]
    seen = await studio.say("look")
    assert not [p for p in seen["all"] if p["path"].startswith("Lighting.")]
    done = await run_tool(tool, window.studio.app, tool.input_model(name="Lollies"))
    assert not done.ok and "Candies" in done.error.hint


@needs_lune
async def test_a_code_folder_goes_where_its_project_says(
    window: Window, studio: Studio, tmp_path: Path
) -> None:
    root = tmp_path / "game"
    files = {
        "default.project.json": json.dumps({"name": "G", "tree": {
            "$className": "DataModel",
            "ServerScriptService": {"Server": {"$path": "src/server"}},
            "ReplicatedStorage": {"Shared": {"$path": "src/shared"}},
        }}),
        "src/server/Main.server.luau": "--!strict\nprint('go')\n",
        "src/server/Services/Shop.luau": "return {}\n",
        "src/shared/init.luau": "return { top = true }\n",
        "src/shared/Config.luau": "return {}\n",
        "notes/idea.luau": "not part of the game",
    }  # fmt: skip
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    assert (await window.send("PUT", "/api/folders/code", path=str(root))).status_code == 200
    made = await window.post("/api/roblox/game", what="folder")
    assert (made["new"], made["changed"]) == (4, 0)
    there = await studio.there()
    assert there["ServerScriptService.Server.Main"]["class"] == "Script"
    assert there["ServerScriptService.Server.Services"]["class"] == "Folder"
    assert there["ReplicatedStorage.Shared"]["class"] == "ModuleScript"
    assert there["ReplicatedStorage.Shared.Config"]["class"] == "ModuleScript"
    (root / "src/shared/Config.luau").write_text("return { a = 1 }\n")
    made = await window.post("/api/roblox/game", what="folder")
    assert (made["changed"], made["same"]) == (1, 3)
    assert (await studio.there())["ReplicatedStorage.Shared.Config"][
        "source"
    ] == "return { a = 1 }\n"


@needs_lune
async def test_agents_work_in_the_open_game(window: Window, studio: Studio, vendor: Vendor) -> None:
    await window.sign_in_chatgpt()
    house = [
        {"class": "Folder", "name": "House"},
        {"class": "Part", "name": "Wall", "inside": "House", "props": {
            "Size": [10, 8, 1], "Color": "#FF8800", "Material": "Neon", "Anchored": True, "CFrame": [0, 4, 0, 0, 90, 0],
            "Wrong": 5}},
        {"class": "Banana", "name": "Nothing", "inside": "House"},
    ]  # fmt: skip
    path = "ServerScriptService/Game"
    steps = [
        Say("", [("roblox_write_scripts", {"scripts": [{"path": path, "kind": "Script", "source": "local x = 1\n"}]}),
                 ("roblox_add", {"things": house})]),
        Say("", [("roblox_look", {"path": "Workspace"}), ("roblox_read_script", {"path": path}),
                 ("roblox_edit_script", {"path": path, "old": "1", "new": "2"}),
                 ("roblox_remove", {"path": "Workspace"})]),
        Say("Finished."),
    ]  # fmt: skip
    vendor.brain = lambda _i, _r, done: steps[{0: 0, 2: 1, 6: 2}[done]]
    id_ = await start(window, "Build a house", "chatgpt")
    action = await wait_for(lambda: next(iter(window.studio.toolbox._waiting), None))
    assert "ServerScriptService.Game" not in await studio.there()  # not before the user said yes
    await window.post(f"/api/approvals/{action}", decision="allow_edits")
    done = actions((await finished(window, id_))[1])
    assert [a["state"] for a in done] == ["done"] * 5 + ["failed"], done
    there = await studio.there()
    assert there["ServerScriptService.Game"]["source"] == "local x = 2\n"
    wall = there["Workspace.House.Wall"]
    assert (wall["size"], wall["color"].upper(), wall["material"]) == ([10, 8, 1], "FF8800", "Neon")
    results = json.dumps(vendor.requests[-1])
    assert "House (Folder)" in results and "local x = 1" in results
    assert "there is no Banana to be made" in results and "Wall.Wrong" in results
    assert "is a service and stays" in results


@needs_lune
async def test_nothing_is_changed_while_studio_is_busy(window: Window, studio: Studio) -> None:
    await studio.say("block")
    error = (await window.send("POST", "/api/roblox/game", what="ids")).json()["error"]
    assert "stop the playtest" in error["message"]
    assert "ReplicatedStorage.Shared" not in await studio.there()


@needs_lune
async def test_a_step_that_fails_is_taken_back(
    window: Window, studio: Studio, roblox: Roblox
) -> None:
    with pytest.raises(Exception, match="Asset is not trusted"):
        await window.studio.link.ask("insert", "X", asset=404, name="X", parent="Workspace")
    assert (await studio.say("look"))["steps"] == ["Cancel: Forge Studio: X"]
    with pytest.raises(Exception, match="is no place of a game"):
        await window.studio.link.ask("put", "X", parent="Nowhere", nodes=[{"class": "Folder"}])
    with pytest.raises(Exception, match="older than Forge Studio"):
        await window.studio.link.ask("something new")


@needs_lune
async def test_work_is_picked_up_at_once(window: Window, studio: Studio) -> None:
    before = time.monotonic()
    for _ in range(5):
        await window.studio.link.ask("selection")
    assert time.monotonic() - before < 3
