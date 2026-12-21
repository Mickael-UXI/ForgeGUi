"""Tool registry. No MCP SDK imports here: tools are plain async functions plus metadata.

Adding a tool = one new module in ``forge_studio/tools`` decorated with :func:`forge_tool`
(auto-discovered, so no registry line) and one test. The MCP adapter turns each definition into
an MCP tool, so the SDK can change without touching any tool.
"""

from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel

from forge_studio.models.common import ToolOutput, ToolResult

if TYPE_CHECKING:
    from forge_studio.context import AppContext

ReportFn = Callable[[float, str], Awaitable[None]]


LOCAL_CLIENT = "local"  # stdio, the CLI and loopback HTTP; the gateway names its callers


async def _noop_report(fraction: float, message: str) -> None:
    return None


@dataclass
class ToolCallContext:
    """Per-call context handed to handlers."""

    correlation_id: str
    report: ReportFn = _noop_report
    client: str = LOCAL_CLIENT


@dataclass(frozen=True)
class ToolCallEvent:
    """One finished call, for the audit log. Arguments are left out on purpose."""

    client: str
    tool: str
    outcome: str
    duration_ms: float
    correlation_id: str


@dataclass(frozen=True)
class ToolHints:
    """MCP tool annotations. Be honest: they guide client confirmation UX."""

    read_only: bool = False
    destructive: bool = False
    idempotent: bool = False
    open_world: bool = False


Handler = Callable[["AppContext", Any, ToolCallContext], Awaitable[ToolOutput[Any]]]


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    title: str
    group: str
    description: str
    input_model: type[BaseModel]
    data_model: type[BaseModel]
    handler: Handler
    hints: ToolHints
    engine: str = "none"
    requires_blender: bool = False
    example: dict[str, Any] = field(default_factory=dict)

    @property
    def result_model(self) -> type[BaseModel]:
        return ToolResult[self.data_model]  # type: ignore[name-defined]


_TOOLS: dict[str, ToolDefinition] = {}

ENGINE_TEXT = {
    "none": "No 3D generation happens (bookkeeping/inspection only).",
    "procedural": "Procedural generation: deterministic Blender geometry, no AI involved.",
    "ai": "AI generation via an external provider; may cost money. Requires confirmation.",
}
UNITS_TEXT = "Units: metres, Z-up (Blender); angles in degrees."


def compose_description(what: str, when: str, returns: str, engine: str, units: bool) -> str:
    parts = [
        what.strip(),
        f"Engine: {ENGINE_TEXT[engine]}",
        f"When to use: {when.strip()}",
        f"Returns: {returns.strip()}",
    ]
    if units:
        parts.append(UNITS_TEXT)
    return "\n".join(parts)


def forge_tool(
    *,
    name: str,
    title: str,
    group: str,
    what: str,
    when: str,
    returns: str,
    input_model: type[BaseModel],
    data_model: type[BaseModel],
    hints: ToolHints,
    engine: str = "none",
    requires_blender: bool = False,
    units: bool = False,
    example: dict[str, Any] | None = None,
) -> Callable[[Handler], Handler]:
    """Register ``handler(app, params, ctx) -> ToolOutput`` as the MCP tool ``name``."""

    def decorator(handler: Handler) -> Handler:
        if name in _TOOLS:
            raise RuntimeError(f"duplicate tool name: {name}")
        if not name.startswith("forge_"):
            raise RuntimeError(f"tool names must start with 'forge_': {name}")
        _TOOLS[name] = ToolDefinition(
            name=name, title=title, group=group,
            description=compose_description(what, when, returns, engine, units),
            input_model=input_model, data_model=data_model, handler=handler, hints=hints,
            engine=engine, requires_blender=requires_blender, example=example or {},
        )  # fmt: skip
        return handler

    return decorator


def discover_tools() -> list[ToolDefinition]:
    """Import every module in ``forge_studio.tools`` and return the registered tools, sorted."""
    package = importlib.import_module("forge_studio.tools")
    for module in pkgutil.iter_modules(package.__path__):
        if not module.name.startswith("_") and module.name not in {"registry", "runner"}:
            importlib.import_module(f"forge_studio.tools.{module.name}")
    return sorted(_TOOLS.values(), key=lambda t: t.name)
