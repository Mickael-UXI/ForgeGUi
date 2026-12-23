"""The R15 clips as data, as KeyframeSequence files and as a kit."""

from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import pytest

from forge_studio import roblox_clips
from forge_studio.context import AppContext
from tests.conftest import make_settings
from tests.helpers import call


@pytest.mark.parametrize("name", roblox_clips.names())
def test_a_clip_is_a_whole_motion(name: str) -> None:
    motion = roblox_clips.motion(name)
    frames = motion["frames"]
    assert 2 <= len(frames) <= 600 and frames[0]["time"] == 0
    assert frames[-1]["time"] == pytest.approx(motion["seconds"])
    for frame in frames:
        turns = np.array(list(frame["parts"].values()))
        assert np.allclose(np.linalg.norm(turns, axis=1), 1, atol=1e-6)
        assert frame["lift"] > -0.1  # studs; feet do not sink
    sequence = ET.fromstring(roblox_clips.rbxmx(name)).find("Item")
    assert sequence is not None and sequence.get("class") == "KeyframeSequence"
    clip = roblox_clips.load(name)
    markers = [i for i in sequence.iter("Item") if i.get("class") == "KeyframeMarker"]
    assert len(markers) == len(clip.markers)


async def test_clips_are_exported_with_a_kit_and_a_changed_file_is_kept(tmp_path: Path) -> None:
    app = AppContext(make_settings(tmp_path))
    first = await call(app, "forge_export_roblox_clips", clips=["combo_1", "dash"], kit=True)
    assert first.ok, first.summary
    assert [f.clip for f in first.data.files] == ["combo_1", "dash"]
    assert "Hit" in first.data.files[0].markers
    assert {"luau/default.project.json", "clips/combo_2.luau"} <= set(first.data.kit)
    again = await call(app, "forge_export_roblox_clips", clips=["dash"])
    assert again.ok and not again.warnings
    path = Path(first.data.files[1].path)
    path.write_text("mine")
    third = await call(app, "forge_export_roblox_clips", clips=["dash"])
    assert third.warnings and path.with_name("dash_v002.rbxmx").read_text() == "mine"
