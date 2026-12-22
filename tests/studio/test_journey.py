"""The journey: which days count, which are frozen, and time that is really used."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from forge_studio.studio.events import EventHub
from forge_studio.studio.journey import SESSION_GAP, Journey
from tests.studio.conftest import Window
from tests.studio.standins import Say, Vendor

NOON = datetime(2026, 3, 2, 12, tzinfo=UTC).timestamp()  # a Monday
DAY = 86400.0


class Walk:
    def __init__(self, path: Path) -> None:
        self.now, self.zone, self.path = NOON, "Etc/UTC", path
        self.journey = self.open()

    def open(self) -> Journey:
        return Journey(self.path, EventHub(), lambda: self.zone, lambda: self.now)

    def days(self, plan: str) -> tuple[int, int]:
        """One letter for each day: w works, l works until a limit ends, . does nothing."""
        for i, what in enumerate(plan):
            self.now = NOON + i * DAY
            if what in "wl":
                self.journey.count("answers")
            if what == "l":
                self.journey.limit_over()
        return self.journey.streaks()

    def use(self, seconds: int, step: int = 15) -> dict[str, float]:
        shown = self.journey.beat()
        for _ in range(seconds // step):
            self.now += step
            shown = self.journey.beat()
        return shown


@pytest.fixture
async def walk(tmp_path: Path) -> Walk:
    return Walk(tmp_path / "journey.json")


@pytest.mark.parametrize(
    ("plan", "streak", "longest"),
    [
        ("www", 3, 3), ("ww.", 2, 2), ("ww..", 0, 2), ("ww.w", 1, 2),
        ("wwl", 2, 2), ("wwlw", 3, 3), ("llll", 0, 0), ("wl.w", 1, 1), ("", 0, 0),
    ],
)  # fmt: skip
async def test_a_day_without_a_limit_does_not_count_and_does_not_break(
    walk: Walk, plan: str, streak: int, longest: int
) -> None:
    assert walk.days(plan) == (streak, longest)


async def test_days_until_the_limit_is_back_are_spared(walk: Walk) -> None:
    walk.days("ww")
    walk.journey.limit_over(walk.now + 3 * DAY)
    walk.now += 4 * DAY
    assert walk.journey.streaks() == (1, 1)  # the day of the limit does not count, the rest rests
    walk.journey.count("answers")
    assert walk.journey.streaks() == (2, 2)
    states = [d["state"] for d in walk.journey.state()["days"]]
    assert states == ["active", "frozen", "frozen", "frozen", "frozen", "active"]


async def test_a_limit_per_minute_freezes_nothing(walk: Walk) -> None:
    walk.days("w")
    walk.journey.limit_over(walk.now + 60)
    assert walk.journey.streaks() == (1, 1)


async def test_only_time_in_use_counts(walk: Walk) -> None:
    assert walk.use(300)["session"] == 300
    assert walk.journey.state()["days"][0]["state"] == "active"
    walk.now += 600  # the page was not looked at
    assert walk.use(60)["session"] == 360
    for _ in range(9):  # a second window tells the same moment again
        walk.journey.beat()
    assert walk.journey.beat()["today"] == 360
    walk.now += SESSION_GAP
    assert walk.use(30) == {"session": 30, "today": 390, "total": 390}
    walk.now -= 7200  # the clock of the computer was set back
    assert walk.use(15)["total"] == 405


async def test_the_day_ends_where_the_user_lives(walk: Walk) -> None:
    walk.now = datetime(2026, 3, 3, 1, tzinfo=UTC).timestamp()
    assert walk.journey.today().isoformat() == "2026-03-03"
    walk.zone = "America/Sao_Paulo"
    assert walk.journey.today().isoformat() == "2026-03-02"
    walk.zone = "Mars/Olympus"  # unknown: the zone of the computer
    assert walk.journey.today()


async def test_it_is_kept_and_achievements_stay(walk: Walk) -> None:
    walk.days("www")
    walk.journey.tokens(1_200_000)
    walk.journey.count("answers")
    walk.now += 40 * DAY
    again = walk.open().state()
    assert (again["streak"], again["longest"]) == (0, 3)
    assert again["tokens"] == {"today": 0, "month": 0, "ever": 1_200_000}
    reached = {a["id"] for a in again["achievements"] if a["reached"]}
    assert reached == {"answers-1", "streak-3", "tokens-1000000"}


async def test_the_page_and_the_agents_move_it(window: Window, vendor: Vendor) -> None:
    await window.prefer(chatgpt={"via": "key", "model": "gpt-9"}, journey={"zone": "Etc/UTC"})
    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    vendor.brain = lambda _i, _r, _n: Say("Done.")
    await window.talk("Hello", "chatgpt")
    assert (await window.post("/api/journey/beat"))["session"] == 0
    found = await window.get("/api/journey")
    assert found["streak"] == 1
    assert found["tokens"]["today"] == found["tokens"]["ever"] > 0
    assert found["days"][0]["answers"] == 1

    await window.prefer(limits={"day_tokens": 1000})
    window.studio.book.used("chatgpt", 1000, 0)
    refused = await window.send("POST", "/api/conversations")
    path = f"/api/conversations/{refused.json()['id']}/messages"
    assert (await window.send("POST", path, text="More", to="chatgpt")).status_code == 409
    assert (await window.get("/api/journey"))["days"][0]["state"] == "frozen"
