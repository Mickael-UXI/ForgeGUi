"""Small helpers shared by Blender-backed tests."""

from __future__ import annotations

from typing import Any

from forge_studio.context import AppContext
from forge_studio.tools.registry import discover_tools
from forge_studio.tools.runner import run_tool

_BY_NAME = {t.name: t for t in discover_tools()}


async def call(app: AppContext, tool: str, **arguments: Any) -> Any:
    """Run a registered tool exactly as the MCP adapter does and return the envelope."""
    definition = _BY_NAME[tool]
    return await run_tool(definition, app, definition.input_model(**arguments))


def tool_names() -> set[str]:
    return set(_BY_NAME)
