"""How much was used and how much is left, as far as the providers say it.

The tokens per day are counted here. What is left comes from the providers themselves: from the
headers of their answers and from the messages of Claude Code. A provider that says nothing is
shown as such; nothing is estimated.
"""

from __future__ import annotations

import math
import re
import time
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from forge_studio.gateway.files import write_private_json
from forge_studio.logging_setup import get_logger
from forge_studio.studio.conversations import Message
from forge_studio.studio.events import EventHub
from forge_studio.studio.journey import Journey
from forge_studio.studio.kept import read_kept

log = get_logger("studio.limits")
KEEP_DAYS = 60
_DURATION = re.compile(r"(\d+(?:\.\d+)?)(ms|s|m|h|d)")
_SECONDS = {"ms": 0.001, "s": 1, "m": 60, "h": 3600, "d": 86400}
State = Literal["ok", "close", "reached"]
_COUNTED = ("requests", "tokens", "input-tokens", "output-tokens")


class Window(BaseModel):
    """One limit of a provider, such as the tokens of a minute or the plan's five hours."""

    name: str
    limit: int | None = None
    left: int | None = None
    used_part: float | None = None  # 0 to 1, when the provider says only that
    resets_at: float | None = None  # seconds since 1970
    state: State = "ok"
    told_at: float = Field(default_factory=time.time)


def worth(input_tokens: int, output_tokens: int, cached_tokens: int) -> int:
    """What it counts for the limits. In long work a model reads the same text again with every
    step; the providers bill a tenth of the price for what they still have, so it counts a tenth."""
    return input_tokens - cached_tokens + cached_tokens // 10 + output_tokens


