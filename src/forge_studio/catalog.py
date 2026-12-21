"""Read-only view of the tool registry: risk, one-line summaries and search.

Every front door that lists tools (the CLI today; schema exporters, profiles and discovery tools
later) uses this module, so a tool is described once, in its ``@forge_tool`` registration.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from typing import Any, Literal

from forge_studio.tools.registry import ToolDefinition, discover_tools

Risk = Literal["read", "write", "destructive", "network", "costly"]
NEEDS_CONFIRMATION: tuple[Risk, ...] = ("destructive", "network", "costly")
_WORD = re.compile(r"[a-z0-9]+")
_STOP_WORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "as",
        "at",
        "by",
        "for",
        "forge",
        "from",
        "i",
        "in",
        "into",
        "is",
        "it",
        "make",
        "me",
        "my",
        "of",
        "on",
        "or",
        "so",
        "that",
        "the",
        "this",
        "to",
        "with",
    ]
)
_NAME_WEIGHT, _TITLE_WEIGHT, _GROUP_WEIGHT, _TEXT_WEIGHT = 6, 4, 3, 1


@dataclass(frozen=True)
class ToolInfo:
    name: str
    title: str
    category: str
    summary: str
    risk: Risk
    needs_blender: bool
    engine: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def risk_of(definition: ToolDefinition) -> Risk:
    """The most serious thing the tool can do, from its honest MCP annotations."""
    if definition.engine == "ai":
        return "costly"
    if definition.hints.open_world:
        return "network"
    if definition.hints.read_only:
        return "read"
    return "destructive" if definition.hints.destructive else "write"


def describe(definition: ToolDefinition) -> ToolInfo:
    return ToolInfo(
        name=definition.name,
        title=definition.title,
        category=definition.group,
        summary=definition.description.splitlines()[0],
        risk=risk_of(definition),
        needs_blender=definition.requires_blender,
        engine=definition.engine,
    )


@lru_cache(maxsize=1)
def _by_name() -> dict[str, ToolDefinition]:
    return {definition.name: definition for definition in discover_tools()}


def get_tool(name: str) -> ToolDefinition | None:
    """Look up ``forge_bevel_edges``; the ``forge_`` prefix and dashes are optional for people."""
    wanted = name.strip().lower().replace("-", "_")
    tools = _by_name()
    return tools.get(wanted) or tools.get(f"forge_{wanted}")


def all_tools() -> list[ToolDefinition]:
    return list(_by_name().values())


def categories() -> list[str]:
    return sorted({definition.group for definition in all_tools()})


def _stem(word: str) -> str:
    """Enough stemming for tool search: plural and -ing/-ed forms meet their base word."""
    for suffix in ("ing", "es", "ed", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)].rstrip("e")
    return word.rstrip("e") if len(word) > 4 else word


def _stems(text: str) -> set[str]:
    words = _WORD.findall(text.lower().replace("_", " "))
    return {_stem(word) for word in words if word not in _STOP_WORDS}


def search_tools(query: str, limit: int = 10) -> list[tuple[ToolInfo, int]]:
    """Deterministic keyword search; best score first, then by name."""
    terms = _stems(query)
    scored: list[tuple[ToolInfo, int]] = []
    for definition in all_tools():
        fields = (
            (_stems(definition.name), _NAME_WEIGHT),
            (_stems(definition.title), _TITLE_WEIGHT),
            (_stems(definition.group), _GROUP_WEIGHT),
            (_stems(definition.description), _TEXT_WEIGHT),
        )
        score = sum(weight * len(terms & words) for words, weight in fields)
        if score:
            scored.append((describe(definition), score))
    scored.sort(key=lambda pair: (-pair[1], pair[0].name))
    return scored[:limit]
