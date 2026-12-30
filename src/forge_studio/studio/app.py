"""The Studio put together: accounts, agents, conversations and the stage."""

from __future__ import annotations

import asyncio
import os
import time
import webbrowser
from collections.abc import Awaitable, Callable, Sequence
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast
from urllib.parse import urlsplit

from starlette.requests import Request
from starlette.responses import FileResponse, Response
from starlette.routing import Route

from forge_studio import __version__
from forge_studio.backends.discovery import probe_version
from forge_studio.cli.userconfig import set_value
from forge_studio.errors import AccountError, ForgeError, NotFound, StudioError
from forge_studio.logging_setup import get_logger
from forge_studio.models.media import MediaFile
from forge_studio.projects.store import now_iso
from forge_studio.roblox.open_cloud import API as ROBLOX
from forge_studio.roblox.open_cloud import OpenCloud
from forge_studio.studio.accounts.chatgpt import ChatGptPlan, Endpoints
from forge_studio.studio.accounts.claude_code import ClaudeCode
from forge_studio.studio.accounts.keys import ApiKey
from forge_studio.studio.accounts.reach import (
    ANTHROPIC,
    ANTHROPIC_VARIABLE,
    NO_CONNECTION,
    Detour,
    Finding,
    Way,
    look,
    way_of_app,
    way_of_claude_code,
)
from forge_studio.studio.accounts.roblox import CALLBACK_PATH as ROBLOX_CALLBACK
from forge_studio.studio.accounts.roblox import RobloxAccount, client_of
from forge_studio.studio.attachments import Attachments, files_of
from forge_studio.studio.blender_setup import SOURCE, BlenderSetup
from forge_studio.studio.bridge import PORTS, Bridge
from forge_studio.studio.cloud import Cloud, Place, place_of
from forge_studio.studio.conversations import (
    AGENT_NAMES,
    VENDORS,
    Agent,
    ConversationStore,
    title_from,
)
from forge_studio.studio.desk import (
    ask_tool,
    attachment_tools,
    code_tools,
    skill_copy_tool,
    skill_tool,
    vault_tools,
)
from forge_studio.studio.door import DOOR_PATH, AgentDoor
from forge_studio.studio.engines.base import Brief, Engine, Thinking
from forge_studio.studio.engines.claude_code import ClaudeCodeEngine
from forge_studio.studio.enhance import Improved, Wish, improve, say_hello
from forge_studio.studio.events import EventHub
from forge_studio.studio.folders import Folder, remove_folder
from forge_studio.studio.game import Game
from forge_studio.studio.infinity import INFINITY, Chain
from forge_studio.studio.journey import Journey
from forge_studio.studio.limits import LimitBook
from forge_studio.studio.market import Market, Staff
from forge_studio.studio.painting import PaintInput, paint, paint_tool
from forge_studio.studio.preferences import PreferenceFile, Preferences
from forge_studio.studio.providers import LOCAL_HOSTS, PROVIDERS
from forge_studio.studio.reasoning import estimate
from forge_studio.studio.returned import BACK_TO_THE_APP, WEB, returned
from forge_studio.studio.roblox_tools import upload_tool
from forge_studio.studio.runs import Mode, Runs, To, members
from forge_studio.studio.skills import SkillShelf
from forge_studio.studio.stage import Stage
from forge_studio.studio.studio_link import StudioLink
from forge_studio.studio.support import newer_version
from forge_studio.studio.toolbox import Toolbox
from forge_studio.studio.turn import Turn
from forge_studio.studio.uploads import Uploads, shown
from forge_studio.studio.vault import Vault, known_vaults
from forge_studio.studio.versions import Versions, Which
from forge_studio.studio.waiting import YOUR_TURN, Line, Waiting
from forge_studio.tools.registry import ToolDefinition

if TYPE_CHECKING:
    from forge_studio.context import AppContext

log = get_logger("studio")
SHOWN_OBJECTS = 40
HELLO_S = 60
FRESH_S = 60  # how long a look at a connection is good for
Why = Callable[[Agent, AccountError], Awaitable[AccountError]]


def _is_blender(path: Path) -> bool:
    """The name is checked first, so that no other program is ever started."""
    named = path.name.lower().startswith("blender") and path.is_absolute() and path.is_file()
    return named and probe_version(path) is not None