class Count(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0  # of the input
    turns: int = 0


class _File(BaseModel):
    days: dict[str, dict[str, Count]] = Field(default_factory=dict)  # day -> agent -> count
    windows: dict[str, dict[str, Window]] = Field(default_factory=dict)  # agent -> name -> window
    levels: dict[str, dict[str, Count]] = Field(default_factory=dict)  # "agent model" -> level


def _finite(text: str) -> float | None:
    """The number in a header. Anybody may answer there, also with "inf"."""
    try:
        number = float(text)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def _moment(text: str, now: float) -> float | None:
    """A reset: a date, seconds or milliseconds since 1970, or a duration such as ``2m59.5s``."""
    number = _finite(text)
    if number is not None:
        since = number / 1000 if number > 1e11 else number
        return since if since > 1e9 else now + number
    parts = _DURATION.findall(text)
    if parts and "".join(a + b for a, b in parts) == text:
        return now + sum(float(amount) * _SECONDS[unit] for amount, unit in parts)
    try:
        return datetime.fromisoformat(text).timestamp()
    except ValueError:
        return None


def _number(text: str | None) -> int | None:
    number = _finite(text or "")
    return None if number is None else int(number)


def back_at(headers: Mapping[str, str]) -> float | None:
    """When a refused request may be sent again, from ``retry-after``: seconds, or a date."""
    said = headers.get("retry-after", "")
    seconds = _finite(said)
    if seconds is not None:
        return time.time() + max(seconds, 0)
    try:
        return parsedate_to_datetime(said).timestamp()
    except ValueError:
        return None


def windows_in(headers: Mapping[str, str]) -> list[Window]:
    """Read ``x-ratelimit-*`` (OpenAI and those who copy it) and ``anthropic-ratelimit-*``."""
    now = time.time()
    found = []
    for name in _COUNTED:
        for form in (f"x-ratelimit-{{}}-{name}", f"anthropic-ratelimit-{name}-{{}}"):
            left = _number(headers.get(form.format("remaining")))
            limit = _number(headers.get(form.format("limit")))
            if left is None or not limit:
                continue
            state: State = "reached" if left <= 0 else "close" if left < limit * 0.1 else "ok"
            resets = _moment(headers.get(form.format("reset"), ""), now)
            found.append(
                Window(name=name, limit=limit, left=max(left, 0), state=state, resets_at=resets)
            )
    return found


def window_of_claude_code(info: Mapping[str, Any]) -> Window | None:
    """The ``rate_limit_info`` of Claude Code: the plan's five hours, seven days and so on."""
    states: dict[str, State] = {
        "allowed": "ok", "allowed_warning": "close", "rejected": "reached",
    }  # fmt: skip
    state = states.get(str(info.get("status")))
    if state is None:
        return None
    used, resets = info.get("utilization"), info.get("resetsAt")
    return Window(
        name=str(info.get("rateLimitType") or "plan")[:40], state=state,
        used_part=min(max(float(used), 0), 1) if isinstance(used, int | float) else None,
        resets_at=float(resets) if isinstance(resets, int | float) else None,
    )  # fmt: skip


class LimitBook:
    def __init__(self, path: Path, hub: EventHub, journey: Journey) -> None:
        self._path = path
        self.journey = journey
        self._hub = hub
        self._file = read_kept(path, _File)
        if journey.is_new and self._file.days:
            journey.take_over(self._file.days)

    def _today(self) -> str:
        return self.journey.today().isoformat()

    def used(
        self, agent: str, input_tokens: int, output_tokens: int, cached_tokens: int = 0
    ) -> None:
        count = self._file.days.setdefault(self._today(), {}).setdefault(agent, Count())
        count.input_tokens += input_tokens
        count.output_tokens += output_tokens
        count.cached_tokens += cached_tokens
        self.journey.tokens(input_tokens + output_tokens)

    def told(self, agent: str, windows: list[Window]) -> None:
        if windows:
            self._file.windows.setdefault(agent, {}).update({w.name: w for w in windows})
        for window in windows:
            if window.state == "reached" and window.resets_at is not None:
                self.journey.limit_over(window.resets_at)

    def finished(
        self, agent: str, message: Message | None = None, model: str | None = None
    ) -> None:
        """A turn is over: write everything down and tell the page."""
        if message is not None and message.level and message.status == "done":
            count = self._file.levels.setdefault(f"{agent} {model or ''}", {}).setdefault(
                message.level, Count()
            )
            count.turns += 1
            count.input_tokens += message.usage.input_tokens
            count.output_tokens += message.usage.output_tokens
        self._file.days.setdefault(self._today(), {}).setdefault(agent, Count()).turns += 1
        if message is not None and message.status == "done":
            self.journey.count("answers")
        oldest = (self.journey.today() - timedelta(days=KEEP_DAYS)).isoformat()
        self._file.days = {day: v for day, v in self._file.days.items() if day >= oldest}
        try:
            write_private_json(self._path, self._file.model_dump(mode="json"))
        except OSError as exc:  # counting goes on, and the next turn writes everything
            log.warning("the limits cannot be saved: %s", exc)
        self._hub.publish("limits", limits=self.state())

    def back_at(self, agent: str) -> float | None:
        """When the last of the limits ends that this agent has reached now."""
        now = time.time()
        found = self._file.windows.get(agent, {}).values()
        ends = [w.resets_at for w in found if w.state == "reached" and w.resets_at]
        return max((end for end in ends if end > now), default=None)

    def by_level(self, agent: str, model: str | None) -> dict[str, dict[str, int]]:
        found = self._file.levels.get(f"{agent} {model or ''}", {})
        return {level: count.model_dump() for level, count in found.items()}

    def today(self) -> int:
        counts = self._file.days.get(self._today(), {}).values()
        return sum(worth(c.input_tokens, c.output_tokens, c.cached_tokens) for c in counts)

    def state(self) -> dict[str, Any]:
        now = time.time()
        return {
            "today": self._today(),
            "days": {
                day: {agent: count.model_dump() for agent, count in agents.items()}
                for day, agents in sorted(self._file.days.items())
            },
            "windows": {
                agent: [w.model_dump() for w in found.values()
                        if w.resets_at is None or w.resets_at > now]
                for agent, found in self._file.windows.items()
            },
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
        }  # fmt: skip
