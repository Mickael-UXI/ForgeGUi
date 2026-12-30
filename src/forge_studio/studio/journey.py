"""The journey: active days, the streak, time, tokens, goals and achievements.

It stays on this computer. Time counts only while the page says that somebody is using it, and
never more than has really gone by, however many windows are open. A day on which a limit ended is
frozen: it adds nothing to the streak and does not break it.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from forge_studio.gateway.files import write_private_json
from forge_studio.logging_setup import get_logger
from forge_studio.studio.events import EventHub
from forge_studio.studio.kept import read_kept

log = get_logger("studio.journey")
ACTIVE_SECONDS = 5 * 60  # so long in use makes a day active, and so does one finished answer
BEAT_SECONDS = 25  # the page tells every 15 seconds that it is in use; more is not believed
SESSION_GAP = 30 * 60  # after so long without use a new session begins
SAVE_EVERY = 60
WORTH_A_DAY = 30 * 60  # a limit that is back sooner, such as one per minute, freezes nothing
MOST_FROZEN = 31
WON = "won:"  # before the name of an agent, in what is counted
DayState = Literal["active", "frozen", "missed", "open"]


class Day(BaseModel):
    seconds: float = 0
    tokens: int = 0
    answers: int = 0
    frozen: bool = False  # a limit ended on this day
    spared: bool = False  # still without the limit: it does not break the streak

    @property
    def used(self) -> bool:
        return self.answers > 0 or self.seconds >= ACTIVE_SECONDS


class Session(BaseModel):
    began: float = 0
    last: float = 0
    seconds: float = 0


class _File(BaseModel):
    version: Literal[1] = 1
    days: dict[str, Day] = Field(default_factory=dict)
    session: Session = Field(default_factory=Session)
    counts: dict[str, int] = Field(default_factory=dict)  # what was done, for the achievements
    reached: dict[str, str] = Field(default_factory=dict)  # achievement -> day


@dataclass(frozen=True)
class Achievement:
    id: str
    of: str  # what is counted
    target: int


ACHIEVEMENTS = tuple(
    Achievement(f"{of}-{target}", of, target)
    for of, targets in (
        ("seconds", (3600, 10 * 3600, 50 * 3600)), ("streak", (3, 7, 30, 100)),
        ("answers", (1, 100, 1000)), ("tokens", (1_000_000, 10_000_000)),
        ("goals", (1, 10)), ("ultra", (1,)), ("duels", (1, 10)), ("exports", (1, 25)),
    )
    for target in targets
)  # fmt: skip


def zone_named(name: str) -> tzinfo | None:
    """None for the zone of this computer, which is also used for a name that is unknown here."""
    try:
        return None if name == "auto" else ZoneInfo(name)
    except (KeyError, ValueError, OSError):
        return None


class Journey:
    def __init__(
        self, path: Path, hub: EventHub, zone: Callable[[], str] = lambda: "auto",
        clock: Callable[[], float] = time.time,
    ) -> None:  # fmt: skip
        self._path, self._hub, self._zone, self._clock = path, hub, zone, clock
        self._saved = 0.0
        self._file = read_kept(path, _File)
        self.is_new = not path.is_file()  # also when it was damaged: the limits know some days

    # --- days -----------------------------------------------------------------------------

    def date_at(self, moment: float) -> date:
        return datetime.fromtimestamp(moment).astimezone(zone_named(self._zone())).date()

    def today(self) -> date:
        return self.date_at(self._clock())

    def _day(self, day: date | None = None) -> Day:
        return self._file.days.setdefault((day or self.today()).isoformat(), Day())

    def take_over(self, days: dict[str, dict[str, Any]]) -> None:
        """The first time: what was counted before the journey began."""
        for name, agents in days.items():
            day = self._file.days.setdefault(name, Day())
            day.tokens += sum(c.input_tokens + c.output_tokens for c in agents.values())
            day.answers += sum(c.turns for c in agents.values())
        self._file.counts["answers"] = sum(d.answers for d in self._file.days.values())
        self.save()

    # --- what happens ---------------------------------------------------------------------

    def beat(self) -> dict[str, float]:
        """The page is in use now."""
        now, session = self._clock(), self._file.session
        gap = now - session.last
        if not 0 <= gap < SESSION_GAP:  # below 0: the clock of the computer was set back
            self._file.session = session = Session(began=now, last=now)
        elif gap <= BEAT_SECONDS:
            session.seconds += gap
            self._day().seconds += gap
        session.last = now
        if now - self._saved >= SAVE_EVERY or now < self._saved:
            self._look()
            self.save()
        return {"session": session.seconds, "today": self._day().seconds, "total": self._seconds()}

    def tokens(self, amount: int) -> None:
        self._day().tokens += amount

    def count(self, what: str) -> None:
        self._file.counts[what] = self._file.counts.get(what, 0) + 1
        if what == "answers":
            self._day().answers += 1
        self._look()
        self.save()
        self._hub.publish("journey")

    def won(self, agent: str, instead_of: str | None) -> None:
        """An agent won a duel, perhaps because the user changed their mind."""
        counts = self._file.counts
        if instead_of is not None:
            counts[WON + instead_of] = max(0, counts.get(WON + instead_of, 0) - 1)
        counts[WON + agent] = counts.get(WON + agent, 0) + 1
        if instead_of is None:
            self.count("duels")
        else:
            self.save()
            self._hub.publish("journey")

    def limit_over(self, until: float | None = None) -> None:
        """A limit ended. Until it is back, days without work do not break the streak."""
        now = self._clock()
        if until is not None and until - now < WORTH_A_DAY:
            return
        today = self.today()
        self._day(today).frozen = True
        last = self.date_at(until) if until is not None else today
        for step in range(1, min((last - today).days, MOST_FROZEN) + 1):
            self._day(today + timedelta(days=step)).spared = True
        self.save()
        self._hub.publish("journey")

    def _look(self) -> None:
        """Whether an achievement was reached now."""
        values = self._values()
        for one in ACHIEVEMENTS:
            if one.id not in self._file.reached and values[one.of] >= one.target:
                self._file.reached[one.id] = self.today().isoformat()
                self._hub.publish("achievement", id=one.id, of=one.of, target=one.target)

    def save(self) -> None:
        self._saved = self._clock()
        try:
            write_private_json(self._path, self._file.model_dump(mode="json"))
        except OSError as exc:  # it is counted, and saved with the next beat
            log.warning("the journey cannot be saved: %s", exc)

    # --- what is shown --------------------------------------------------------------------

    def _state(self, name: str) -> DayState:
        day = self._file.days.get(name) or Day()
        if day.frozen:
            return "frozen"
        if day.used:
            return "active"
        if day.spared:
            return "frozen"
        return "open" if name >= self.today().isoformat() else "missed"

    def streaks(self) -> tuple[int, int]:
        """The streak that goes on and the longest one."""
        worked = [n for n in self._file.days if self._state(n) == "active"]
        if not worked:
            return 0, 0
        day, today = date.fromisoformat(min(worked)), self.today()
        now = longest = 0
        while day <= today:
            state = self._state(day.isoformat())
            now = now + 1 if state == "active" else 0 if state == "missed" else now
            longest = max(longest, now)
            day += timedelta(days=1)
        return now, longest

    def _seconds(self) -> float:
        return sum(d.seconds for d in self._file.days.values())

    def _values(self) -> dict[str, float]:
        counts = self._file.counts
        return {
            "seconds": self._seconds(), "streak": self.streaks()[1],
            "tokens": sum(d.tokens for d in self._file.days.values()),
            **{of: counts.get(of, 0) for of in ("answers", "goals", "ultra", "duels", "exports")},
        }  # fmt: skip

    def state(self) -> dict[str, Any]:
        today, days = self.today(), self._file.days
        streak, longest = self.streaks()
        session, values = self._file.session, self._values()
        monday = today - timedelta(days=today.weekday())
        going_on = 0 <= self._clock() - session.last < SESSION_GAP
        return {
            "today": today.isoformat(), "streak": streak, "longest": longest,
            "days": [
                {"date": n, "seconds": round(d.seconds), "tokens": d.tokens, "answers": d.answers,
                 "state": self._state(n)}
                for n, d in sorted(days.items())
            ],
            "session": round(session.seconds) if going_on else 0, "total": round(values["seconds"]),
            "tokens": {
                "today": self._day(today).tokens,
                "month": sum(d.tokens for n, d in days.items() if n[:7] == today.isoformat()[:7]),
                "ever": round(values["tokens"]),
            },
            "week": sum(
                self._state((monday + timedelta(days=i)).isoformat()) == "active" for i in range(7)
            ),
            "duels": {
                what.removeprefix(WON): n
                for what, n in self._file.counts.items() if what.startswith(WON) and n
            },
            "achievements": [
                {"id": a.id, "of": a.of, "target": a.target, "value": min(values[a.of], a.target),
                 "reached": self._file.reached.get(a.id)}
                for a in ACHIEVEMENTS
            ],
        }  # fmt: skip
