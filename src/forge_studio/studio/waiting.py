"""Requests that wait in line: what the user sends while the agents work is done afterwards."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from forge_studio.errors import ForgeError, NotFound, StudioError
from forge_studio.gateway.files import write_private_json
from forge_studio.ids import new_ulid
from forge_studio.logging_setup import get_logger
from forge_studio.studio.kept import read_kept

log = get_logger("studio.waiting")

MOST_WAITING = 20
CLOSED = "The app was closed."
STOPPED = "You stopped the agents."
YOUR_TURN = "The agents wait for your answer."


class Waiting(BaseModel):
    """One message that is not sent yet."""

    id: str = Field(default_factory=new_ulid)
    conversation: str
    title: str  # of its conversation, for the page
    text: str
    to: str
    mode: str
    files: list[str] = Field(default_factory=list)


class _File(BaseModel):
    version: Literal[1] = 1
    waiting: list[Waiting] = Field(default_factory=list)


class Line:
    """First come, first served, whatever the conversation. When a run was stopped or failed, the
    line is held until the user says go: the next request often builds on the one before."""

    def __init__(
        self,
        path: Path,
        tell: Callable[[Line], None],
        start: Callable[[Waiting], Awaitable[None]],
        busy: Callable[[], bool],
    ) -> None:
        self.path = path
        self.start = start
        self._tell = tell
        self._busy = busy
        self._waiting = read_kept(path, _File).waiting
        self.why: str | None = CLOSED if self._waiting else None  # held, and the reason

    def _changed(self) -> None:
        if not self._waiting:
            self.why = None
        try:
            write_private_json(self.path, _File(waiting=self._waiting).model_dump(mode="json"))
        except OSError as exc:  # they still wait, only not over the end of the app
            log.warning("the waiting requests cannot be saved: %s", exc)
        self._tell(self)

    def state(self) -> dict[str, Any]:
        return {
            "held": self.why is not None,
            "why": self.why,
            "waiting": [one.model_dump() for one in self._waiting],
        }

    def add(self, one: Waiting) -> int:
        """Its place in the line."""
        if len(self._waiting) >= MOST_WAITING:
            raise StudioError(f"{MOST_WAITING} requests wait already.",
                              hint="Wait until some are done, or take one out.")  # fmt: skip
        self._waiting.append(one)
        self._changed()
        return len(self._waiting)

    def take_out(self, id_: str) -> None:
        kept = [one for one in self._waiting if one.id != id_]
        if len(kept) == len(self._waiting):
            raise NotFound("This request does not wait any more.")
        self._waiting = kept
        self._changed()

    def forget(self, conversation: str) -> None:
        """The conversation is gone, and with it what waited for it."""
        kept = [one for one in self._waiting if one.conversation != conversation]
        if len(kept) != len(self._waiting):
            self._waiting = kept
            self._changed()

    def hold(self, why: str) -> None:
        if self._waiting:
            self.why = why
            self._changed()

    async def go(self) -> None:
        """The user says: go on."""
        self.why = None
        self._changed()
        await self.next()

    async def next(self) -> None:
        """Begin the first one, unless somebody works or the line is held."""
        if not self._waiting or self.why is not None or self._busy():
            return
        one = self._waiting[0]
        try:
            await self.start(one)
        except ForgeError as exc:
            if self._busy():
                return  # another message was faster; this one is next
            self.hold(exc.message)
            return
        self._waiting = [other for other in self._waiting if other is not one]
        self._changed()
