"""The interface of an engine. The room, the roles and the permissions are not its business."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from forge_studio.studio.turn import Turn
from forge_studio.tools.registry import ToolDefinition


@dataclass(frozen=True)
class Brief:
    """Everything the model is told before it starts."""

    instructions: str  # who it is and how to work
    prompt: str  # the conversation so far and what to do now
    tools: list[ToolDefinition]
    model: str | None = None  # None: the account's default


class Engine(Protocol):
    async def run(self, brief: Brief, turn: Turn) -> None:
        """Work until the model is done. Raises :class:`AccountError` when the account cannot."""
        ...

    async def models(self) -> list[dict[str, str]]:
        """``[{"id": ..., "name": ...}]`` the account may use; empty when it cannot say."""
        ...
