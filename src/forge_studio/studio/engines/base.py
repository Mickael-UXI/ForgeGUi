"""The interface of an engine. The room, the roles and the permissions are not its business."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from forge_studio.studio.reasoning import Level, Levels, Price
from forge_studio.studio.turn import Image, Turn
from forge_studio.tools.registry import ToolDefinition

# Codes of answers that ended although nothing is wrong with the account.
DECLINED = "DECLINED"  # the model does not want to do it; nobody else is asked in its place
UNFINISHED = "UNFINISHED"  # it reached the longest answer it may give


def declines(reason: str | None) -> bool:
    """Whether a service stopped an answer because of what it is about."""
    words = ("content_filter", "content_policy", "policy_violation", "safety", "refusal")
    return reason is not None and any(word in reason for word in words)


@dataclass(frozen=True)
class Brief:
    """Everything the model is told before it starts."""

    instructions: str  # who it is and how to work
    prompt: str  # the conversation so far and what to do now
    tools: list[ToolDefinition]
    model: str | None = None  # None: the account's default
    level: Level = "medium"  # how hard to think, for models that can be told
    pictures: list[Image] = field(default_factory=list)  # that the user attached


@dataclass(frozen=True)
class Thinking:
    model: str | None
    levels: Levels
    price: Price | None = None  # of an API key; a plan has none


class Engine(Protocol):
    async def run(self, brief: Brief, turn: Turn) -> None:
        """Work until the model is done. Raises :class:`AccountError` when the account cannot."""
        ...

    async def models(self) -> list[dict[str, str]]:
        """``[{"id": ..., "name": ...}]`` the account may use; empty when it cannot say."""
        ...

    async def thinking(self, model: str | None) -> Thinking:
        """What the model, or the account's default one, lets the user choose."""
        ...
