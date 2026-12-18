"""Forge Blender runtime: pure-``bpy`` command implementations executed inside Blender.

This package must never import ``forge_studio``. It receives plain JSON commands over a
local socket and returns plain JSON results, which keeps it testable inside headless Blender
without installing the MCP server. It must also stay importable on Python 3.10 (the version
bundled with Blender 4.0), so avoid ``tomllib``, ``StrEnum`` and ``datetime.UTC`` here.
"""

from __future__ import annotations

PROTOCOL_VERSION = 1
RUNTIME_VERSION = "0.1.0"
