"""The backend interface. Tools and services never know which implementation runs a command."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

ProgressCallback = Callable[[float, str], None]


@dataclass
class CommandResult:
    """Real data returned by a command executed inside Blender."""

    command: str
    data: dict[str, Any]
    warnings: list[str] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    artifacts: list[dict[str, Any]] = field(default_factory=list)
    command_version: int = 1


@dataclass
class BackendInfo:
    kind: str  # e.g. "headless-blender-binary" or "headless-bpy-module"
    running: bool
    pid: int | None = None
    blender_version: tuple[int, ...] | None = None
    blender_version_string: str | None = None
    python: str | None = None
    commands: list[str] = field(default_factory=list)
    restarts: int = 0
    uptime_s: float | None = None


RestartHook = Callable[[bool], Awaitable[None]]


class BlenderBackend(ABC):
    """Execute named commands inside Blender and report health."""

    @abstractmethod
    async def start(self) -> None:
        """Start the worker (idempotent)."""

    @abstractmethod
    async def stop(self) -> None:
        """Stop the worker and release every resource (idempotent)."""

    @abstractmethod
    async def execute(
        self,
        command: str,
        params: dict[str, Any] | None = None,
        *,
        timeout_s: float | None = None,
        on_progress: ProgressCallback | None = None,
    ) -> CommandResult:
        """Run one command. Raises a :class:`~forge_studio.errors.ForgeError` on failure."""

    @abstractmethod
    def look_again(self) -> None:
        """Forget which Blender was found, so the next start searches again."""

    @abstractmethod
    async def ping(self) -> dict[str, Any]:
        """Cheap health check that also works while a command is running."""

    @abstractmethod
    def info(self) -> BackendInfo:
        """Describe the current worker without side effects."""

    @abstractmethod
    def add_restart_hook(self, hook: RestartHook) -> None:
        """Register ``await hook(restarted)``, called whenever a fresh worker becomes ready."""
