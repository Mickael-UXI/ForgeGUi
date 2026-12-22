"""What a film needs before Blender puts it together: times, captions as pictures, and checks."""

from __future__ import annotations

import itertools
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from forge_studio.errors import ValidationFailed
from forge_studio.media import draw, poster
from forge_studio.media.draw import Pixels, color_of
from forge_studio.models.video import Caption, EditVideoInput, FilmScene, TitleCard, size_of

PICTURE_S, CARD_S = 3.0, 2.5
READ_PER_S = 15.0  # letters that most people read in a second while they also look at a picture
SHEET_WIDE = 300


@dataclass
class Source:
    """A file that a scene shows, and how long and large it is."""

    path: Path
    kind: str  # "image" or "movie"
    width: int
    height: int
    seconds: float | None = None
    words: bool = False  # it has words of its own, such as a thumbnail


@dataclass
class Cut:
    """One scene with its times in the film."""

    scene: FilmScene
    source: Source
    label: str
    start: float
    end: float
    mix: float


@dataclass
class Plan:
    width: int
    height: int
    cuts: list[Cut]
    captions: list[tuple[Caption, float, float]] = field(default_factory=list)

    @property
    def seconds(self) -> float:
        return self.cuts[-1].end


Find = Callable[[FilmScene], Source]


def card(one: TitleCard, width: int, height: int) -> Pixels:
    unit = min(width, height) / height
    ink = color_of(one.text_color)
    back = poster.Back(one.background, color_of(one.color), color_of(one.second_color), y=0.45)
    dark: draw.Color | None = (0.04, 0.04, 0.08)
    if draw.contrast(ink, (0.04, 0.04, 0.08)) < 3:
        dark = (1.0, 1.0, 1.0)
    words = [poster.Words(one.title, y=0.45 if one.subtitle else 0.5, size=0.17 * unit, color=ink, outline=dark, width=0.86)]  # fmt: skip
    if one.subtitle:
        words.append(poster.Words(one.subtitle, y=0.45 + 0.19 * unit, size=0.07 * unit, color=ink, outline=dark, font="Fredoka", width=0.8))  # fmt: skip
    out, _, _ = poster.painted(poster.Poster(width, height, "", back, words=words, vignette=0.4))
    return out


def caption(one: Caption, width: int, height: int) -> tuple[Pixels, float]:
    """A clear picture of the size of the film with the words in their place, and their size."""
    short = min(width, height)
    size = one.size or {"bold": 0.12, "box": 0.075, "plain": 0.06}[one.style]
    tall = height > width
    # In a vertical film the lowest fifth is under the buttons and the text of the app.
    y = {"top": 0.13, "middle": 0.5, "bottom": 0.72 if tall else 0.86}[one.place]
    ink = color_of(one.color)
    dark = (0.05, 0.05, 0.09) if draw.brightness(ink) > 0.2 else (1.0, 1.0, 1.0)
    words = poster.Words(
        one.text, y=y, size=size * short / height, color=ink, width=0.84,
        font="LilitaOne" if one.style == "bold" else "Inter",
        outline=None if one.style == "box" else dark, box=dark if one.style == "box" else None,
    )  # fmt: skip
    made, px, around = poster.words(words, width, height)
    out = draw.empty(width, height)
    top = round(y * height - made.shape[0] / 2)
    # What was added around the letters is empty, except for the outline.
    edge = round(height * 0.04) - around + round(px * 0.25)
    low = height - made.shape[0] - edge
    if tall and one.place == "bottom":
        low = round(height * 0.8) + around - made.shape[0]
    top = max(edge, min(top, low))
    draw.over(out, made, round(width / 2 - made.shape[1] / 2), top)
    return out, px


