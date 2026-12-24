"""ForgeInfinity: a conversation that goes on with the next service when one has run out.

It is a chain of different services, each with the one account that the user has there. It never
holds two accounts of the same service: collecting free accounts to get around the limits of one
service breaks the terms of that service, and people lose their accounts for it.

A service that may cost money for each answer is only used after the user switched it on here.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from forge_studio.errors import AccountError, StudioError
from forge_studio.studio.conversations import AGENT_NAMES, VENDORS, Agent
from forge_studio.studio.engines.base import DECLINED, UNFINISHED
from forge_studio.studio.providers import LOCAL_HOSTS, PROVIDERS

if TYPE_CHECKING:
    from forge_studio.studio.limits import LimitBook
    from forge_studio.studio.preferences import Preferences

INFINITY = "infinity"  # the name of the chain among those whom a message can go to
UNSAID_REST_S = 15 * 60  # after a limit of a service that does not say when it ends
SHORT_REST_S = 60  # after anything else that went wrong, such as a broken connection
KEPT_MOVES = 20
GO_ON = """\
{name} was working on this and had to stop: {why} What it said and did is above. Go on from there.
Do not repeat what is done, and look at the scene or the files before you rely on it."""


@dataclass(frozen=True)
class Rest:
    until: float  # seconds since 1970
    why: str


def may_cost(agent: Agent, preferences: Preferences) -> bool:
    """Whether an answer can cost money apart from a plan. Not sure counts as yes."""
    if agent in VENDORS:
        return preferences.of(agent).via == "key"
    chosen = preferences.provider(agent)
    if agent == "openrouter":
        return not (chosen.model or "").endswith(":free")
    if agent == "own":
        return urlsplit(chosen.address or "").hostname not in LOCAL_HOSTS
    return PROVIDERS[agent].kind == "paid"


class Chain:
    """Who answers now: the first in the user's order that is connected, switched on and rested."""

    def __init__(
        self,
        preferences: Callable[[], Preferences],
        connected: Callable[[], list[Agent]],
        book: LimitBook,
        allowed: Callable[[], bool],
        changed: Callable[[], None],
    ) -> None:
        self._preferences = preferences
        self._connected = connected
        self._book = book
        self._allowed = allowed
        self._changed = changed
        self._rests: dict[Agent, Rest] = {}
        self._moves: deque[dict[str, Any]] = deque(maxlen=KEPT_MOVES)

    @property
    def allowed(self) -> bool:
        """Only an administrator lets somebody in. Without a sign-in there is nobody to do it."""
        return self._allowed()

    def _order(self, connected: list[Agent]) -> list[Agent]:
        """The user's order. Those that they have not placed yet come after it."""
        chosen = self._preferences().infinity.order
        placed = [a for a in dict.fromkeys(chosen) if a in connected]
        return placed + [a for a in connected if a not in placed]

    def _is_on(self, agent: Agent) -> bool:
        preferences = self._preferences()
        return preferences.infinity.use.get(agent, not may_cost(agent, preferences))

    def _rest(self, agent: Agent) -> Rest | None:
        rest = self._rests.get(agent)
        if rest is not None and rest.until <= time.time():
            del self._rests[agent]
            return None
        return rest

    def available(self) -> list[Agent]:
        return [a for a in self._order(self._connected()) if self._is_on(a) and not self._rest(a)]

    def check(self) -> None:
        """Whether a run may begin; says what is missing."""
        if not self.allowed:
            raise StudioError(
                "ForgeInfinity is only for people whom an administrator let in.",
                hint="Ask an administrator of Forge Studio for it.",
            )
        if not any(self._is_on(a) for a in self._connected()):
            raise AccountError(
                "No service is switched on in ForgeInfinity.",
                hint="Connect one under Accounts, or switch one on in ForgeInfinity.",
                action="connect",
            )
        if not self.available():
            raise self.nobody()

    def nobody(self) -> AccountError:
        return AccountError("Every service of ForgeInfinity has run out.", code="USAGE_LIMIT",
                            hint=self.first_back())  # fmt: skip

    def first_back(self) -> str:
        """Who can be used again first, for the user."""
        resting = [(r.until, a) for a in self._connected()
                   if self._is_on(a) and (r := self._rest(a))]  # fmt: skip
        if not resting:
            return "Try again, or connect another service."
        until, agent = min(resting)
        near = until - time.time() < 24 * 3600
        when = time.strftime("%H:%M" if near else "%d/%m %H:%M", time.localtime(until))
        return f"{AGENT_NAMES[agent]} can be tried again at {when}. You can also connect another."

    # --- what happens in a run --------------------------------------------------------------

    @staticmethod
    def passes_on(exc: AccountError) -> bool:
        """Whether the next one is asked. Not when a model declined: that is an answer, and asking
        others until one says yes would be a way around it."""
        return exc.code not in (DECLINED, UNFINISHED)

    def ran_out(self, agent: Agent, exc: AccountError) -> None:
        """Leave this service alone for a while."""
        now = time.time()
        if exc.code == "USAGE_LIMIT":
            told = exc.back_at or self._book.back_at(agent)
            until = told if told and told > now else now + UNSAID_REST_S
        else:
            until = now + SHORT_REST_S
        self._rests[agent] = Rest(until, exc.message)
        self._changed()

    def moved(self, before: Agent, after: Agent) -> None:
        rest = self._rests.get(before)
        self._moves.append({"from": before, "to": after, "at": time.time(),
                            "why": rest.why if rest else ""})  # fmt: skip
        self._changed()

    def wake(self, agent: Agent) -> None:
        """The user wants it tried again, or connected it in another way."""
        self._rests.pop(agent, None)

    # --- for the page -----------------------------------------------------------------------

    def state(self) -> dict[str, Any]:
        if not self.allowed:
            return {"allowed": False, "links": [], "now": None, "moves": []}
        preferences = self._preferences()
        links = []
        for agent in self._order(self._connected()):
            rest = self._rest(agent)
            links.append({
                "agent": agent, "on": self._is_on(agent),
                "costs": may_cost(agent, preferences),
                "until": rest and rest.until, "why": rest and rest.why,
            })  # fmt: skip
        now = next((x["agent"] for x in links if x["on"] and not x["until"]), None)
        return {"allowed": True, "links": links, "now": now, "moves": list(self._moves)}
