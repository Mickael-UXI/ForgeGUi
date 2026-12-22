"""Thumbnails: what is drawn, where it stands, and what is measured on it."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from PIL import Image
from pydantic import ValidationError

from forge_studio.context import AppContext
from forge_studio.errors import NotFound
from forge_studio.media import draw, poster
from forge_studio.models.picture import CreateThumbnailInput
from forge_studio.services import poster_making
from tests.conftest import make_settings
from tests.helpers import call


def figure(width: int = 300, height: int = 900) -> draw.Pixels:
    """A green pill with a lot of empty space around it, like a render with no background."""
    out = draw.empty(width + 200, height + 100)
    body = draw.inside(draw.distance(width, height, (0, 0, width, height), width / 2))
    draw.over(out, draw.tinted(body, (0.1, 0.8, 0.2)), 60, 30)
    return out


def made(**about: Any) -> poster_making.Made:
    about.setdefault("subjects", [{"picture": "hero"}])
    return poster_making.made(CreateThumbnailInput(name="x", **about), lambda _: figure())


def rules(it: poster_making.Made) -> set[tuple[str, str]]:
    return {(f.part, f.rule) for f in it.findings}


def box_of(it: poster_making.Made, name: str) -> list[float]:
    return next(list(p["box"]) for p in it.placed if p["name"] == name)


@pytest.mark.parametrize("template", poster.TEMPLATES)
@pytest.mark.parametrize("format", ["youtube", "roblox_icon", "vertical", "banner"])
def test_a_template_is_right_as_it_comes(template: str, format: str) -> None:
    words: dict[str, Any] = {} if format == "roblox_icon" else {"title": "EGG HUNT", "subtitle": "NEW"}  # fmt: skip
    count = 2 if template in ("versus", "before_after") else 1
    it = made(format=format, template=template, subjects=[{"picture": f"p{i}"} for i in range(count)], **words)  # fmt: skip
    width, height = poster.FORMATS[format]
    assert it.picture.shape == (height, width, 4) and it.picture[..., 3].min() == 1
    assert [f for f in it.findings if f.level == "wrong"] == []
    # VS is a word of the template itself; on an icon even that is worth a look.
    soft = {f.rule for f in it.findings} - {"soft picture", "words on an icon", "small subject"}
    assert soft <= {"over a face"}, it.findings


def test_the_empty_space_around_a_subject_does_not_count() -> None:
    it = made(format="square", template="hero", subjects=[{"picture": "hero", "height": 0.5, "x": 0.5, "y": 0.5}])  # fmt: skip
    left, top, right, low = box_of(it, "hero")
    assert low - top == pytest.approx(0.5, abs=0.01) and (top + low) / 2 == pytest.approx(0.5, abs=0.01)  # fmt: skip
    assert (right - left) / (low - top) == pytest.approx(300 / 900, abs=0.02)
    green = it.picture[540, 540, :3]
    assert green[1] > 0.7 > green[0] + 0.3


def test_the_outline_and_what_is_in_front() -> None:
    about: dict[str, Any] = {
        "format": "square", "template": "scene", "effects": [], "vignette": 0,
        "texts": [{"text": "WWWWWW", "x": 0.5, "y": 0.5, "color": "#FF0000", "outline": "none"}],
    }  # fmt: skip
    plain = {"picture": "hero", "x": 0.5, "y": 0.5, "height": 0.6, "outline": "none"}
    behind, front = made(**about, subjects=[plain]), made(**about, subjects=[{**plain, "front": True}])  # fmt: skip
    red = [float(np.mean((i.picture[..., 0] > 0.9) & (i.picture[..., 1] < 0.2))) for i in (behind, front)]  # fmt: skip
    assert red[0] > red[1] * 1.3
    white = made(**about, subjects=[{**plain, "outline": "#FFFFFF"}])
    count = [int(np.sum(np.all(i.picture[..., :3] > 0.97, axis=2))) for i in (behind, white)]
    assert count[1] > count[0] + 3000


def test_what_people_cannot_read_is_said() -> None:
    tiny = made(texts=[{"text": "tiny words", "size": 0.03, "y": 0.9}])
    assert ("tiny words", "too small") in rules(tiny)
    pale = made(
        background={"kind": "gradient", "color": "#FFFFFF", "second_color": "#EEEEEE"},
        texts=[{"text": "pale", "color": "#FFFFFF", "outline": "none", "size": 0.2, "x": 0.2}],
    )
    assert ("pale", "hard to read") in rules(pale)
    face = made(texts=[{"text": "HELLO", "x": 0.5, "y": 0.12, "size": 0.2}])
    assert ("HELLO", "over a face") in rules(face)
    edge = made(texts=[{"text": "HELLO", "x": 0.02, "y": 0.5, "size": 0.2}])
    assert ("HELLO", "cut off") in rules(edge)
    both = made(texts=[{"text": "ONE", "x": 0.2, "y": 0.5}, {"text": "TWO", "x": 0.2, "y": 0.52}])
    assert ("ONE", "words on words") in rules(both)
    many = made(title="this one has far too many words", subtitle="to read")
    assert ("words", "too many words") in rules(many)
    corner = made(format="youtube", texts=[{"text": "SOON", "x": 0.93, "y": 0.92, "size": 0.08}])
    assert ("SOON", "under the duration") in rules(corner)


def test_what_people_cannot_see_is_said() -> None:
    assert ("subjects", "nothing to look at") in rules(made(subjects=[], title="HELLO"))
    far = made(subjects=[{"picture": "far", "height": 0.2}])
    assert ("far", "small subject") in rules(far)
    big = made(format="vertical", subjects=[{"picture": "near", "height": 1.0}])
    assert ("near", "soft picture") in rules(big)


def test_the_same_seed_is_the_same_picture() -> None:
    about: dict[str, Any] = {"format": "square", "effects": ["sparkles", "confetti", "embers", "snow"]}  # fmt: skip
    a, b, c = made(**about), made(**about), made(**about, seed=2)
    assert np.array_equal(a.picture, b.picture) and not np.array_equal(a.picture, c.picture)


@pytest.mark.parametrize("kind", poster.BACKS)
def test_every_background_fills_the_picture(kind: str) -> None:
    out = poster.background(poster.Back(kind), 320, 180, 1)
    assert out.shape == (180, 320, 4) and out[..., 3].min() == 1
    assert float(out[..., :3].std()) > 0.02 and out.min() >= 0 and out.max() <= 1.0


def test_marks_stand_where_they_are_asked_for() -> None:
    marks = [
        {"kind": "arrow", "x": 0.1, "y": 0.8, "to_x": 0.4, "to_y": 0.5},
        {"kind": "circle", "x": 0.8, "y": 0.3, "size": 0.3}, {"kind": "star", "x": 0.8, "y": 0.8},
    ]  # fmt: skip
    it = made(marks=marks)
    left, top, right, low = box_of(it, "arrow")
    assert left < 0.12 and 0.38 < right < 0.46 and top < 0.5 and low > 0.78
    left, top, right, low = box_of(it, "circle")
    assert low - top == pytest.approx(0.3, abs=0.01) and (left + right) / 2 == pytest.approx(0.8, abs=0.01)  # fmt: skip


def test_a_swollen_shape_is_as_much_larger_as_asked() -> None:
    mask = draw.inside(draw.distance(400, 400, (150, 150, 250, 250), 50))
    for by in (2, 6, 16):
        across = float(np.sum(poster.swollen(mask, by)[200] > 0.5))
        assert across == pytest.approx(100 + 2 * by, abs=3)


def test_words_and_texts_do_not_go_together() -> None:
    with pytest.raises(ValidationError, match="not both"):
        CreateThumbnailInput(name="x", title="A", texts=[{"text": "B"}])  # type: ignore[list-item]


async def test_a_thumbnail_is_a_file_of_the_project(tmp_path: Path) -> None:
    app = AppContext(make_settings(tmp_path, "bpy"))
    try:
        await app.projects.ensure_folder()
        project = app.projects.active
        assert project is not None
        renders = app.projects_manager.directory(project) / "renders"
        renders.mkdir(exist_ok=True)
        (renders / "hero.png").write_bytes(draw.png(figure()))
        answer = await call(app, "forge_create_thumbnail", name="Cover 1", title="EGG HUNT", subjects=[{"picture": "hero"}])  # fmt: skip
        assert answer.ok, answer.error
        file = answer.data.file
        with Image.open(io.BytesIO(Path(file.path).read_bytes())) as image:
            assert image.size == (1920, 1080) and image.mode == "RGB"
        assert [a.kind for a in answer.artifacts] == ["picture_png", "checks_png"]
        # It can be used in the next one, under the name that it got.
        again = await call(app, "forge_create_thumbnail", name="x", format="square", background={"picture": file.name})  # fmt: skip
        assert again.ok
        missing = await call(app, "forge_create_thumbnail", name="x", subjects=[{"picture": "../../x"}])  # fmt: skip
        assert missing.error.code == "NOT_FOUND"
        with pytest.raises(NotFound):
            app.media.picture_file("nobody")
    finally:
        await app.aclose()