def planned(params: EditVideoInput, find: Find) -> Plan:
    """The same sums as in Blender, so that captions stand where the scenes are."""
    width, height = size_of(params.shape, params.quality)
    cuts: list[Cut] = []
    at = 0.0
    for index, scene in enumerate(params.scenes):
        source = find(scene)
        label = scene.source or (scene.card.title if scene.card else "")
        if source.kind == "movie":
            has = (source.seconds or 0.0) - scene.skip
            if has < 0.1:
                raise ValidationFailed(
                    f"scene {index + 1}: '{label}' is {source.seconds:g} s long and skip is {scene.skip:g}."
                )
            length = min(scene.seconds or has, has)
        else:
            length = scene.seconds or (CARD_S if scene.card else PICTURE_S)
        mix = 0.0
        if index and scene.transition == "fade":
            before = cuts[-1].end - cuts[-1].start
            mix = min(scene.transition_s, length * 0.6, before * 0.6)
        at = max(0.0, at - mix)
        length = round(length * params.rate) / params.rate
        cuts.append(Cut(scene, source, label, at, at + length, mix))
        at += length
    plan = Plan(width, height, cuts)
    for index, cut in enumerate(cuts):
        if cut.scene.caption:
            last = cuts[index + 1].start if index + 1 < len(cuts) else cut.end
            plan.captions.append((cut.scene.caption, cut.start + cut.mix * 0.5, last))
    for one in params.captions:
        if one.end <= one.start:
            raise ValidationFailed(f"the caption '{one.text}' ends before it starts.")
        plan.captions.append((one, one.start, one.end))
    return plan


def looked_at(plan: Plan) -> list[tuple[float, str]]:
    """The moments that are shown to an agent: the middle of each scene, up to twelve."""
    cuts = plan.cuts
    if len(cuts) > 12:
        cuts = [cuts[round(i * (len(cuts) - 1) / 11)] for i in range(12)]
    if len(cuts) >= 3:
        return [((c.start + c.mix + c.end) / 2, c.label) for c in cuts]
    # Few scenes: several moments of each one.
    each = 6 // len(cuts)
    return [
        (c.start + (c.end - c.start) * (i + 0.5) / each, c.label) for c in cuts for i in range(each)
    ]


