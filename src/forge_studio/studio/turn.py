"""One agent's turn: what an engine reports into, and the limits that end it."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from forge_studio.studio.conversations import ActionPart, Message, TextPart
from forge_studio.studio.events import EventHub
from forge_studio.studio.limits import LimitBook, Window


@dataclass
class Image:
    mime: str
    data: bytes


@dataclass
class ToolOutcome:
    """What the model is told about its call."""

    text: str
    ok: bool = True
    images: list[Image] = field(default_factory=list)


@dataclass
class RunScope:
    """What all turns of one run share."""

    max_tokens: int
    used: int = 0
    allow_edits: bool = False  # the user said yes to every edit of this run
    going: asyncio.Event = field(default_factory=asyncio.Event)  # not set: the user paused it

    def __post_init__(self) -> None:
        self.going.set()

    @property
    def spent(self) -> bool:
        return self.used >= self.max_tokens


class Turn:
    """Engines write text here and ask for tools here; everything else is not their business."""

    def __init__(
        self,
        message: Message,
        hub: EventHub,
        scope: RunScope,
        *,
        tools: frozenset[str],
        max_steps: int,
        run_tool: Callable[[Turn, str, dict[str, object]], Awaitable[ToolOutcome]],
        book: LimitBook,
    ) -> None:
        self.message = message
        self.tools = tools  # names; anything else is refused
        self.max_steps = max_steps
        self.steps = 0
        self.scope = scope
        self.ended = asyncio.Event()  # a limit was reached: the engine must be stopped
        self.end_reason: str | None = None
        self._hub = hub
        self._run_tool = run_tool
        self._book = book

    # --- text -----------------------------------------------------------------------------

    def add_text(self, delta: str) -> None:
        if not delta:
            return
        parts = self.message.parts
        if not parts or not isinstance(parts[-1], TextPart):
            parts.append(TextPart())
        last = parts[-1]
        assert isinstance(last, TextPart)
        last.text += delta
        self._hub.publish("text", message=self.message.id, part=len(parts) - 1, delta=delta)

    def break_text(self) -> None:
        """The next text is a new paragraph (a model started another answer)."""
        parts = self.message.parts
        if parts and isinstance(parts[-1], TextPart) and parts[-1].text.strip():
            self.add_text("\n\n")

    # --- tools ----------------------------------------------------------------------------

    async def call_tool(self, name: str, arguments: dict[str, object]) -> ToolOutcome:
        await self.scope.going.wait()
        self.steps += 1
        if self.steps > self.max_steps:
            if self.steps > self.max_steps + 2:  # it was told and goes on anyway
                self.end(f"The agent made {self.max_steps} tool calls, the most one turn may have.")
            return ToolOutcome(
                "You have used every tool call of this turn. Do not call tools any more: say what "
                "is done and what is missing.",
                ok=False,
            )
        return await self._run_tool(self, name, arguments)

    def show_action(self, action: ActionPart) -> None:
        """Add the action, or send its new state."""
        parts = self.message.parts
        if action not in parts:
            parts.append(action)
        self._hub.publish(
            "action", message=self.message.id, part=parts.index(action), action=action.model_dump()
        )

    # --- limits ---------------------------------------------------------------------------

    def add_usage(self, input_tokens: int, output_tokens: int) -> None:
        usage = self.message.usage
        usage.input_tokens += input_tokens
        usage.output_tokens += output_tokens
        self.scope.used += input_tokens + output_tokens
        self._book.used(self.message.author, input_tokens, output_tokens)
        self._hub.publish("usage", message=self.message.id, usage=usage.model_dump())
        if self.scope.spent:
            self.end(f"This run used its limit of {self.scope.max_tokens:,} tokens.")

    def tell_limits(self, windows: list[Window]) -> None:
        """What the provider says is left."""
        self._book.told(self.message.author, windows)

    def end(self, reason: str) -> None:
        self.end_reason = self.end_reason or reason
        self.ended.set()
