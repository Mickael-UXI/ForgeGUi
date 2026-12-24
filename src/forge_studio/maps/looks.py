"""The themes: which colours a map has, what grows there and what one remembers it by."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from forge_studio.maps import marks, plants
from forge_studio.maps.parts import Paint, Part

if TYPE_CHECKING:
    from forge_studio.maps.kit import Maker

Mark = Callable[["Look"], list[Part]]


def _m(*colors: str) -> tuple[Paint, ...]:
    """Paints from words such as "#112233" or "#112233 glow"."""
    made = []
    for one in colors:
        color, _, finish = one.partition(" ")
        made.append(Paint(color, finish or "matt"))  # type: ignore[arg-type]
    return tuple(made)


@dataclass(frozen=True)
class Look:
    name: str
    about: str
    light: str  # the look of forge_render_preview that fits
    ground: tuple[Paint, ...]  # two near tones
    cap: tuple[Paint, ...]  # what lies on top of cliffs, and what hangs over their edge
    earth: tuple[Paint, ...]  # three tones of the cliffs
    path: tuple[Paint, ...]  # two near tones
    trim: Paint
    belt: tuple[Paint, ...]  # the carpet and its arrows
    stone: tuple[Paint, ...]  # walls: light, middle, dark
    wood: tuple[Paint, ...]
    leaf: tuple[Paint, ...]  # three tones
    bloom: tuple[Paint, ...]  # flowers and other small colours
    glow: tuple[Paint, ...]  # lamps, and what else shines
    sea: tuple[Paint, ...]  # around the island, and where it touches the rock
    bone: tuple[Paint, ...]  # what portals and arches are made of: light, shade, dark
    trees: tuple[Maker, ...]
    bushes: tuple[Maker, ...]
    herbs: tuple[Maker, ...]
    lamp: Mark
    portal: Mark  # the belt comes out of it, 20 studs wide and 14 high
    arch: Mark  # stands over the belt
    prize: Mark  # in the middle of the square
    mountain: Mark  # behind everything


LOOKS: dict[str, Look] = {
    look.name: look
    for look in (
        Look(
            "dragon", "dark volcano land with lava, bones, eggs and embers", "sunset",
            ground=_m("#5B4C68", "#655574"), cap=_m("#C2553B", "#9E3F33"),
            earth=_m("#443850", "#4F425C", "#3A3045"), path=_m("#D2B08C", "#C19C79"),
            trim=Paint("#FFC83D"), belt=_m("#D1263A", "#FF6B5E"),
            stone=_m("#EADFF0", "#B9A8C6", "#75648A"), wood=_m("#8F5636", "#70402A"),
            leaf=_m("#FF8F2E", "#E9542C", "#FFC544"), bloom=_m("#FFB12B glow", "#B26BFF glow", "#FF5C7A"),
            glow=_m("#FFB12B glow", "#A566FF glow"), sea=_m("#FF5414 glow", "#FFB53A glow"),
            bone=_m("#F5E9D2", "#DCC9A8", "#241A2B"),
            trees=(plants.ember_tree, plants.crystals), bushes=(plants.boulder, plants.ember_bush, plants.nest),
            herbs=(plants.embers, plants.bones, plants.pebbles),
            lamp=marks.torch, portal=marks.skull, arch=marks.ribs, prize=marks.dragon_egg,
            mountain=marks.volcano,
        ),
    )
}  # fmt: skip
