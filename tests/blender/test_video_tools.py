"""Shots and films with a real Blender: what comes out is read back from the files."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import pytest_asyncio

from forge_studio.context import AppContext
from forge_studio.errors import ForgeError
from forge_studio.media import draw
from forge_studio.models.video import RenderVideoInput
from tests.conftest import LAUNCHERS, make_settings
from tests.helpers import call

pytestmark = pytest.mark.blender
SMALL: dict[str, Any] = {"quality": "draft", "seconds": 0.75, "rate": 8, "samples": 1}


@pytest_asyncio.fixture(scope="module", loop_scope="module", params=LAUNCHERS)
async def app(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> AsyncIterator[AppContext]:
    context = AppContext(make_settings(tmp_path_factory.mktemp("video"), request.param))
    for tool, about in (
        ("forge_create_character", {"name": "Hero"}),
        ("forge_animate_character", {"target": "Hero", "clips": ["run"]}),
        ("forge_create_music", {"mood": "adventure", "name": "tune", "bars": 4}),
        ("forge_create_sound", {"preset": "whoosh", "name": "whoosh"}),
        ("forge_render_preview", {"name": "still", "width": 64, "height": 36, "samples": 1}),
        ("forge_render_video", {"name": "shot", "move": "orbit", "clips": ["Hero_Run"], **SMALL}),
    ):
        answer = await call(context, tool, **about)
        assert answer.ok, answer.error
    yield context
    await context.aclose()


def left_over(app: AppContext) -> list[Path]:
    project = app.projects.active
    assert project is not None
    return list((app.projects_manager.directory(project) / "tmp").glob("film-*"))


def moments(answer: Any) -> draw.Pixels:
    return draw.opened(Path(next(a.path for a in answer.artifacts if a.kind == "checks_png")))


@pytest.mark.asyncio(loop_scope="module")
@pytest.mark.parametrize(
    "move", ["push_in", "pull_out", "slide", "rise", "flyover", "follow", "shake", "still"]
)
async def test_a_move_keeps_its_subject_in_sight(app: AppContext, move: str) -> None:
    before = await call(app, "forge_inspect_scene")
    answer = await call(app, "forge_render_video", name=f"{move}_move", move=move, look="day",
                        follow="Hero" if move == "follow" else None, clips=["Hero_Run"], **SMALL)  # fmt: skip
    assert answer.ok, answer.error
    video = answer.data.video
    assert (video.width, video.height, video.frames, video.fps) == (320, 180, 6, 8.0)
    # Every one of the six moments shows more than sky: the sheet has three columns, two rows.
    sheet = moments(answer)
    for column in range(3):
        for row in range(2):
            x, y = 6 + column * 306, 6 + row * 175
            middle = sheet[y + 30 : y + 160, x + 60 : x + 240, :3]
            assert float(middle.std(axis=(0, 1)).max()) > 0.03, (move, column, row)
    after = await call(app, "forge_inspect_scene")
    assert after.data == before.data  # nothing stays behind in the project
    assert left_over(app) == []


@pytest.mark.asyncio(loop_scope="module")
async def test_a_film_has_its_length_its_scenes_and_its_sound(app: AppContext) -> None:
    answer = await call(
        app, "forge_edit_video", name="film", quality="draft", rate=30,
        scenes=[
            {"source": "shot", "caption": {"text": "Run!"}, "sound": "whoosh"},
            {"source": "still", "seconds": 1, "transition": "fade", "transition_s": 0.2, "move": "left"},
            {"source": "shot", "skip": 0.25, "transition": "dip", "sound": "whoosh"},
            {"card": {"title": "End", "color": "#FF0000", "second_color": "#FF0000"}, "seconds": 1},
        ],
        music={"name": "tune", "volume": 0.6},
    )  # fmt: skip
    assert answer.ok, answer.error
    # 0.75 + (1 - 0.2) + 0.5 + 1: the shot has 8 pictures a second and still lasts as long.
    assert answer.data.video.seconds == pytest.approx(3.05, abs=0.05), answer.data.scenes
    assert [s["start"] for s in answer.data.scenes] == pytest.approx([0, 0.55, 1.55, 2.05], abs=0.04)  # fmt: skip
    heard = await app.backend.execute("video.edit", {
        "path": str(Path(answer.data.file.path).with_name("again.mp4")), "width": 128, "height": 72, "rate": 24,
        "scenes": [{"path": answer.data.file.path, "kind": "movie", "seconds": None, "skip": 0, "fit": "cover", "move": "none", "mix": 0}],
    })  # fmt: skip
    assert heard.data["video"]["seconds"] == pytest.approx(3.05, abs=0.1)
    assert answer.warnings == []  # a picture less from rounding is not worth a word
    data = Path(answer.data.file.path).read_bytes()
    assert b"mp4a" in data and b"avc1" in data
    assert b"mp4a" not in Path(heard.data["path"]).read_bytes()
    sheet = moments(answer)
    red = sheet[181 + 20 : 181 + 60, 40:120, :3].mean(axis=(0, 1))  # the fourth moment: the card
    assert red[0] > 0.5 > red[1] + 0.2 and np.ptp(red[1:]) < 0.1
    assert left_over(app) == []


@pytest.mark.asyncio(loop_scope="module")
async def test_what_does_not_exist_is_said_before_the_work(app: AppContext) -> None:
    for scene, music in (({"source": "nobody"}, None), ({"source": "shot"}, {"name": "nobody"})):
        answer = await call(app, "forge_edit_video", name="x", scenes=[scene], music=music)
        assert answer.error.code == "NOT_FOUND" and "nobody" in answer.error.message
    clip = await call(app, "forge_render_video", name="x", clips=["Nobody_Run"], **SMALL)
    assert not clip.ok
    assert left_over(app) == []


@pytest.mark.asyncio(loop_scope="module")
async def test_a_shot_that_takes_too_long_gives_up(app: AppContext) -> None:
    answer = await call(app, "forge_render_video", name="long", seconds=60, quality="draft", samples=1, max_minutes=0.2)  # fmt: skip
    assert not answer.ok and "minutes" in answer.error.message
    assert left_over(app) == []


@pytest.mark.asyncio(loop_scope="module")
async def test_a_shot_can_be_cancelled(app: AppContext) -> None:
    params = RenderVideoInput(name="c", seconds=30, quality="draft", samples=1, wait=False)
    _, record, _, _ = await app.video.shot(params, None)
    await asyncio.sleep(1)  # it is at work by now
    await app.jobs.cancel(record.id)
    for _ in range(200):
        if app.jobs.get(record.id).state.terminal and not left_over(app):
            break
        await asyncio.sleep(0.05)
    assert app.jobs.get(record.id).state.value == "cancelled" and left_over(app) == []
    assert (await call(app, "forge_render_video", name="after", **SMALL)).ok


@pytest.mark.asyncio(loop_scope="module")
async def test_moments_of_a_film_from_outside(app: AppContext) -> None:
    colors = ["#FF0000", "#00FF00", "#0000FF"]
    cards = [{"card": {"title": ".", "color": c, "second_color": c}, "seconds": 1} for c in colors]
    made = await call(app, "forge_edit_video", name="colours", scenes=cards, quality="draft")
    assert made.ok, made.error
    before = await call(app, "forge_inspect_scene")
    folder = app.home / "looks"
    folder.mkdir(exist_ok=True)
    facts, stills = await app.video.look(Path(made.data.file.path), folder, 7)
    assert facts["seconds"] == pytest.approx(3, abs=0.1)
    assert [s for s, _ in stills] == pytest.approx([i / 2 for i in range(7)], abs=0.06)
    seen = [int(np.argmax(pixels[..., :3].mean(axis=(0, 1)))) for _, pixels in stills]
    assert (seen[0], seen[-1]) == (0, 2)
    assert seen == sorted(seen)
    assert set(seen) == {0, 1, 2}
    _, close = await app.video.look(Path(made.data.file.path), folder, 3, start=1.2, end=1.8)
    assert [s for s, _ in close] == pytest.approx([1.2, 1.5, 1.8], abs=0.06)
    assert {int(np.argmax(p[..., :3].mean(axis=(0, 1)))) for _, p in close} == {1}
    assert (await call(app, "forge_inspect_scene")).data == before.data  # the scene is as it was


@pytest.mark.asyncio(loop_scope="module")
async def test_a_broken_film_is_refused(app: AppContext) -> None:
    broken = app.home / "broken.mp4"
    broken.write_bytes(b"\0\0\0\x18ftypmp42" + b"\0" * 400)
    with pytest.raises(ForgeError):
        await app.video.look(broken, app.home, 3)
