"""Open tabs, sounds and pictures, and what the page needs for the tools' forms."""

from __future__ import annotations

import io
import json
import wave

import pytest

from tests.studio.conftest import Window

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
    assert len(tools) == 77
    assert tools["forge_delete_object"]["risk"] == "destructive"
    assert "properties" in tools["forge_create_character"]["schema"]
