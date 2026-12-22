"""Films before Blender sees them: times, captions, title cards and checks."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest
from pydantic import ValidationError

from forge_studio.errors import ValidationFailed
from forge_studio.media import draw
from forge_studio.models.video import (
    Caption,
    EditVideoInput,
    FilmScene,
    RenderVideoInput,
    TitleCard,
    size_of,
)
from forge_studio.services import film_making as film


def source(scene: FilmScene) -> film.Source:
    if scene.card or scene.kind == "picture":
        return film.Source(Path("p.png"), "image", 1280, 720)
    return film.Source(Path("m.mp4"), "movie", 1280, 720, 3.0)


def planned(*scenes: dict[str, Any], **about: Any) -> tuple[EditVideoInput, film.Plan]:
    params = EditVideoInput(name="x", scenes=list(scenes), **about)  # type: ignore[arg-type]
    return params, film.planned(params, source)


def rules(params: EditVideoInput, plan: film.Plan) -> set[tuple[str, str]]:
    sizes = [film.caption(c, plan.width, plan.height)[1] for c, _, _ in plan.captions]
    return {(f.part, f.rule) for f in film.checked(params, plan, sizes, [])}


def test_scenes_follow_one_another() -> None:
    _, plan = planned(
        {"source": "a"},
        {"source": "b", "skip": 1, "transition": "fade", "transition_s": 0.5},
        {"source": "c", "kind": "picture", "transition": "dip"},
        {"card": {"title": "End"}},
    )
    assert [(c.start, c.end) for c in plan.cuts] == [(0, 3), (2.5, 4.5), (4.5, 7.5), (7.5, 10)]
    assert plan.seconds == 10


def test_a_fade_is_never_longer_than_its_scenes() -> None:
    _, plan = planned({"source": "a", "seconds": 0.5}, {"source": "b", "seconds": 0.5, "transition": "fade", "transition_s": 3})  # fmt: skip
    assert plan.cuts[1].start == pytest.approx(0.2) and plan.cuts[1].mix == pytest.approx(0.3)


def test_dips_and_moves_go_to_blender() -> None:
    params, plan = planned(
        {"source": "c", "kind": "picture"}, {"source": "a", "transition": "dip", "transition_s": 0.6}
    )  # fmt: skip
    first, second = film.job(plan, params, [])["scenes"]
    assert first["move"] == "zoom_in" and second["move"] == "none"
    assert first["dip_out"] == second["dip_in"] == 0.3 and "dip_in" not in first


def test_a_clip_that_is_too_short_is_said_at_once() -> None:
    with pytest.raises(ValidationFailed, match="3 s long"):
        planned({"source": "a", "skip": 5})
    with pytest.raises(ValidationFailed, match="before it starts"):
        planned({"source": "a"}, captions=[{"text": "x", "start": 2, "end": 1}])


@pytest.mark.parametrize("shape", ["wide", "vertical", "square"])
@pytest.mark.parametrize("style", ["bold", "box", "plain"])
@pytest.mark.parametrize("place", ["top", "middle", "bottom"])
def test_a_caption_is_inside_and_large_enough(shape: Any, style: Any, place: Any) -> None:
    width, height = size_of(shape, "normal")
    words = Caption(text="Explore five islands and find every egg", style=style, place=place)
    drawn, px = film.caption(words, width, height)
    rows = np.flatnonzero((drawn[..., 3] > 0.5).any(axis=1))
    columns = np.flatnonzero((drawn[..., 3] > 0.5).any(axis=0))
    assert rows[0] > height * 0.02 and rows[-1] < height * 0.98
    assert columns[0] > width * 0.02 and columns[-1] < width * 0.98
    assert px * 0.7 >= 9
    if shape == "vertical" and place == "bottom":
        assert rows[-1] < height * 0.82  # the buttons of the app are below


def test_what_loses_people_is_said() -> None:
    long = "Explore five islands and find every single egg"
    found = rules(*planned({"source": "a", "seconds": 1, "caption": {"text": long}}, {"source": "b"}))  # fmt: skip
    assert (long, "too short to read") in found and ("sound", "silent") in found
    two = [{"text": "one", "start": 0, "end": 2}, {"text": "two", "start": 1, "end": 3}]
    assert ("two", "two captions at once") in rules(*planned({"source": "a"}, captions=two))
    small = [{"text": "small", "start": 0, "end": 2, "size": 0.02}]
    assert ("small", "too small") in rules(*planned({"source": "a"}, captions=small))
    slow = rules(*planned({"source": "a", "kind": "picture", "seconds": 6}, {"source": "b"}))
    assert ("a", "slow start") in slow
    card = rules(*planned({"card": {"title": "My game"}}, {"source": "b"}))
    assert ("My game", "starts with words") in card
    assert ("a", "mostly cut off") in rules(*planned({"source": "a"}, shape="vertical"))


def test_a_good_film_has_no_findings() -> None:
    it = planned(
        {"source": "a", "seconds": 2, "caption": {"text": "Run!"}, "sound": "whoosh"},
        {"source": "b", "transition": "fade", "caption": {"text": "Find every egg", "style": "box"}},
        {"card": {"title": "Egg Hunt", "subtitle": "Play now"}, "transition": "dip"},
        music={"name": "tune"},
    )  # fmt: skip
    assert rules(*it) == set()


def test_a_black_moment_is_said() -> None:
    params, plan = planned({"source": "a"}, music={"name": "tune"})
    black = draw.empty(32, 18)
    assert [f.rule for f in film.checked(params, plan, [], [(1.0, black)])] == ["black"]


def test_the_moments_to_look_at() -> None:
    _, many = planned(*[{"source": "a", "seconds": 1}] * 20)
    assert len(film.looked_at(many)) == 12
    _, one = planned({"source": "a"})
    moments = [at for at, _ in film.looked_at(one)]
    assert len(moments) == 6 and 0 < moments[0] < moments[-1] < 3
    sheet = film.sheet([(at, draw.empty(90, 160)) for at in moments])
    assert sheet.shape[1] > sheet.shape[0]


@pytest.mark.parametrize("ink", ["#FFFFFF", "#101010"])
def test_a_card_can_be_read(ink: str) -> None:
    card = TitleCard(title="Island Rush", subtitle="Play now", text_color=ink)
    for shape in ("wide", "vertical", "square"):
        width, height = size_of(shape, "normal")  # type: ignore[arg-type]
        drawn = film.card(card, width, height)
        assert drawn.shape == (height, width, 4)
        light = drawn[..., :3].min(axis=2)
        assert np.mean(light > 0.95) > 0.005


def test_what_makes_no_sense_is_refused() -> None:
    with pytest.raises(ValidationError, match="source or a card"):
        FilmScene()
    with pytest.raises(ValidationError, match="needs the name"):
        RenderVideoInput(name="x", move="follow")
    assert all(size % 2 == 0 for q in ("draft", "normal", "high", "full") for size in size_of("wide", q))  # type: ignore[arg-type]  # fmt: skip
