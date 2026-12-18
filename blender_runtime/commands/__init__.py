"""Importing this package registers every command with the registry."""

from __future__ import annotations

from blender_runtime.commands import (  # noqa: F401
    export,
    inspection,
    meshops,
    modeling,
    modifiers,
    objectops,
    render,
    scene,
    uv,
)
