"""Runs: one message of the user and everything the agents do about it."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated

from pydantic import AfterValidator

from forge_studio.errors import ForgeError, StudioError
from forge_studio.ids import new_ulid
from forge_studio.logging_setup import get_logger
from forge_studio.studio import crew
from forge_studio.studio.conversations import (
    AGENT_NAMES,
    VENDORS,
    Agent,
    Conversation,
    ConversationStore,
    Message,
    Problem,
    Role,
    TextPart,
    title_from,
)
from forge_studio.studio.engines.base import Brief, Engine
from forge_studio.studio.events import EventHub
from forge_studio.studio.limits import LimitBook
from forge_studio.studio.preferences import Preferences
from forge_studio.studio.toolbox import Toolbox
from forge_studio.studio.turn import RunScope, Turn

log = get_logger("studio.runs")
MAX_MESSAGE_CHARS = 20_000


def _known(to: str) -> str:
    if to not in AGENT_NAMES and to not in ("both", "team"):
        raise ValueError("there is nobody with this name")
    return to


To = Annotated[str, AfterValidator(_known)]  # an agent, both or team


@dataclass
class Run:
    id: str
    conversation: Conversation
    to: To
    scope: RunScope
    preferences: Preferences  # as they were at the start
    task: asyncio.Task[None] | None = None


def members(to: To, preferences: Preferences) -> list[Agent]:
    if to == "both":
        return list(VENDORS)
    if to == "team":
        team = preferences.team
        return list(dict.fromkeys(a for a in (team.planner, team.builder, team.reviewer) if a))
    return [to]


class Runs:
    """One run at a time, because there is one scene."""

    def __init__(
        self,
        store: ConversationStore,
        hub: EventHub,
        toolbox: Toolbox,
        engine_for: Callable[[Agent], Awaitable[Engine]],
        preferences: Callable[[], Preferences],
        scene: Callable[[], str],
        book: LimitBook,
        extras: Callable[[], tuple[str, str]],
        *,
        max_steps: int,
        max_tokens: int,
    ) -> None:
        self._store = store
        self._hub = hub
        self._toolbox = toolbox
        self._engine_for = engine_for
        self._preferences = preferences
        self._scene = scene
        self._book = book
        self._extras = extras  # the skills, and what is open beside the scene
        self._max_steps = max_steps
        self._max_tokens = max_tokens
        self.current: Run | None = None

    def status(self) -> dict[str, str] | None:
        run = self.current
        return {"id": run.id, "conversation": run.conversation.id, "to": run.to} if run else None

    async def start(self, conversation: Conversation, text: str, to: To) -> Message:
        text = text.strip()
        if not text:
            raise StudioError("Write a message first.")
        if len(text) > MAX_MESSAGE_CHARS:
            raise StudioError(f"A message can have {MAX_MESSAGE_CHARS:,} characters at most.")
        if self.current is not None:
            raise StudioError("The agents are still working.", hint="Wait, or stop them first.")
        preferences = self._preferences()
        allowed = preferences.limits.run_tokens or self._max_tokens
        if preferences.limits.day_tokens:
            left = preferences.limits.day_tokens - self._book.today()
            if left <= 0:
                raise StudioError("Today's token limit is used up.", code="LIMIT_REACHED",
                                  hint="You set it under Settings, Limits.")  # fmt: skip
            allowed = min(allowed, left)
        run = Run(new_ulid(), conversation, to, RunScope(allowed), preferences)
        self.current = run
        try:
            engines = {agent: await self._engine_for(agent) for agent in members(to, preferences)}
        except BaseException:  # nothing was said yet; the page keeps the text
            self.current = None
            raise
        message = Message(author="you", to=to, parts=[TextPart(text=text)])
        conversation.messages.append(message)
        if not conversation.title:
            conversation.title = title_from(text)
        self._store.save(conversation)
        self._hub.publish("message", conversation=conversation.id, message=message.model_dump())
        self._hub.publish("conversation", **conversation.head())
        self._hub.publish("run", run=self.status())
        run.task = asyncio.create_task(self._work(run, engines))
        return message

    async def stop(self) -> None:
        run = self.current
        if run is not None and run.task is not None:
            run.task.cancel()
            await asyncio.gather(run.task, return_exceptions=True)

    # --- the work -------------------------------------------------------------------------

    async def _work(self, run: Run, engines: dict[Agent, Engine]) -> None:
        try:
            if run.to == "team":
                await self._team(run, engines)
            else:
                for agent in engines:
                    if not await self._turn(run, engines, agent):
                        break
        except asyncio.CancelledError:
            pass  # the user pressed Stop; every message already says so
        except Exception:
            log.exception("a run ended unexpectedly")
        finally:
            self.current = None
            self._hub.publish("run", run=None)

    async def _team(self, run: Run, engines: dict[Agent, Engine]) -> None:
        team = run.preferences.team
        if team.planner and not await self._turn(run, engines, team.planner, "planner"):
            return
        for number in range(1, team.rounds + 1):
            built = await self._turn(run, engines, team.builder, "builder", number)
            if built is None or team.reviewer is None:
                return
            review = await self._turn(run, engines, team.reviewer, "reviewer", number)
            if review is None or review.verdict != "changes":
                return  # approved, or a reviewer that gave no clear verdict: the user decides

    async def _turn(
        self,
        run: Run,
        engines: dict[Agent, Engine],
        agent: Agent,
        role: Role | None = None,
        number: int | None = None,
    ) -> Message | None:
        """The finished message, or None when it ended in another way."""
        others = [a for a in engines if a != agent] or [
            m.author for m in run.conversation.messages if m.author not in ("you", agent)
        ]
        other = next((a for a in AGENT_NAMES if a in others), None)
        amount = "all" if agent in VENDORS else run.preferences.provider(agent).tools
        tools = self._toolbox.tools_for(role, amount)
        brief = Brief(
            instructions=crew.instructions(agent, role, other, *self._extras()),
            prompt=crew.prompt(run.conversation, agent, role, self._scene()),
            tools=tools,
            model=run.preferences.model_of(agent),
            level=run.preferences.level,
        )
        message = Message(author=agent, role=role, round=number, status="working")
        run.conversation.messages.append(message)
        self._publish(run, message)
        turn = Turn(
            message, self._hub, run.scope, tools=frozenset(t.name for t in tools),
            max_steps=run.preferences.limits.steps or self._max_steps,
            run_tool=self._toolbox.call, book=self._book,
        )  # fmt: skip
        try:
            await self._until_done(engines[agent], brief, turn)
            message.status = "done"
            if role == "reviewer":
                message.verdict = crew.take_verdict(message)
        except asyncio.CancelledError:
            message.status = "stopped"
            raise
        except ForgeError as exc:
            message.status = "failed"
            message.problem = Problem(
                code=exc.code, message=exc.message, hint=exc.hint,
                action=getattr(exc, "action", None), agent=agent,
            )  # fmt: skip
        except Exception:
            log.exception("the %s engine crashed", agent)
            message.status = "failed"
            message.problem = Problem(
                code="INTERNAL_ERROR", message="Something went wrong inside Forge Studio.",
                hint="Try again. The log has the details.", agent=agent,
            )  # fmt: skip
        finally:
            self._store.save(run.conversation)
            self._book.finished(agent, message, brief.model)
            self._publish(run, message)
        return message if message.status == "done" else None

    @staticmethod
    async def _until_done(engine: Engine, brief: Brief, turn: Turn) -> None:
        """Run the engine, but not past a limit."""
        working = asyncio.create_task(engine.run(brief, turn))
        limit = asyncio.create_task(turn.ended.wait())
        try:
            await asyncio.wait({working, limit}, return_when=asyncio.FIRST_COMPLETED)
            if not working.done():
                working.cancel()
                await asyncio.gather(working, return_exceptions=True)
                raise StudioError(
                    turn.end_reason or "A limit was reached.",
                    hint="Send another message to go on from here.", code="LIMIT_REACHED",
                )  # fmt: skip
            await working
        finally:
            limit.cancel()
            if not working.done():
                working.cancel()
                await asyncio.gather(working, return_exceptions=True)

    def _publish(self, run: Run, message: Message) -> None:
        self._hub.publish("message", conversation=run.conversation.id, message=message.model_dump())
