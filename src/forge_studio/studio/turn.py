"""One agent's turn: what an engine reports into, and the limits that end it."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field

from forge_studio.profiles import DISPATCHER
from forge_studio.studio.conversations import ActionPart, Message, TextPart
from forge_studio.studio.events import EventHub
from forge_studio.studio.limits import LimitBook, Window, worth
from forge_studio.tools.registry import ToolDefinition

# After this many tokens a fresh request goes on with the work. It reads less, so it costs less,
# and models lose the thread long before their limit.
MOST_READ = 120_000
# Calls in a row that failed or only repeated earlier ones: then it is told, then it is stopped.
CIRCLE_TOLD, CIRCLE_ENDED = 8, 15
CIRCLE_NOTE = (
    "\n\n[Your last {number} calls failed or repeated earlier ones. Try another way, or stop and "
    "tell the user what is missing.]"
)
WAITING = frozenset(["forge_get_job_status", "forge_list_jobs"])  # to ask again is to wait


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
        tools: Iterable[ToolDefinition],
        max_steps: int | None,
        run_tool: Callable[[Turn, str, dict[str, object]], Awaitable[ToolOutcome]],
        book: LimitBook,
        show: Callable[[], None] = lambda: None,
    ) -> None:
        self.message = message
        self._show = show  # the whole message, when not only something new came to its end
        self.heard = False  # whether the service said anything in this turn
        self._began = (
            0,
            0,
        )  # where its newest answer begins: a part, and a letter in the one before
        self.tools = {tool.name: tool for tool in tools}  # what the model is shown
        self.takes_more = False  # whether the engine can show it more during the turn
        self.max_steps = max_steps  # None: it works until it is done
        self.steps = 0
        self.scope = scope
        self.ended = asyncio.Event()  # a limit was reached: the engine must be stopped
        self.end_reason: str | None = None
        self.read = 0  # tokens of the newest request
        self._answers = 0  # of the model, so far
        self._refused_in: int | None = None  # the answer that asked for more calls than allowed
        self._made: set[int] = set()  # the calls so far
        self._fruitless = 0  # calls in a row
        self._warned_in: int | None = None  # the answer that was told that it goes in circles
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
        self.heard = True
        last.text += delta
        self._hub.publish("text", message=self.message.id, part=len(parts) - 1, delta=delta)

    def next_answer(self) -> None:
        """The model starts another answer. Its text is a new paragraph."""
        self._answers += 1
        parts = self.message.parts
        if parts and isinstance(parts[-1], TextPart) and parts[-1].text.strip():
            self.add_text("\n\n")
        last = parts[-1] if parts else None
        self._began = (len(parts), len(last.text) if isinstance(last, TextPart) else 0)

    def take_back(self) -> None:
        """The newest answer broke off. It comes again, so its half sentences go."""
        parts, (part, letter) = self.message.parts, self._began
        if parts and isinstance(parts[-1], TextPart):
            if len(parts) > part:
                parts.pop()
            else:
                parts[-1].text = parts[-1].text[:letter]
            self._show()

    # --- tools ----------------------------------------------------------------------------

    def open(self, tools: Iterable[ToolDefinition]) -> None:
        """Show the model more tools: in its next request, or else in the next fresh one."""
        self.tools |= {tool.name: tool for tool in tools}

    async def call_tool(self, name: str, arguments: dict[str, object]) -> ToolOutcome:
        await self.scope.going.wait()
        self.heard = True
        self.steps += 1
        if self.max_steps is not None and self.steps > self.max_steps:
            if self._refused_in is None:
                self._refused_in = self._answers
            elif self._answers > self._refused_in:  # it was told and goes on anyway
                self.end(f"The agent made {self.max_steps} tool calls, the most one turn may have.")
            return ToolOutcome(
                "You have used every tool call of this turn. Do not call tools any more: say what "
                "is done and what is missing.",
                ok=False,
            )
        outcome = await self._run_tool(self, name, arguments)
        self._watch(name, arguments, outcome)
        return outcome

    def _watch(self, name: str, arguments: dict[str, object], outcome: ToolOutcome) -> None:
        """Long work may take hundreds of calls. One that only goes in circles is told so, and
        stopped when it goes on like that."""
        carried = arguments.get("name") if name == DISPATCHER else name
        if outcome.ok and carried in WAITING:
            return
        call = hash(json.dumps([name, arguments], sort_keys=True, default=str))
        if outcome.ok and call not in self._made:
            self._fruitless, self._warned_in = 0, None
        else:
            self._fruitless += 1
        self._made.add(call)
        if self._fruitless < CIRCLE_TOLD:
            return
        if self._warned_in is None:
            self._warned_in = self._answers
        elif self._fruitless >= CIRCLE_ENDED and self._answers > self._warned_in:
            self.end("The agent did the same thing again and again without getting further.")
        outcome.text += CIRCLE_NOTE.format(number=self._fruitless)

    def show_action(self, action: ActionPart) -> None:
        """Add the action, or send its new state."""
        parts = self.message.parts
        if action not in parts:
            parts.append(action)
        self._hub.publish(
            "action", message=self.message.id, part=parts.index(action), action=action.model_dump()
        )

    # --- limits ---------------------------------------------------------------------------

    @property
    def full(self) -> bool:
        """The model read enough in this request. The work goes on in a fresh one."""
        return self.read >= MOST_READ

    def add_usage(self, input_tokens: int, output_tokens: int, cached_tokens: int = 0) -> None:
        """``cached_tokens``: those of the input that the provider still had from before."""
        usage = self.message.usage
        usage.input_tokens += input_tokens
        usage.output_tokens += output_tokens
        self.read = input_tokens or self.read
        self.scope.used += worth(input_tokens, output_tokens, cached_tokens)
        self._book.used(self.message.author, input_tokens, output_tokens, cached_tokens)
        self._hub.publish("usage", message=self.message.id, usage=usage.model_dump())
        if self.scope.spent:
            self.end(f"This run used its limit of {self.scope.max_tokens:,} tokens.")

    def tell_limits(self, windows: list[Window]) -> None:
        """What the provider says is left."""
        self._book.told(self.message.author, windows)

    def end(self, reason: str) -> None:
        self.end_reason = self.end_reason or reason
        self.ended.set()
