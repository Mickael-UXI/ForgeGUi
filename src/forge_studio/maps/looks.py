"""What a theme has to say: colours, what grows there, and what one remembers it by."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from forge_studio.maps.parts import Paint, Part

if TYPE_CHECKING:
    from forge_studio.maps.kit import Maker

Mark = Callable[["Look"], list[Part]]


def paints(*colors: str) -> tuple[Paint, ...]:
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
    adrift: Literal["rocks", "plates"] = "rocks"  # what lies in the sea
