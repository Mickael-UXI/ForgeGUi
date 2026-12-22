"""What happens in the Studio, as a numbered stream that a page can follow and pick up again."""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

RESET = "reset"  # the page missed events that are gone: it has to load everything again


@dataclass(frozen=True)
class Event:
    seq: int
    kind: str
    data: dict[str, Any]


class EventHub:
    def __init__(self, keep: int = 4000) -> None:
        self._events: deque[Event] = deque(maxlen=keep)
        self._wake = asyncio.Condition()
        self._tasks: set[asyncio.Task[None]] = set()
        self._closed = False
        self.seq = 0

    def publish(self, kind: str, **data: Any) -> None:
        self.seq += 1
        self._events.append(Event(self.seq, kind, data))
        self._notify()

    def close(self) -> None:
        """End every open stream, so the server can stop."""
        self._closed = True
        self._notify()

    def _notify(self) -> None:
        async def wake() -> None:
            async with self._wake:
                self._wake.notify_all()

        task = asyncio.get_running_loop().create_task(wake())
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def follow(self, after: int, beat_s: float = 15.0) -> AsyncIterator[Event | None]:
        """Every event after ``after``; None when nothing happened for ``beat_s`` seconds."""
        if after > self.seq or (self._events and after < self._events[0].seq - 1):
            yield Event(self.seq, RESET, {})
            after = self.seq
        while not self._closed:
            fresh = [event for event in self._events if event.seq > after]
            for event in fresh:
                yield event
                after = event.seq
            if fresh:
                continue
            try:
                async with self._wake, asyncio.timeout(beat_s):
                    while not self._closed and self.seq <= after:
                        await self._wake.wait()
            except TimeoutError:
                yield None
