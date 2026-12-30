"""Runs: one message of the user and everything the agents do about it."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Coroutine, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import AfterValidator

from forge_studio.errors import AccountError, ForgeError, StudioError
from forge_studio.ids import new_ulid
from forge_studio.logging_setup import get_logger
from forge_studio.studio import crew, goals, ultra
from forge_studio.studio.accounts.reach import NO_CONNECTION
from forge_studio.studio.attachments import Attachments
from forge_studio.studio.conversations import (
    AGENT_NAMES,
    VENDORS,
    ActionPart,
    Agent,
    Conversation,
    ConversationStore,
    Message,
    Part,
    Problem,
    Role,
    Task,
    TextPart,
    name_of,
    title_from,
    visible,
)
from forge_studio.studio.engines.base import OVERLOADED, TOO_LONG, Brief, Engine
from forge_studio.studio.events import EventHub
from forge_studio.studio.infinity import GO_ON, INFINITY, Chain
from forge_studio.studio.limits import LimitBook
from forge_studio.studio.preferences import Preferences
from forge_studio.studio.small_talk import small_talk
from forge_studio.studio.toolbox import Toolbox
from forge_studio.studio.turn import RunScope, Turn
from forge_studio.studio.waiting import STOPPED, YOUR_TURN

log = get_logger("studio.runs")
MAX_MESSAGE_CHARS = 20_000
AGAIN_AFTER_S = (2, 5, 15)  # after a connection that broke during the work, one after the other
DUEL = "duel"
OLDER_WORDS = 4  # messages of the user that still say what the work is about


def is_known(to: str) -> bool:
    return to in AGENT_NAMES or to in ("both", "team", DUEL, INFINITY)


def _known(to: str) -> str:
    if not is_known(to):
        raise ValueError("there is nobody with this name")
    return to


To = Annotated[str, AfterValidator(_known)]  # an agent, both, team, duel or infinity
Mode = Literal["talk", "ask", "ultra", "goal"]


Ask = Callable[[Agent, str], Awaitable[tuple[Message | None, "AccountError | None"]]]


@dataclass
class Run:
    id: str
    conversation: Conversation
    to: To
    scope: RunScope
    preferences: Preferences  # as they were at the start
    mode: Mode = "talk"
    small_talk: bool = False  # nothing is asked for: one short answer, without tools
    engines: dict[Agent, Engine] = field(default_factory=dict)
    task: asyncio.Task[None] | None = None


def members(to: To, preferences: Preferences) -> list[Agent]:
    """Who takes part. ForgeInfinity is asked again before each turn: see :meth:`Runs.turn`."""
    if to == "both":
        return list(VENDORS)
    if to == "team":
        team = preferences.team
        return list(dict.fromkeys(a for a in (team.planner, team.builder, team.reviewer) if a))
    if to == DUEL:
        return list(dict.fromkeys(preferences.duel.rivals))
    return [to]


def _about(conversation: Conversation, task: Task | None) -> list[str]:
    """What the work is about, the most telling text first. It chooses the tools."""
    said = [m.text for m in reversed(visible(conversation)) if m.author == "you"]
    wanted = [c.text for c in conversation.goal.criteria] if conversation.goal else []
    mine = [f"{task.title}\n{task.brief}"] if task else []
    return [*mine, *said[:1], *wanted, *said[1:OLDER_WORDS]]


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
        chain: Chain,
        extras: Callable[[], tuple[str, str]],
        interview: Callable[[], str],
        code_folder: Callable[[], Path | None],
        files: Attachments,
        ended: Callable[[str | None], None],
        *,
        max_steps: int | None,
        max_tokens: int,
    ) -> None:
        self._store = store
        self._hub = hub
        self._toolbox = toolbox
        self._engine_for = engine_for
        self._preferences = preferences
        self._scene = scene
        self._book = book
        self._chain = chain
        self._extras = extras  # the skills, and what is open beside the scene
        self._interview = interview  # how an agent asks before it builds
        self.code_folder = code_folder
        self._files = files
        self._ended = ended  # nobody works any more, and why the next request should wait
        self._max_steps = max_steps
        self._max_tokens = max_tokens
        self.current: Run | None = None
        self.duel: Callable[[Run, Message], Coroutine[Any, Any, None]]  # of :class:`Versions`

    def status(self) -> dict[str, Any] | None:
        run = self.current
        if run is None:
            return None
        return {
            "id": run.id, "conversation": run.conversation.id, "to": run.to, "mode": run.mode,
            "paused": not run.scope.going.is_set(),
        }  # fmt: skip

    async def start(
        self, conversation: Conversation, text: str, to: To, mode: Mode = "talk",
        files: Sequence[str] = (),
    ) -> Message:  # fmt: skip
        parts = await self.said(conversation, text, files)
        if not parts:
            raise StudioError("Write a message first.")
        chat = not files and small_talk(
            text, first=all(m.author == "you" for m in conversation.messages)
        )
        if to == DUEL and mode != "talk" and not chat:
            raise StudioError("A duel has its own way of working.",
                              hint="Choose Direct, or somebody else to answer.")  # fmt: skip
        run = await self.begin(conversation, to, "talk" if chat else mode)
        run.small_talk = chat
        message = Message(
            author="you", to=to, parts=parts, ask_first=mode == "ask" and not chat, small_talk=chat
        )
        if not conversation.title and not chat:
            conversation.title = title_from(text.strip() or files[0])
        self.say(conversation, message)
        self.publish(run, message)
        self._hub.publish("conversation", **conversation.head())
        if chat:
            work = self._chat(run)
        elif to == DUEL:
            work = self.duel(run, message)
        elif mode == "ultra":
            work = ultra.work(self, run)
        elif mode == "goal":
            work = goals.ask_for_criteria(self, run)
        else:
            work = self.talk(run, self._interview() if mode == "ask" else "")
        self.go(run, work)
        return message

    async def said(self, conversation: Conversation, text: str, files: Sequence[str]) -> list[Part]:
        """What the user wrote and attached, as the parts of a message."""
        text = text.strip()
        if len(text) > MAX_MESSAGE_CHARS:
            raise StudioError(f"A message can have {MAX_MESSAGE_CHARS:,} characters at most.")
        attached = await asyncio.to_thread(self._files.parts, conversation.id, files)
        return [*([TextPart(text=text)] if text else []), *attached]

    async def retry(self, conversation: Conversation, message: str, to: To) -> None:
        """Ask again after a turn that failed: the same agent, or another one that the user chose.
        A turn that said nothing is taken away; what was said or built stays, and the next one
        goes on from there."""
        last = conversation.messages[-1] if conversation.messages else None
        if last is None or last.id != message or last.status != "failed" or last.role:
            raise StudioError("This can no longer be tried again.", hint="Write a new message.")
        asked = next((m for m in reversed(conversation.messages) if m.author == "you"), None)
        answered = any(isinstance(p, ActionPart) and p.answers for p in last.parts)
        ask_first = asked is not None and asked.ask_first and not answered
        run = await self.begin(conversation, to, "ask" if ask_first else "talk")
        run.small_talk = asked is not None and asked.small_talk
        order = self._interview() if ask_first else ""
        if last.parts:
            why = last.problem.message if last.problem else "it failed."
            order = f"{GO_ON.format(name=name_of(last.author), why=why)}\n\n{order}".strip()
        else:
            conversation.messages.pop()
            self.save(conversation)
            self._hub.publish("message_gone", conversation=conversation.id, message=last.id)
        self.go(run, self._chat(run) if run.small_talk else self.talk(run, order))

    async def begin(
        self, conversation: Conversation, to: To, mode: Mode, most: int | None = None
    ) -> Run:
        """Make a run ready, with everybody's account. Nothing is said or saved yet."""
        if self.current is not None:
            raise StudioError("The agents are still working.", hint="Wait, or stop them first.")
        preferences = self._preferences()
        allowed = preferences.limits.run_tokens or self._max_tokens
        if preferences.limits.day_tokens:
            left = preferences.limits.day_tokens - self._book.today()
            if left <= 0:
                self._book.journey.limit_over()
                raise StudioError("Today's token limit is used up.", code="LIMIT_REACHED",
                                  hint="You set it under Settings, Limits.")  # fmt: skip
            allowed = min(allowed, left)
        if most is not None:  # a goal has its own limit
            allowed = most if not preferences.limits.day_tokens else min(most, allowed)
        if to == DUEL and len(members(to, preferences)) < 2:
            raise StudioError("A duel needs two agents or more.",
                              hint="Choose them below the message.")  # fmt: skip
        run = Run(new_ulid(), conversation, to, RunScope(allowed), preferences, mode)
        self.current = run
        try:
            if to == INFINITY:
                self._chain.check()
                await self._next_link(run, set())
            else:
                for agent in members(to, preferences):
                    run.engines[agent] = await self._engine_for(agent)
        except BaseException:  # nothing was said yet; the page keeps the text
            self.current = None
            raise
        return run

    def say(self, conversation: Conversation, message: Message) -> None:
        """Add what the user said to a run that is about to go. When that cannot be saved, nothing
        was said and nobody works; the page keeps the text."""
        conversation.messages.append(message)
        try:
            self._store.save(conversation)
        except BaseException:
            conversation.messages.remove(message)
            self.current = None
            raise

    def go(self, run: Run, work: Coroutine[Any, Any, None]) -> None:
        self._hub.publish("run", run=self.status())
        run.task = asyncio.create_task(self._work(run, work))

    def pause(self, paused: bool) -> None:
        """Nobody begins a turn or a tool call while a run is paused."""
        run = self.current
        if run is None:
            raise StudioError("Nobody is working.")
        if paused:
            run.scope.going.clear()
        else:
            run.scope.going.set()
        self._hub.publish("run", run=self.status())

    async def stop(self) -> None:
        run = self.current
        if run is not None and run.task is not None:
            run.task.cancel()
            await asyncio.gather(run.task, return_exceptions=True)

    # --- the work -------------------------------------------------------------------------

    async def _work(self, run: Run, work: Coroutine[Any, Any, None]) -> None:
        why: str | None = None
        try:
            await work
            why = self._unfinished(run)
        except asyncio.CancelledError:
            why = STOPPED  # every message already says so
        except ForgeError as exc:  # between the turns, such as the scene of a duel
            why = exc.message
            self._hub.publish("trouble", message=exc.message, hint=exc.hint)
        except Exception:
            log.exception("a run ended unexpectedly")
            why = "Something went wrong inside Forge Studio."
        finally:
            self.current = None
            self._hub.publish("run", run=None)
            self._ended(why)

    @staticmethod
    def _unfinished(run: Run) -> str | None:
        """Why the next request should not begin by itself: this one failed, or needs the user."""
        last, goal = run.conversation.messages[-1], run.conversation.goal
        if run.to == DUEL and not run.small_talk:
            return YOUR_TURN  # what comes next builds on the result that they choose
        if last.status == "failed":
            return last.problem.message if last.problem else "It failed."
        if run.mode == "goal" and goal is not None and goal.status not in ("met", "approved"):
            return YOUR_TURN
        return None

    async def _chat(self, run: Run) -> None:
        """One answers for all: nobody needs a plan and a review of "hello"."""
        await self.turn(
            run, run.preferences.team.builder if run.to == "team" else next(iter(run.engines))
        )

    async def talk(self, run: Run, order: str = "") -> None:
        """``order`` is for whoever comes first; the others read what came out of it."""
        if run.to == "team":
            await self._team(run, order)
            return
        for agent in list(run.engines):
            if not await self.turn(run, agent, order=order):
                break
            order = ""

    async def _team(self, run: Run, order: str = "") -> None:
        team = run.preferences.team
        if team.planner:
            if not await self.turn(run, team.planner, "planner", order=order):
                return
            order = ""
        for number in range(1, team.rounds + 1):
            built = await self.turn(run, team.builder, "builder", number, order=order)
            order = ""
            if built is None or team.reviewer is None:
                return
            review = await self.turn(run, team.reviewer, "reviewer", number)
            if review is None or review.verdict != "changes":
                return  # approved, or a reviewer that gave no clear verdict: the user decides

    async def turn(
        self,
        run: Run,
        agent: Agent,
        role: Role | None = None,
        number: int | None = None,
        *,
        order: str = "",
        task: Task | None = None,
        finish: Callable[[Message], None] = lambda _: None,
    ) -> Message | None:
        """The finished message, or None when it ended in another way.

        ``finish`` reads the answer before it is saved and shown for the last time.
        In ForgeInfinity whoever comes first in the chain answers, and not ``agent``."""

        async def ask(who: Agent, words: str) -> tuple[Message | None, AccountError | None]:
            return await self._turn(run, who, role, number, order=words, task=task, finish=finish)

        if run.to == INFINITY:
            message = await self._along_the_chain(run, agent, role, number, order, ask)
        else:
            message, _ = await ask(agent, order)
        return message if message is not None and message.status == "done" else None

    async def _next_link(self, run: Run, tried: set[Agent]) -> Agent:
        """The next one of the chain that can answer now, with its engine."""
        while agent := next((a for a in self._chain.available() if a not in tried), None):
            if agent in run.engines:
                return agent
            try:
                run.engines[agent] = await self._engine_for(agent)
                return agent
            except AccountError as exc:
                tried.add(agent)
                self._chain.ran_out(agent, exc)
        raise self._chain.nobody()

    async def _along_the_chain(
        self, run: Run, first: Agent, role: Role | None, number: int | None, order: str, ask: Ask,
    ) -> Message | None:  # fmt: skip
        """When one runs out, the next one goes on with the same work, each once at most."""
        tried: set[Agent] = set()
        words, last = order, None
        while True:
            try:
                agent = await self._next_link(run, tried)
            except AccountError as exc:
                if last is None or last.problem is None:  # they ran out in the turns before
                    last = Message(author=first, role=role, round=number, status="failed",
                                   problem=Problem(code=exc.code, message=exc.message))  # fmt: skip
                    run.conversation.messages.append(last)
                assert last.problem is not None
                last.problem.hint = exc.hint
                self.save(run.conversation)
                self.publish(run, last)
                return last
            if last is not None and last.problem is not None:
                last.problem.next = agent
                self.save(run.conversation)
                self.publish(run, last)
                self._chain.moved(last.author, agent)
                gone = GO_ON.format(name=AGENT_NAMES[last.author], why=last.problem.message)
                words = f"{gone}\n\n{order}".strip()
            message, problem = await ask(agent, words)
            if message is None or problem is None or not self._chain.passes_on(problem):
                return message
            tried.add(agent)
            self._chain.ran_out(agent, problem)
            last = message

    async def _turn(
        self, run: Run, agent: Agent, role: Role | None, number: int | None, *, order: str,
        task: Task | None, finish: Callable[[Message], None],
    ) -> tuple[Message | None, AccountError | None]:  # fmt: skip
        """One answer of one agent, and what was wrong with its account if that ended it."""
        await run.scope.going.wait()
        if run.scope.spent:
            return None, None
        apart = run.to in (INFINITY, DUEL)
        together = [] if apart else [a for a in run.engines if a != agent]
        others = together or [
            m.author for m in visible(run.conversation) if m.author not in ("you", agent)
        ]
        other = next((a for a in AGENT_NAMES if a in others), None)
        chat = run.small_talk
        amount = "auto" if agent in VENDORS else run.preferences.provider(agent).tools
        about = _about(run.conversation, task)
        tools = [] if chat else self._toolbox.tools_for(role, amount, about)
        given = await asyncio.to_thread(self._files.given, run.conversation)

        def told(so_far: Message | None = None) -> str:
            return crew.prompt(
                run.conversation, agent, role, self._scene(), order, given.text, so_far
            )

        brief = Brief(
            instructions=crew.small_talk(agent)
            if chat
            else crew.instructions(agent, role, other, *self._extras()),
            prompt=told(),
            tools=tools,
            model=run.preferences.model_of(agent),
            level="low" if chat else run.preferences.level,
            pictures=[] if chat else given.pictures,
        )
        message = Message(
            author=agent, role=role, round=number, status="working", task=task and task.title
        )
        if task is not None:
            task.message, task.agent = message.id, agent
            messages = run.conversation.messages
            self.tell_tasks(next(m for m in messages if any(t is task for t in m.tasks)))
        run.conversation.messages.append(message)
        self.publish(run, message)
        turn = Turn(
            message, self._hub, run.scope, tools=tools,
            max_steps=run.preferences.limits.steps or self._max_steps,
            run_tool=self._toolbox.call, book=self._book,
            show=lambda: self.publish(run, message),
        )  # fmt: skip
        problem: AccountError | None = None
        try:
            await self._go_on(run.engines[agent], brief, turn, lambda: told(message))
            message.status = "done"
            if role in ("reviewer", "tester"):
                message.verdict = crew.take_verdict(message)
            finish(message)
        except asyncio.CancelledError:
            message.status = "stopped"
            raise
        except ForgeError as exc:
            message.status = "failed"
            problem = exc if isinstance(exc, AccountError) else None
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
            run.conversation.project = self._toolbox.project() or run.conversation.project
            self.save(run.conversation)
            plan = agent in VENDORS and run.preferences.of(agent).via == "account"
            ended = message.problem is not None and message.problem.code == "USAGE_LIMIT"
            most = run.preferences.limits.day_tokens
            if (plan and ended) or (most and self._book.today() >= most):
                self._book.journey.limit_over()  # not for a key: its limits are often per minute
            self._book.finished(agent, message, brief.model)
            self.publish(run, message)
        return message, problem

    async def _go_on(
        self, engine: Engine, brief: Brief, turn: Turn, told: Callable[[], str]
    ) -> None:
        """Until the model is done. When its request became too long, or the connection broke, a
        fresh one goes on that holds the short of it: ``told`` gives the conversation with this
        answer so far."""
        waits = iter(AGAIN_AFTER_S)
        while True:
            steps = turn.steps
            try:
                await self._until_done(engine, brief, turn)
                return
            except AccountError as exc:
                if turn.steps > steps:
                    waits = iter(AGAIN_AFTER_S)
                if exc.code in (NO_CONNECTION, OVERLOADED) and turn.heard:
                    wait = next(waits, None)
                    if wait is None:
                        raise
                    turn.take_back()
                    self._hub.publish("trouble", message=exc.message, hint="It is tried again.")
                    await asyncio.sleep(wait)
                elif exc.code != TOO_LONG or turn.steps == steps:  # a fresh one is no shorter
                    raise
            turn.read = 0
            if turn.message.parts:
                brief = replace(brief, prompt=told(), tools=list(turn.tools.values()))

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

    def count(self, what: str) -> None:
        """For the achievements."""
        self._book.journey.count(what)

    def won(self, agent: Agent, instead_of: Agent | None) -> None:
        self._book.journey.won(agent, instead_of)

    def save(self, conversation: Conversation) -> None:
        """Keep what was done. A full disk must not take the answer away from the page, or stop
        the agents: the user is told, and the next time everything is written."""
        try:
            self._store.save(conversation)
        except StudioError as exc:
            log.warning("%s %s", exc.message, exc.hint)
            self._hub.publish("trouble", message=exc.message, hint=exc.hint)

    def tell_versions(self, conversation: Conversation, request: Message | None = None) -> None:
        """``request`` when it is a duel that is decided."""
        if request is not None:
            self._hub.publish("message", conversation=conversation.id, message=request.model_dump())
        self._hub.publish("versions", conversation=conversation.id, chosen=conversation.chosen)
        self._hub.publish("files")

    def tell_tasks(self, lead: Message) -> None:
        self._hub.publish("tasks", message=lead.id, tasks=[t.model_dump() for t in lead.tasks])

    def tell_goal(self, conversation: Conversation) -> None:
        """Save it too: a goal has to survive the end of the app."""
        self.save(conversation)
        goal = conversation.goal
        self._hub.publish(
            "goal", conversation=conversation.id, goal=goal.model_dump() if goal else None
        )

    def publish(self, run: Run, message: Message) -> None:
        self._hub.publish("message", conversation=run.conversation.id, message=message.model_dump())
