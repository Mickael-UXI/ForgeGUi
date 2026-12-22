"""Thumbnails, from a request to the picture."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any

from forge_studio.media import draw, poster
from forge_studio.media.draw import Color, color_of, hex_of
from forge_studio.models.picture import CreateThumbnailInput, PosterText

Finder = Callable[[str], draw.Pixels]


@dataclass
class Made:
    picture: draw.Pixels
    small: draw.Pixels
    findings: list[poster.Finding]
    placed: list[dict[str, Any]]
    plan: poster.Poster


def _color(value: str | None, before: Color | None) -> Color | None:
    """None keeps what the template says, 'none' takes it away."""
    return before if value is None else None if value == "none" else color_of(value)


def _given(params: Any, *names: str) -> dict[str, Any]:
    return {n: getattr(params, n) for n in names if getattr(params, n) is not None}


def laid_out(params: CreateThumbnailInput, find: Finder, shrink: int = 1) -> poster.Poster:
    width, height = (side // shrink for side in poster.FORMATS[params.format])
    base = poster.layout(params.template, width / height)

    given = params.background
    back = replace(
        base.back, blur=given.blur, dark=given.dark, **_given(given, "kind"),
        top=color_of(given.color) if given.color else base.back.top, low=color_of(given.second_color) if given.second_color else base.back.low,
        picture=find(given.picture) if given.picture else None,
    )  # fmt: skip

    subjects = []
    for index, one in enumerate(params.subjects):
        slot = base.subjects[index] if index < len(base.subjects) else {}
        made = poster.Subject(find(one.picture), one.picture, **slot)
        subjects.append(
            replace(
                made, **_given(one, "x", "y", "height", "flip", "tilt"),
                outline=_color(one.outline, made.outline), glow=_color(one.glow, made.glow),
                front=one.front, opacity=one.opacity,
            )
        )  # fmt: skip
    if subjects and params.template in ("hero", "reward", "horror", "icon"):
        back = replace(back, x=subjects[0].x, y=subjects[0].y)

    texts = list(params.texts)
    if not texts:
        if params.template == "versus":
            texts.append(PosterText(text="VS", role="vs"))
        if params.title:
            texts.append(PosterText(text=params.title, role="title"))
        if params.subtitle:
            texts.append(PosterText(text=params.subtitle, role="label"))
    words = []
    free = [r for r in base.words if r not in {t.role for t in texts}]
    for index, text in enumerate(texts):
        role = text.role or (free.pop(0) if free else None)
        slot = base.words.get(role or "", {"size": 0.1, "y": 0.2 + 0.14 * index})
        w = poster.Words(text.text, **slot)
        words.append(
            replace(
                w, **_given(text, "x", "y", "size", "font", "tilt", "width"),
                free=text.x is not None or text.y is not None,
                color=color_of(text.color) if text.color else w.color,
                # A colour of one's own does not run into the template's.
                low=_color(text.low_color, None if text.color else w.low),
                outline=_color(text.outline, w.outline), box=_color(text.box, w.box),
            )
        )  # fmt: skip

    marks = [
        poster.Mark(m.kind, m.x, m.y, m.size, color_of(m.color), m.to_x, m.to_y)
        for m in params.marks or []
    ]
    pair = params.template != "before_after" or len(subjects) > 1
    return poster.Poster(
        width, height, params.format, back, subjects, words,
        marks=marks if params.marks is not None else list(base.marks) if pair else [],
        effects=list(base.effects if params.effects is None else params.effects),
        vignette=base.vignette if params.vignette is None else params.vignette, seed=params.seed,
    )  # fmt: skip


def made(params: CreateThumbnailInput, find: Finder, shrink: int = 1) -> Made:
    """``shrink`` is for looking while one works on it: half the size takes a quarter of the time."""
    plan = laid_out(params, find, shrink)
    picture, placed, before = poster.painted(plan)
    for one in placed:
        if one.kind == "subject":
            one.info["scale"] = round(one.info["scale"] * shrink, 2)
    places = [
        {
            "kind": p.kind, "name": p.name, "at": p.info["at"],
            "box": [round(v / (plan.width if i % 2 == 0 else plan.height), 3) for i, v in enumerate(p.box)],
        }
        for p in placed
    ]  # fmt: skip
    return Made(
        picture, poster.in_a_list(plan, picture), poster.checked(plan, placed, before), places, plan
    )


def settled(plan: poster.Poster) -> dict[str, Any]:
    """What the template and the request came to, for the handles of the app."""

    def said(color: Color | None) -> str:
        return "none" if color is None else hex_of(color)

    return {
        "subjects": [
            {"x": s.x, "y": s.y, "height": s.height, "tilt": s.tilt, "flip": s.flip, "outline": said(s.outline), "glow": said(s.glow)}
            for s in plan.subjects
        ],
        "words": [
            {"x": w.x, "y": w.y, "size": w.size, "tilt": w.tilt, "font": w.font, "color": said(w.color), "outline": said(w.outline)}
            for w in plan.words
        ],
        "marks": [
            {"kind": m.kind, "x": m.x, "y": m.y, "to_x": m.to_x, "to_y": m.to_y, "size": m.size, "color": said(m.color)}
            for m in plan.marks
        ],
        "back": {"kind": plan.back.kind, "color": said(plan.back.top), "second_color": said(plan.back.low)},
        "effects": plan.effects, "vignette": plan.vignette, "width": plan.width, "height": plan.height,
    }  # fmt: skip
