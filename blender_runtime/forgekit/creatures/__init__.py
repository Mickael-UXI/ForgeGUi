"""Ready creatures. Each module has build(), which gives a Creature. The list is fixed: a name never reaches import."""

from __future__ import annotations

import importlib
from typing import Any

NAMES = (
    "teju_jagua", "boi_bumba", "root_beast", "eclipse_jaguar", "mapinguari", "boitata", "cowboy_outfit", "lily_dragon",
    "maned_wolf", "armadillo", "macaw", "golden_tamarin", "pink_dolphin", "anteater", "capybara", "cordel_hero",
    "island_caiman",
)  # fmt: skip


def build(name: str) -> Any:
    if name not in NAMES:
        raise KeyError(name)
    return importlib.import_module("%s.%s" % (__name__, name)).build()
