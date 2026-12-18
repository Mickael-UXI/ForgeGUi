"""Importing this package registers every command with the registry."""

from __future__ import annotations

from blender_runtime.commands import (  # noqa: F401
    bake,
    export,
    inspection,
    materials,
    matgraph,
    meshops,
    modeling,
    modifiers,
    objectops,
    qc,
    render,
    scene,
    uv,
)
