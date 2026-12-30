"""Maps for games: bases to steal from, zones, plots, stages, arenas, lanes. Plans only; see
``parts``."""

from __future__ import annotations

from forge_studio.maps.arena import arena
from forge_studio.maps.kit import Kit, Wish
from forge_studio.maps.lane import lane
from forge_studio.maps.obby import obby
from forge_studio.maps.parts import Plan
from forge_studio.maps.simulator import simulator
from forge_studio.maps.steal import steal
from forge_studio.maps.themes import LOOKS
from forge_studio.maps.tycoon import tycoon

_MAKERS = {
    "steal": steal,
    "simulator": simulator,
    "tycoon": tycoon,
    "obby": obby,
    "arena": arena,
    "lane": lane,
}
GAMES = tuple(_MAKERS)
THEMES = tuple(LOOKS)
__all__ = ["GAMES", "THEMES", "Plan", "Wish", "plan_map"]


def plan_map(wish: Wish) -> Plan:
    """What is where in the map that is wished for. The same wish gives the same map."""
    return _MAKERS[wish.game](Kit(wish, LOOKS[wish.theme]))
