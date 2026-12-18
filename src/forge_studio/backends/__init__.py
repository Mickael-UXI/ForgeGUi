"""Blender backends: one interface, swappable implementations."""

from __future__ import annotations

from forge_studio.backends.base import BackendInfo, BlenderBackend, CommandResult

__all__ = ["BackendInfo", "BlenderBackend", "CommandResult"]
