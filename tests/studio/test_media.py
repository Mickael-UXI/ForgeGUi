"""Open tabs, sounds and pictures, and what the page needs for the tools' forms."""

from __future__ import annotations

import io
import json
import wave

import pytest

from forge_studio.catalog import all_tools
from tests.studio.conftest import Window
from tests.studio.standins import Vendor

COIN = {"preset": "coin", "name": "Ching", "seed": 3}


async def test_the_open_tabs_are_kept(window: Window) -> None:
    first = (await window.post("/api/conversations"))["id"]
    assert (await window.send("PUT", "/api/tabs", tabs=[first])).status_code == 200
    assert (await window.get("/api/state"))["preferences"]["tabs"] == [first]
    assert (await window.send("PUT", "/api/tabs", tabs=["x"] * 41)).status_code == 409


async def test_a_sound_is_heard_before_it_is_saved(window: Window) -> None:
    answer = await window.send(
        "POST", "/api/media/try", kind="sound", arguments={"preset": "coin", "name": "x"}
    )
    assert answer.headers["content-type"] == "audio/wav"
    with wave.open(io.BytesIO(answer.content)) as sound:
        assert sound.getnframes() > 4000
    facts = json.loads(answer.headers["x-forge-facts"])
    assert facts["recipe"]["pitch"] > 0
    assert facts["recipe"]["wave"] == "square"

    picture = await window.send(
        "POST", "/api/media/try", kind="vfx", arguments={"effect": "fire", "name": "x"}
    )
    assert picture.content.startswith(b"\x89PNG")
    assert json.loads(picture.headers["x-forge-facts"])["frames"] > 1

    place = await window.send(
        "POST", "/api/media/try", kind="ambience", arguments={"place": "cave", "seconds": 6}
    )
    assert json.loads(place.headers["x-forge-facts"])["elements"]["drips"] > 0
    choices = await window.get("/api/media/choices")
    assert "coin" in choices["sounds"]["reward"]
    assert 48 in choices["forms"]["full"]

    wrong = await window.send("POST", "/api/media/try", kind="sound", arguments={"preset": "moo"})
    assert wrong.status_code == 409


@pytest.mark.blender
async def test_a_file_is_read_and_thrown_away(window: Window) -> None:
    assert (await window.http.get("/api/media/sound/Ching")).status_code == 404
    project = await window.post("/api/tools/forge_create_project", arguments={"name": "Game"})
    assert project["ok"]
    assert (await window.post("/api/tools/forge_create_sound", arguments=COIN))["ok"]
    path = window.studio.app.media.find("sound", "Ching")
    assert (await window.http.get("/api/media/sound/Ching")).content == path.read_bytes()
    for outside in ["..%2F..%2Fproject", "%2Fetc%2Fpasswd", "missing"]:
        assert (await window.http.get(f"/api/media/sound/{outside}")).status_code == 404
    assert (await window.http.get("/api/media/project/Ching")).status_code == 404

    await window.send("POST", "/api/media/bin", kind="sound", name="Ching")
    assert not path.exists()
    assert not path.with_suffix(".json").exists()
    kept = sorted(p.name for p in (path.parents[1] / ".bin").iterdir())
    assert kept == ["sound Ching.json", "sound Ching.wav"]


async def test_the_page_gets_a_form_for_every_tool(window: Window) -> None:
    tools = {t["name"]: t for t in (await window.get("/api/tools"))["tools"]}
    assert set(tools) == {tool.name for tool in all_tools()} - {"forge_call_tool"}
    assert tools["forge_delete_object"]["risk"] == "destructive"
    assert "properties" in tools["forge_create_character"]["schema"]


COVER = {"title": "Big fight", "name": "Cover"}


@pytest.mark.blender
async def test_a_cover_is_seen_before_it_is_saved(window: Window) -> None:
    await window.post("/api/tools/forge_create_project", arguments={"name": "Game"})
    ring = {"primitive": "torus", "name": "Ring"}
    await window.post("/api/tools/forge_create_3d_object", arguments=ring)
    camera = {"width": 96, "height": 64, "samples": 1, "look": "hero", "transparent": True}
    look = await window.send("POST", "/api/media/view", **camera)
    assert look.content.startswith(b"\x89PNG")
    assert (await window.get("/api/media/pictures"))["names"] == []  # looking leaves no file

    photo = {"name": "Órbita", **camera}
    assert (await window.post("/api/tools/forge_render_preview", arguments=photo))["ok"]
    assert (await window.get("/api/media/pictures"))["names"] == ["Orbita"]
    assert (await window.http.get("/api/media/picture/any/Orbita")).content.startswith(b"\x89PNG")
    assert (await window.http.get("/api/media/picture/any/..%2F..%2Fx")).status_code == 404

    cover = {**COVER, "subjects": [{"picture": "Orbita"}]}
    seen = await window.send("POST", "/api/media/try", kind="thumbnail", arguments=cover)
    facts = json.loads(seen.headers["x-forge-facts"])
    assert [p["name"] for p in facts["placed"] if p["kind"] == "subject"] == ["Orbita"]
    assert any(f["rule"] == "soft picture" for f in facts["findings"])
    saved = await window.post("/api/tools/forge_create_thumbnail", arguments=cover)
    assert saved["ok"]
    # What was seen at half the size is what is saved at the whole one.
    assert [f["rule"] for f in facts["findings"]] == [f["rule"] for f in saved["data"]["findings"]]


@pytest.mark.blender
async def test_drawing_with_ai_uses_the_key_of_the_user(window: Window, vendor: Vendor) -> None:
    await window.post("/api/tools/forge_create_project", arguments={"name": "Game"})
    asked = {"name": "Castle", "prompt": "a castle at dusk", "shape": "wide"}
    refused = await window.send("POST", "/api/media/paint", **asked)
    assert refused.status_code == 409 and "API key" in refused.json()["error"]["message"]
    assert vendor.drawings == []

    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    drawn = await window.post("/api/media/paint", **asked)
    assert drawn["info"]["about_dollars"] == pytest.approx(0.02497, abs=1e-4)
    assert (drawn["info"]["width"], drawn["info"]["height"]) == (1536, 864)
    assert "sk-good" not in json.dumps(drawn)
    again = {**asked, "name": "Two", "pictures": ["Castle"], "transparent": True}
    await window.post("/api/media/paint", **again)
    assert vendor.drawings[1]["background"] == "transparent"
    assert [f[1] for f in vendor.drawings[1]["sent"]] == [b"\x89PNG"]

    no = await window.send("POST", "/api/media/paint", **{**asked, "prompt": "forbidden"})
    assert no.status_code == 409 and "safety system" in no.json()["error"]["message"]
    assert len(vendor.drawings) == 3  # never tried again by itself
