"""One file for each theme. A new one needs only its file and its line here."""

from __future__ import annotations

from forge_studio.maps.looks import Look
from forge_studio.maps.themes import (
    blossom,
    candy,
    canyon,
    desert,
    dragon,
    haunted,
    jade,
    jungle,
    meadow,
    neon,
    snow,
)

LOOKS: dict[str, Look] = {
    one.LOOK.name: one.LOOK
    for one in (
        dragon,
        meadow,
        jungle,
        candy,
        snow,
        desert,
        haunted,
        neon,
        blossom,
        jade,
        canyon,
    )
}