def private_folder(home: Path) -> Path:
    folder = home / "studio"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    return folder


class Explained:
    """An engine whose broken connections are looked into before anyone reads about them."""

    def __init__(self, agent: Agent, engine: Engine, why: Why) -> None:
        self._agent = agent
        self._engine = engine
        self._why = why

    async def run(self, brief: Brief, turn: Turn) -> None:
        try:
            await self._engine.run(brief, turn)
        except AccountError as exc:
            raise await self._why(self._agent, exc) from exc

    async def models(self) -> list[dict[str, str]]:
        try:
            return await self._engine.models()
        except AccountError as exc:
            raise await self._why(self._agent, exc) from exc

    async def thinking(self, model: str | None) -> Thinking:
        try:
            return await self._engine.thinking(model)
        except AccountError as exc:
            raise await self._why(self._agent, exc) from exc


class Studio:
    """Lives as long as the window. Create it inside the running event loop."""

    def __init__(
        self,
        app: AppContext,
        port: int,
        *,
        openai: Endpoints | None = None,
        anthropic_url: str | None = None,
        open_browser: Any = webbrowser.open,
        cloud_place: Place | None = None,
        blender_source: str = SOURCE,
        roblox_url: str = ROBLOX,
        bridge_ports: Sequence[int] = PORTS,
    ) -> None:
        settings = app.settings.studio
        folder = private_folder(app.home)
        self.app = app
        self.port = port
        self.hub = EventHub()
        self.door = AgentDoor()
        self.preferences = PreferenceFile(folder / "preferences.json")
        self.conversations = ConversationStore(folder / "conversations")
        self.files = Attachments(folder / "files")
        self.stage = Stage(app, self.hub)
        self.toolbox = Toolbox(app, settings.profile)
        self.toolbox.on_change = self.stage.changed
        self.chatgpt = ChatGptPlan(folder, openai)
        self.claude_code = ClaudeCode(settings.claude_path)
        self.keys: dict[Agent, ApiKey] = {
            "claude": ApiKey("ANTHROPIC_API_KEY"), "chatgpt": ApiKey("OPENAI_API_KEY"),
            **{p.id: ApiKey(p.variable) for p in PROVIDERS.values() if p.variable},
        }  # fmt: skip
        self.skills = SkillShelf(app.home / "skills", lambda: self.preferences.value.skills_off)
        self.journey = Journey(
            folder / "journey.json", self.hub, lambda: self.preferences.value.journey.zone
        )
        self.book = LimitBook(folder / "usage.json", self.hub, self.journey)
        self.vault: Vault | None = None
        self.code: Folder | None = None
        self._open_folders()
        self.toolbox.extra = self._own_tools
        self.toolbox.on_extra_change = lambda: self.hub.publish("files")
        self.toolbox.on_export = lambda: self.journey.count("exports")
        self.toolbox.on_media = self._media_changed
        self.toolbox.on_progress = lambda tool, part, words: self.hub.publish(
            "progress", tool=tool, part=round(part, 3), words=words
        )
        self.chain = Chain(
            lambda: self.preferences.value, self._ready_ones, self.book, self.tell_infinity,
        )  # fmt: skip
        self.runs = Runs(
            self.conversations, self.hub, self.toolbox, self.engine, lambda: self.preferences.value,
            self._scene_in_words, self.book, self.chain, self._extras_in_words,
            self.skills.interview,
            lambda: self.code.root if self.code else None, self.files, self._run_ended,
            max_steps=settings.max_steps, max_tokens=settings.max_tokens_per_run,
        )  # fmt: skip
        self.line = Line(
            folder / "line.json", lambda line: self.hub.publish("line", line=line.state()),
            self._begin_waiting, lambda: self.runs.current is not None,
        )  # fmt: skip
        self._following: asyncio.Task[None] | None = None
        self._closing = False
        self.versions = Versions(
            app, self.stage, folder / "versions", self.runs,
            lambda which: self.vault if which == "vault" else self.code,
        )  # fmt: skip
        self._anthropic_url = anthropic_url
        self.detour = Detour()
        self.detour.ignore(self.preferences.value.direct)
        self._looked: dict[Agent, float] = {}
        self._reach: dict[Agent, dict[str, Any]] = {}  # what the last look at each way found
        self._open_browser = open_browser
        self._checking: list[asyncio.Task[None]] = []
        self.update: dict[str, str] | None = None  # a newer version of the app
        place = cloud_place or place_of(settings.cloud_url, settings.cloud_key)
        self.cloud = Cloud(folder, place, self.tell_cloud)
        self.market = Market(self.cloud, folder / "market", app.home / "downloads")
        self.staff = Staff(self.cloud, self.market)
        self.roblox = RobloxAccount(folder, client_of(settings.roblox_client), roblox_url)
        self.uploads = Uploads(
            app, self.roblox, OpenCloud(self.roblox.headers, roblox_url),
            folder / "uploads.json", self.tell_roblox,
        )  # fmt: skip
        self.link = StudioLink(
            folder / "studio_plugin.json",
            self._open_bridge,
            bridge_ports,
            self.tell_roblox,
        )
        self.game = Game(self)
        self.bridge = Bridge(
            [
                *self.link.routes(),
                Route(ROBLOX_CALLBACK, self._roblox_returned),
                Route("/static/callback.css", lambda _: FileResponse(WEB / "callback.css")),
            ],
            bridge_ports,
        )
        self._ending: asyncio.Task[None] | None = None
        self.blender_setup = BlenderSetup(
            app.home, lambda now: self.hub.publish("blender_setup", setup=now),
            self.look_for_blender, blender_source,
        )  # fmt: skip

    async def start(self) -> None:
        self.stage.start()
        await self.link.start()
        work = [self._check_vendors(), self.check_updates()]
        if self.cloud.configured:
            work.append(self.cloud.keep())
        self._checking = [asyncio.create_task(one) for one in work]

    async def _check_vendors(self) -> None:
        """In the background, because asking the program takes a second or two."""
        await self.claude_code.check()
        self.tell_accounts()
        state = self.accounts()
        await asyncio.gather(*(self.check(a) for a in VENDORS if state[a]["ready"]))

    async def stop(self) -> None:
        self._closing = True
        self.hub.close()
        self.journey.save()
        for task in self._checking:
            task.cancel()
        await asyncio.gather(*self._checking, return_exceptions=True)
        await self.blender_setup.cancel()
        await self.runs.stop()
        await self.link.close()
        await self.bridge.close()
        await self.stage.stop()
        self.detour.ignore(False)

    async def check_updates(self, *, asked: bool = False) -> None:
        if asked or self.preferences.value.updates:
            self.update = await newer_version()
            if self.update:
                self.hub.publish("update", update=self.update)

    # --- messages -------------------------------------------------------------------------

    async def send(
        self, id_: str, text: str, to: To, mode: Mode, files: list[str]
    ) -> dict[str, Any]:
        """Start with a message, or put it in the line when the agents still work."""
        conversation = self.conversations.get(id_)
        if self.runs.current is None:
            sent = await self.runs.start(conversation, text, to, mode, files)
            self.versions.forget(id_)  # what was corrected is settled now
            return sent.model_dump()
        parts = await self.runs.said(conversation, text, files)  # wrong ones are refused at once
        if not parts:
            raise StudioError("Write a message first.")
        if not conversation.title:  # a new one: it has to be there after the end of the app
            conversation.title = title_from(text.strip() or files[0])
            self.conversations.save(conversation)
            self.hub.publish("conversation", **conversation.head())
        return {"waits": self.line.add(Waiting(
            conversation=id_, title=conversation.title, text=text.strip(), to=to, mode=mode,
            files=files,
        ))}  # fmt: skip

    async def _begin_waiting(self, one: Waiting) -> None:
        conversation = self.conversations.get(one.conversation)
        await self.runs.start(conversation, one.text, one.to, cast("Mode", one.mode), one.files)
        self.versions.forget(one.conversation)

    async def decide(self, id_: str, message: str) -> None:
        """The user takes one result of a duel. What waited for that goes on."""
        await self.versions.decide(self.conversations.get(id_), message)
        if self.line.why == YOUR_TURN:
            await self.line.go()

    def _run_ended(self, why: str | None) -> None:
        if self._closing:
            return
        if why is not None:
            self.line.hold(why)
        self._following = asyncio.create_task(self.line.next())

    # --- accounts -------------------------------------------------------------------------

    def _ways(self, agent: Agent) -> list[Way]:
        """The addresses that the connection the user chose needs."""
        if self.detour.ignored and agent == "claude":
            return [way_of_app("Claude", self._anthropic_url or ANTHROPIC)]
        if agent in PROVIDERS:
            return [way_of_app(PROVIDERS[agent].name, self._address(agent))]
        by_key = self.preferences.value.of(agent).via == "key"
        if agent == "chatgpt":
            places = self.chatgpt.endpoints
            used = [places.api] if by_key else [places.token, places.api]
            return [way_of_app("ChatGPT", address) for address in used]
        if not by_key:
            way = way_of_claude_code()
            return [way] if way else []
        # Anthropic's library reads this variable when it gets no address.
        own = "" if self._anthropic_url else os.environ.get(ANTHROPIC_VARIABLE, "")
        return [way_of_app("Claude", self._anthropic_url or own or ANTHROPIC,
                           ANTHROPIC_VARIABLE if own else "")]  # fmt: skip

    def new_way(self, agent: Agent) -> None:
        """After a new key or sign-in: what was found before says nothing any more."""
        self._reach.pop(agent, None)
        self.chain.wake(agent)
        self.tell_accounts()

    async def _look(self, agent: Agent) -> dict[str, Any]:
        """Only the way there, which takes a moment."""
        ways = self._ways(agent)
        found = await asyncio.gather(*(look(way) for way in ways))
        first = next((f for f in found if not f.ok), Finding(True))
        first.notes = list(dict.fromkeys(note for f in found for note in f.notes))
        shown = {**first.shown(), "at": now_iso(), "answered": None}
        if self._ways(agent) == ways:  # else the user chose another way meanwhile
            self._reach[agent] = shown
            self._looked[agent] = time.monotonic()
        return shown

    async def check(self, agent: Agent, *, answer: bool = False) -> dict[str, Any]:
        """Look at a connection from one end to the other. ``answer`` asks the model for one word,
        which uses a little of the plan or the key."""
        if agent == "claude" and self.preferences.value.claude.via == "account":
            await self.claude_code.check()
        shown = await self._look(agent)
        if answer and shown["ok"]:
            try:
                engine = await self._engine(agent)
                model = self.preferences.value.model_of(agent)
                async with asyncio.timeout(HELLO_S):
                    shown["answered"] = await say_hello(engine, agent, model, self.book)
                if not shown["answered"]:
                    shown |= {"ok": False, "message": f"{AGENT_NAMES[agent]} gave no answer.",
                              "hint": "Try again."}  # fmt: skip
            except TimeoutError:
                shown |= {"ok": False, "message": f"{AGENT_NAMES[agent]} gave no answer.",
                          "hint": "It can be reached, but took too long. Try again."}  # fmt: skip
            except AccountError as exc:
                exc = self._blocked_program(agent, exc)
                shown |= {"ok": False, "message": exc.message, "hint": exc.hint}
        self.tell_accounts()
        return shown

    def _blocked_program(self, agent: Agent, exc: AccountError) -> AccountError:
        """Explain a connection that failed although this app itself gets through."""
        if exc.code != NO_CONNECTION:
            return exc
        by_program = agent == "claude" and self.preferences.value.claude.via == "account"
        if by_program:
            hint = ("Forge Studio itself can reach Claude from this computer. Allow the program "
                    "Claude Code in the firewall or antivirus, then try again.")  # fmt: skip
        else:
            hint = "It can be reached again now. Try again."
        return AccountError(exc.message, hint=hint, code=NO_CONNECTION, action="retry")

    async def why(self, agent: Agent, exc: AccountError) -> AccountError:
        """The cause of a broken connection instead of its symptom."""
        if exc.code != NO_CONNECTION:
            return exc
        found = await self.check(agent)
        if found["ok"]:
            return self._blocked_program(agent, exc)
        return AccountError(found["message"], hint=found["hint"], code=NO_CONNECTION,
                            action="retry")  # fmt: skip

    async def engine(self, agent: Agent) -> Engine:
        """The engine of the connection the user chose. Never another one: it may cost money."""
        try:
            engine = await self._engine(agent)  # says what is missing without any connection
        except AccountError as exc:
            raise await self.why(agent, exc) from exc
        old = self._reach.get(agent)
        if not (old and old["ok"] and time.monotonic() - self._looked[agent] < FRESH_S):
            # Claude Code alone would try for minutes before it says that there is no connection.
            found = await self._look(agent)
            self.tell_accounts()
            if not found["ok"]:
                raise AccountError(found["message"], hint=found["hint"], code=NO_CONNECTION,
                                   action="retry")  # fmt: skip
        return Explained(agent, engine, self.why)

    async def _engine(self, agent: Agent) -> Engine:
        if agent in PROVIDERS:
            return self._provider_engine(agent)
        by_key = self.preferences.value.of(agent).via == "key"
        key = self.keys[agent].read() if by_key else None
        name = "Claude" if agent == "claude" else "ChatGPT"
        if by_key and not key:
            raise AccountError(f"{name} has no API key yet.", hint="Add it under Accounts.",
                               action="connect")  # fmt: skip
        if agent == "chatgpt":
            from forge_studio.studio.engines.openai_responses import (  # noqa: PLC0415 - slow
                OpenAIEngine,
            )

            async def token() -> str:
                return key or await self.chatgpt.access_token()

            await token()  # a missing sign-in is known before anything is said
            return OpenAIEngine(token, plan=not by_key, base_url=self.chatgpt.endpoints.api)
        if key:
            from forge_studio.studio.engines.anthropic_messages import (  # noqa: PLC0415 - slow
                AnthropicEngine,
            )

            return AnthropicEngine(key, base_url=self._anthropic_url)
        status = self.claude_code.status()
        if not status["signed_in"]:
            status = await self.claude_code.check()
        program = self.claude_code.program
        if program is None or not status["installed"]:
            raise AccountError("Claude Code is not installed on this computer.",
                               hint="Install it, or use an API key.", action="connect")  # fmt: skip
        if not status["signed_in"]:
            raise AccountError("Claude Code is not signed in.",
                               hint="Sign in once in a terminal; Accounts shows how.",
                               action="connect")  # fmt: skip
        return ClaudeCodeEngine(
            program,
            lambda turn, brief: self.door.open(
                turn, brief, f"http://127.0.0.1:{self.port}{DOOR_PATH}"
            ),
            private_folder(self.app.home) / "claude",
            self.detour.settings_of_claude_code,
        )

    def _address(self, agent: Agent) -> str:
        return (self.preferences.value.provider(agent).address or PROVIDERS[agent].address).strip()

    def _provider_engine(self, agent: Agent) -> Engine:
        from forge_studio.studio.engines.chat_completions import (  # noqa: PLC0415 - slow
            ChatEngine,
        )

        provider, address = PROVIDERS[agent], self._address(agent)
        parts = urlsplit(address)
        local = parts.hostname in LOCAL_HOSTS
        if not parts.hostname or parts.scheme not in ("https", "http"):
            raise AccountError(f"{provider.name} has no address yet.", action="connect",
                               hint="Write it under Accounts, for example https://host/v1.")  # fmt: skip
        if parts.scheme == "http" and not local:
            raise AccountError(f"The address of {provider.name} must begin with https.",
                               hint="Without it others in the network can read everything.",
                               action="connect")  # fmt: skip
        key = self.keys[agent].read() if agent in self.keys else None
        if provider.variable and not key and not (provider.kind == "own" and local):
            raise AccountError(f"{provider.name} has no API key yet.", hint="Add it under Accounts.",
                               action="connect")  # fmt: skip
        return ChatEngine(provider, address, key)

    def _provider_state(self, agent: Agent) -> dict[str, Any]:
        provider, chosen = PROVIDERS[agent], self.preferences.value.provider(agent)
        source = self.keys[agent].source() if agent in self.keys else None
        reachable = bool(source) or provider.kind == "local" or (
            provider.kind == "own" and bool(chosen.address)
        )  # fmt: skip
        return {
            **provider.shown(), "address": self._address(agent), "source": source,
            "ready": reachable and bool(chosen.model), "reach": self._reach.get(agent),
        }  # fmt: skip

    def who_answers(self, to: str) -> list[Agent]:
        """Who takes part when a message goes to ``to``; in ForgeInfinity who is first now."""
        if to == INFINITY:
            self.chain.check()
            return self.chain.available()[:1]
        return members(to, self.preferences.value)

    async def thinking(self, agents: list[Agent]) -> list[dict[str, Any]]:
        """For the reasoning meter: the levels of each agent's model and what an answer costs."""
        found = []
        for agent in agents:
            engine = await self.engine(agent)
            model = self.preferences.value.model_of(agent)
            about = await engine.thinking(model)
            own = self.book.by_level(agent, model)
            plan = agent in VENDORS and self.preferences.value.of(agent).via == "account"
            found.append({
                "agent": agent, "model": about.model, "plan": plan,
                "levels": {level: estimate(level, own, about.price) for level in about.levels},
            })  # fmt: skip
        return found

    async def improve(self, agent: Agent, wish: Wish) -> Improved:
        """The prompt improver. It answers with text and changes nothing."""
        engine = await self.engine(agent)
        about = f"The scene now: {self._scene_in_words()}"
        model = self.preferences.value.model_of(agent)
        better = await improve(engine, agent, model, wish, about, self.book)
        if not better.text:
            raise StudioError(f"{AGENT_NAMES[agent]} gave no answer.", hint="Try again.")
        return better

    # --- folders --------------------------------------------------------------------------

    def _open_folders(self) -> None:
        """Open what the preferences name. A folder that is gone is closed, not an error."""
        chosen = self.preferences.value
        self.vault, self.code = None, None
        try:
            if chosen.vault.path:
                self.vault = Vault(Path(chosen.vault.path))
        except ForgeError as exc:
            log.warning("the vault cannot be opened: %s", exc)
        try:
            if chosen.code.path:
                self.code = Folder(Path(chosen.code.path), private_folder(self.app.home) / "bin")
        except ForgeError as exc:
            log.warning("the code folder cannot be opened: %s", exc)
        places: tuple[tuple[Which, Folder | None], ...] = (
            ("vault", self.vault), ("code", self.code)
        )  # fmt: skip
        for which, folder in places:
            if folder is not None:
                folder.before_change = partial(self._before_change, which, folder)

    def _before_change(self, which: Which, folder: Folder, names: list[str]) -> None:
        self.versions.before_change(which, folder, names)

    def folder(self, which: str) -> Folder:
        found = {"vault": self.vault, "code": self.code}.get(which)
        if found is None:
            raise NotFound("No folder is open here.", hint="Choose one first.")
        return found

    def open_folder(self, which: str, path: str | None) -> None:
        if which not in ("vault", "code"):
            raise NotFound("There is no such place.")
        if path is not None:
            # Say what is wrong with it before the old one is closed.
            opened = Vault(Path(path)) if which == "vault" else Folder(Path(path), self.app.home)
            path = str(opened.root)
        value = self.preferences.value.model_copy(deep=True)
        (value.vault if which == "vault" else value.code).path = path
        self.choose(value)

    def folders(self) -> dict[str, Any]:
        return {
            "vault": {"path": str(self.vault.root), "name": self.vault.name} if self.vault else None,
            "code": {"path": str(self.code.root), "name": self.code.root.name}
            if self.code else None,
            "vaults": known_vaults(),
        }  # fmt: skip

    def _own_tools(self) -> list[ToolDefinition]:
        chosen = self.preferences.value
        run = self.runs.current
        # Nobody sits beside a persistent run, so a question would only stop it.
        tools = [] if run is not None and run.mode == "goal" else [ask_tool()]
        if self.skills.active():
            tools.append(skill_tool(self.skills))
        if run is not None and any(files_of(m) for m in run.conversation.messages):
            tools += attachment_tools(self.app, self.files, run.conversation.id)
        if self.keys["chatgpt"].source():
            tools.append(paint_tool(self.keys["chatgpt"], self.chatgpt.endpoints.api))
        if self.roblox.via:
            tools.append(upload_tool(self.uploads))
        if self.link.connected:
            tools += self.game.tools()
        if self.vault is not None and chosen.vault.agents:
            tools += vault_tools(self.vault)
        if self.code is not None and chosen.code.agents:
            tools += code_tools(self.code)
            if self.skills.active():
                tools.append(skill_copy_tool(self.skills, self.code))
        return tools

    async def paint(self, params: PaintInput) -> MediaFile:
        file, _, _ = await paint(self.app, self.keys["chatgpt"], params, self.chatgpt.endpoints.api)
        self._media_changed()
        return file

    def _extras_in_words(self) -> tuple[str, str]:
        chosen, place = self.preferences.value, ""
        if self.vault is not None and chosen.vault.agents:
            place += f"- The user's Obsidian vault {self.vault.name!r} is open: the vault_ tools.\n"
        if self.code is not None and chosen.code.agents:
            place += f"- The user's code folder {self.code.root.name!r} is open: the code_ tools.\n"
        if self.link.connected:
            place += "- A game is open in the user's Roblox Studio: the roblox_ tools reach it.\n"
        return self.skills.in_words(), place

    def accounts(self) -> dict[str, Any]:
        plan = self.chatgpt.status()
        code = self.claude_code.status()
        sources = {agent: self.keys[agent].source() for agent in VENDORS}
        chosen = self.preferences.value
        return {
            "claude": {
                "via": chosen.claude.via,
                "account": code,
                "key": {"source": sources["claude"], "variable": self.keys["claude"].variable},
                "ready": bool(sources["claude"]) if chosen.claude.via == "key"
                else bool(code["signed_in"]),
                "reach": self._reach.get("claude"),
            },
            "chatgpt": {
                "via": chosen.chatgpt.via,
                "account": plan,
                "key": {"source": sources["chatgpt"], "variable": self.keys["chatgpt"].variable},
                "ready": bool(sources["chatgpt"]) if chosen.chatgpt.via == "key"
                else plan["signed_in"] and plan["plan_allowed"],
                "reach": self._reach.get("chatgpt"),
            },
            "providers": [self._provider_state(id_) for id_ in PROVIDERS],
        }  # fmt: skip

    def _ready_ones(self) -> list[Agent]:
        """Those that are connected and have a model, whatever their connection is like now."""
        state = self.accounts()
        providers = [p["id"] for p in state["providers"] if p["ready"]]
        return [a for a in VENDORS if state[a]["ready"]] + providers

    def tell_accounts(self) -> None:
        self.hub.publish("accounts", accounts=self.accounts())
        self.tell_infinity()

    def tell_infinity(self) -> None:
        self.hub.publish("infinity", infinity=self.chain.state())

    def sign_in_chatgpt(self, account: str | None) -> dict[str, Any]:
        address = self.chatgpt.start(self.port, account)
        return {"opened": bool(self._open_browser(address)), "address": address}

    @property
    def locked(self) -> bool:
        """Whether somebody has to sign in before anything else works."""
        return self.cloud.configured and not self.cloud.inside

    def person(self) -> dict[str, Any]:
        return {"required": self.cloud.configured, **self.cloud.state()}

    def tell_cloud(self) -> None:
        self.hub.publish("cloud", cloud=self.person())
        self.tell_infinity()
        if self.locked and self.runs.current is not None:
            self._ending = asyncio.create_task(self.runs.stop())

    async def sign_in_discord(self) -> dict[str, Any]:
        address = await self.cloud.start(self.port)
        return {"opened": bool(self._open_browser(address)), "address": address}

    # --- Roblox ---------------------------------------------------------------------------

    def _media_changed(self) -> None:
        self.hub.publish("media")
        active, shown = self.app.projects.active, self.stage.state["project"]
        if active is not None and (shown is None or shown["slug"] != active.slug):
            self.stage.changed()  # the first file of all makes a project by itself

    def roblox_state(self) -> dict[str, Any]:
        return {
            "account": self.roblox.state(), "link": self.link.state(),
            "uploads": [shown(u) for u in self.uploads.all()],
        }  # fmt: skip

    def tell_roblox(self) -> None:
        self.hub.publish("roblox", roblox=self.roblox_state())

    def open_page(self, address: str) -> bool:
        return bool(self._open_browser(address))

    async def _open_bridge(self) -> int:
        return await self.bridge.open()

    async def sign_in_roblox(self) -> dict[str, Any]:
        address = self.roblox.start(await self.bridge.open())
        return {"opened": bool(self._open_browser(address)), "address": address}

    async def _roblox_returned(self, request: Request) -> Response:
        """The browser comes back from Roblox, to the door that keeps its address."""
        title, text = "Roblox is connected", BACK_TO_THE_APP
        try:
            await self.roblox.finish(dict(request.query_params))
        except ForgeError as problem:
            title, text = problem.message, problem.hint or ""
        self.tell_roblox()
        return returned(self, request, title, text)

    def choose(self, value: Preferences) -> None:
        old = self.preferences.value
        self.preferences.replace(value)
        self.detour.ignore(value.direct)
        for agent in AGENT_NAMES:  # another way: what was found about the old one is no news
            changed = (
                old.of(agent).via != value.of(agent).via if agent in VENDORS
                else old.provider(agent).address != value.provider(agent).address
            )  # fmt: skip
            if changed or old.direct != value.direct:
                self._reach.pop(agent, None)
                self.chain.wake(agent)
        if (old.vault.path, old.code.path) != (value.vault.path, value.code.path):
            self._open_folders()
            self.hub.publish("folders", folders=self.folders())
        self.hub.publish("preferences", preferences=value.model_dump())
        others = {"level", "tabs", "look", "toured"}  # say nothing about accounts
        if old.model_dump(exclude=others) != value.model_dump(exclude=others):
            self.tell_accounts()  # and who is next in ForgeInfinity

    def keep_tabs(self, tabs: list[str]) -> None:
        """Quietly: the page that asked already shows them."""
        value = self.preferences.value.model_copy(update={"tabs": tabs})
        self.preferences.replace(Preferences.model_validate(value.model_dump()))

    async def look_for_blender(self, path: Path | None) -> None:
        """Search again, or use the program the user pointed at and remember it."""
        if path is not None:
            if not await asyncio.to_thread(_is_blender, path):
                raise StudioError("This file is not Blender.", hint="Choose the program itself, for "
                                  "example blender.exe in the folder where it is installed.")  # fmt: skip
            set_value("blender.path", str(path))
            self.app.settings.blender.path = path
        self.app.backend.look_again()
        await self.stage.refresh()

    # --- state ----------------------------------------------------------------------------

    def _scene_in_words(self) -> str:
        state = self.stage.state
        if state["blender"] != "ready":
            return "Blender is not ready."
        project = state["project"]
        names = [item["name"] for item in state["objects"]]
        listed = ", ".join(names[:SHOWN_OBJECTS]) + (", ..." if len(names) > SHOWN_OBJECTS else "")
        return (
            f"project {project['name']!r}" if project else "no project is open"
        ) + f"; {len(names)} object(s)" + (f": {listed}" if names else "")  # fmt: skip

    def state(self) -> dict[str, Any]:
        return {
            "seq": self.hub.seq,
            "version": __version__,
            "update": self.update,
            "cloud": self.person(),
            "accounts": self.accounts(),
            "preferences": self.preferences.value.model_dump(),
            "conversations": self.conversations.heads(),
            "run": self.runs.status(),
            "line": self.line.state(),
            "stage": self.stage.state,
            "blender_setup": self.blender_setup.state(),
            "limits": {
                "max_steps": self.app.settings.studio.max_steps,
                "max_tokens": self.app.settings.studio.max_tokens_per_run,
            },
            "usage": self.book.state(),
            "infinity": self.chain.state(),
            "folders": self.folders(),
            "roblox": self.roblox_state(),
            "home": str(self.app.home),
        }

    async def delete_conversation(self, id_: str) -> None:
        run = self.runs.current
        if run is not None and run.conversation.id == id_:
            raise StudioError("The agents are still working here.", hint="Stop them first.")
        self.toolbox.forget_images(self.conversations.get(id_))
        self.line.forget(id_)
        self.conversations.delete(id_)
        self.versions.forget(id_)
        self.hub.publish("conversation_deleted", id=id_)
        await asyncio.to_thread(self.files.forget, id_)
        await asyncio.to_thread(remove_folder, self.versions.folder(id_))