def sheet(stills: list[tuple[float, Pixels]]) -> Pixels:
    """Moments of a film next to each other, each one with its second."""
    high = round(SHEET_WIDE * stills[0][1].shape[0] / stills[0][1].shape[1])
    wide = SHEET_WIDE
    if high > wide:
        wide, high = 200, round(high * 200 / wide)
    columns = min(len(stills), 6 if wide < 300 else 4 if len(stills) > 6 else 3)
    rows = -(-len(stills) // columns)
    gap = 6
    out = draw.empty(columns * (wide + gap) + gap, rows * (high + gap) + gap)
    out[...] = (0.07, 0.07, 0.09, 1)
    for index, (at, picture) in enumerate(stills):
        x, y = gap + index % columns * (wide + gap), gap + index // columns * (high + gap)
        draw.over(out, draw.resized(picture, wide, high), x, y)
        for color, stroke in (((0.0, 0.0, 0.0), 3), ((1.0, 1.0, 1.0), 0)):
            draw.write(out, color, f"{at:.1f} s", "Inter", 15, x + 8, y + 5, stroke=stroke)
    return out


def checked(
    params: EditVideoInput, plan: Plan, sizes: list[float], stills: list[tuple[float, Pixels]]
) -> list[poster.Finding]:
    """What tires or loses people who watch it. Measured, except where a rule of thumb is named."""
    out: list[poster.Finding] = []
    phone = 360 / min(plan.width, plan.height)  # a phone's shorter side, in points
    for (one, start, end), px in zip(plan.captions, sizes, strict=True):
        need = max(1.0, len(one.text) / READ_PER_S)
        shown = min(end, plan.seconds) - start
        if shown < need - 0.05:
            out.append(poster.Finding("wrong", one.text, "too short to read", f"it is shown for {max(shown, 0):.1f} s and takes about {need:.1f} s to read"))  # fmt: skip
        if px * 0.7 * phone < 9:
            out.append(poster.Finding("wrong", one.text, "too small", f"its capitals are {px * 0.7 * phone:.0f} points high on a phone; 9 is the least"))  # fmt: skip
        if len(one.text.split()) > 9:
            out.append(poster.Finding("look", one.text, "many words", "people look at the picture and read 3 to 6 words; the rest is lost"))  # fmt: skip
    timed = sorted(plan.captions, key=lambda c: c[1])
    for (a, _, end), (b, start, _) in itertools.pairwise(timed):
        if start < end - 0.05 and a.place == b.place:
            out.append(poster.Finding("wrong", b.text, "two captions at once", f"it lies on '{a.text}'"))  # fmt: skip
    for cut in plan.cuts:
        if cut.scene.caption and (cut.source.words or cut.scene.card):
            out.append(poster.Finding("look", cut.scene.caption.text, "words on words", f"'{cut.label}' has words of its own; leave the caption out or show a render without them"))  # fmt: skip
    first = plan.cuts[0]
    if len(plan.cuts) > 1 and first.end - first.start > 4:
        out.append(poster.Finding("look", first.label, "slow start", f"the first scene lasts {first.end - first.start:.1f} s; many people have left by then, so show the best moment within 2 or 3"))  # fmt: skip
    if first.scene.card and len(plan.cuts) > 1:
        out.append(poster.Finding("look", first.label, "starts with words", "begin with the game itself and put the title after it"))  # fmt: skip
    for cut in plan.cuts:
        scale = max(plan.width / cut.source.width, plan.height / cut.source.height)
        if cut.scene.fit == "cover" and scale > 1.8:
            out.append(poster.Finding("look", cut.label, "soft picture", f"it is {cut.source.width}x{cut.source.height} and shown {scale:.1f} times larger; render it with more pixels"))  # fmt: skip
        seen = min(plan.width / cut.source.width, plan.height / cut.source.height) / scale
        if cut.scene.fit == "cover" and seen < 0.5:
            out.append(poster.Finding("look", cut.label, "mostly cut off", f"only {seen:.0%} of it fits into this shape; render it as {params.shape}"))  # fmt: skip
    if not params.music and not params.sounds and not any(s.sound for s in params.scenes):
        out.append(poster.Finding("look", "sound", "silent", "it has no music and no sounds; forge_create_music makes a tune"))  # fmt: skip
    if plan.seconds > 60:
        out.append(poster.Finding("look", "length", "long", f"{plan.seconds:.0f} s; trailers of games are usually 15 to 45"))  # fmt: skip
    for at, picture in stills:
        if float(np.max(picture[..., :3])) < 0.06:
            out.append(poster.Finding("wrong", f"{at:.1f} s", "black", "nothing can be seen at this moment"))  # fmt: skip
    return out


def job(plan: Plan, params: EditVideoInput, overlays: list[Path]) -> dict[str, Any]:
    """What ``video.edit`` is asked for, except for the files that it writes."""
    scenes = []
    for cut in plan.cuts:
        still = cut.source.kind == "image"
        scenes.append(
            {
                "path": str(cut.source.path), "kind": cut.source.kind, "seconds": cut.end - cut.start,
                "skip": cut.scene.skip, "fit": cut.scene.fit, "mix": cut.mix,
                "move": cut.scene.move or ("zoom_in" if still and not cut.scene.card else "none"),
                "dip": 0.0,
            }
        )  # fmt: skip
    for index, cut in enumerate(plan.cuts):
        if index and cut.scene.transition == "dip":
            scenes[index]["dip_in"] = scenes[index - 1]["dip_out"] = cut.scene.transition_s / 2
    return {
        "width": plan.width, "height": plan.height, "rate": params.rate, "scenes": scenes,
        "overlays": [
            {"path": str(path), "from": start, "to": end, "fade": 0.15}
            for path, (_, start, end) in zip(overlays, plan.captions, strict=True)
        ],
    }  # fmt: skip
