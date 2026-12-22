"""The Studio put together: accounts, agents, conversations and the stage."""

from __future__ import annotations

import asyncio
import webbrowser
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from forge_studio import __version__
from forge_studio.backends.discovery import probe_version
from forge_studio.cli.userconfig import set_value
from forge_studio.errors import AccountError, ForgeError, NotFound, StudioError
from forge_studio.logging_setup import get_logger
from forge_studio.models.media import MediaFile
from forge_studio.studio.accounts.chatgpt import ChatGptPlan, Endpoints
from forge_studio.studio.accounts.claude_code import ClaudeCode
from forge_studio.studio.accounts.keys import ApiKey
from forge_studio.studio.conversations import AGENT_NAMES, VENDORS, Agent, ConversationStore
from forge_studio.studio.desk import code_tools, skill_tool, vault_tools
from forge_studio.studio.door import DOOR_PATH, AgentDoor
from forge_studio.studio.engines.base import Engine
from forge_studio.studio.engines.claude_code import ClaudeCodeEngine
from forge_studio.studio.enhance import Improved, improve
from forge_studio.studio.events import EventHub
from forge_studio.studio.folders import Folder
from forge_studio.studio.journey import Journey
from forge_studio.studio.limits import LimitBook
from forge_studio.studio.painting import PaintInput, paint, paint_tool
from forge_studio.studio.preferences import PreferenceFile, Preferences
from forge_studio.studio.providers import LOCAL_HOSTS, PROVIDERS
from forge_studio.studio.reasoning import estimate
from forge_studio.studio.runs import Runs
from forge_studio.studio.skills import SkillShelf
from forge_studio.studio.stage import Stage
from forge_studio.studio.toolbox import Toolbox
from forge_studio.studio.vault import Vault, known_vaults
from forge_studio.studio.versions import Versions, Which
from forge_studio.tools.registry import ToolDefinition

if TYPE_CHECKING:
    from forge_studio.context import AppContext

log = get_logger("studio")
SHOWN_OBJECTS = 40


def _is_blender(path: Path) -> bool:
    """The name is checked first, so that no other program is ever started."""
    named = path.name.lower().startswith("blender") and path.is_absolute() and path.is_file()
    return named and probe_version(path) is not None


def private_folder(home: Path) -> Path:
    folder = home / "studio"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    return folder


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
    ) -> None:
        settings = app.settings.studio
        folder = private_folder(app.home)
        self.app = app
        self.port = port
        self.hub = EventHub()
        self.door = AgentDoor()
        self.preferences = PreferenceFile(folder / "preferences.json")
        self.conversations = ConversationStore(folder / "conversations")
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
        self.toolbox.on_media = lambda: self.hub.publish("media")
        self.toolbox.on_progress = lambda tool, part, words: self.hub.publish(
            "progress", tool=tool, part=round(part, 3), words=words
        )
        self.runs = Runs(
            self.conversations, self.hub, self.toolbox, self.engine, lambda: self.preferences.value,
            self._scene_in_words, self.book, self._extras_in_words,
            lambda: self.code.root if self.code else None, max_steps=settings.max_steps,
            max_tokens=settings.max_tokens_per_run,
        )  # fmt: skip
        self.versions = Versions(
            app, self.stage, folder / "versions", self.runs,
            lambda which: self.vault if which == "vault" else self.code,
        )  # fmt: skip
        self._anthropic_url = anthropic_url
        self._open_browser = open_browser
        self._checking: asyncio.Task[None] | None = None

    async def start(self) -> None:
        self.stage.start()
        self._checking = asyncio.create_task(self._check_claude())

    async def _check_claude(self) -> None:
        """In the background, because asking the program takes a second or two."""
        await self.claude_code.check()
        self.tell_accounts()

    async def stop(self) -> None:
        self.hub.close()
        self.journey.save()
        if self._checking is not None:
            self._checking.cancel()
            await asyncio.gather(self._checking, return_exceptions=True)
        await self.runs.stop()
        await self.stage.stop()

    # --- accounts -------------------------------------------------------------------------

    async def engine(self, agent: Agent) -> Engine:
        """The engine of the connection the user chose. Never another one: it may cost money."""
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
            "ready": reachable and bool(chosen.model),
        }  # fmt: skip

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

    async def improve(self, agent: Agent, text: str) -> Improved:
        """The prompt improver. It answers with text and changes nothing."""
        engine = await self.engine(agent)
        about = f"The scene now: {self._scene_in_words()}"
        model = self.preferences.value.model_of(agent)
        better = await improve(engine, agent, model, text, about, self.book)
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
        tools = [skill_tool(self.skills)] if self.skills.active() else []
        if self.keys["chatgpt"].source():
            tools.append(paint_tool(self.keys["chatgpt"], self.chatgpt.endpoints.api))
        if self.vault is not None and chosen.vault.agents:
            tools += vault_tools(self.vault)
        if self.code is not None and chosen.code.agents:
            tools += code_tools(self.code)
        return tools

    async def paint(self, params: PaintInput) -> MediaFile:
        file, _, _ = await paint(self.app, self.keys["chatgpt"], params, self.chatgpt.endpoints.api)
        self.hub.publish("media")
        return file

    def _extras_in_words(self) -> tuple[str, str]:
        chosen, place = self.preferences.value, ""
        if self.vault is not None and chosen.vault.agents:
            place += f"- The user's Obsidian vault {self.vault.name!r} is open: the vault_ tools.\n"
        if self.code is not None and chosen.code.agents:
            place += f"- The user's code folder {self.code.root.name!r} is open: the code_ tools.\n"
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
            },
            "chatgpt": {
                "via": chosen.chatgpt.via,
                "account": plan,
                "key": {"source": sources["chatgpt"], "variable": self.keys["chatgpt"].variable},
                "ready": bool(sources["chatgpt"]) if chosen.chatgpt.via == "key"
                else plan["signed_in"] and plan["plan_allowed"],
            },
            "providers": [self._provider_state(id_) for id_ in PROVIDERS],
        }  # fmt: skip

    def tell_accounts(self) -> None:
        self.hub.publish("accounts", accounts=self.accounts())

    def sign_in_chatgpt(self, account: str | None) -> dict[str, Any]:
        address = self.chatgpt.start(self.port, account)
        return {"opened": bool(self._open_browser(address)), "address": address}

    def choose(self, value: Preferences) -> None:
        old = self.preferences.value
        self.preferences.replace(value)
        if (old.vault.path, old.code.path) != (value.vault.path, value.code.path):
            self._open_folders()
            self.hub.publish("folders", folders=self.folders())
        self.hub.publish("preferences", preferences=value.model_dump())
        others = {"level", "tabs", "look"}  # say nothing about accounts
        if old.model_dump(exclude=others) != value.model_dump(exclude=others):
            self.tell_accounts()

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
            "accounts": self.accounts(),
            "preferences": self.preferences.value.model_dump(),
            "conversations": self.conversations.heads(),
            "run": self.runs.status(),
            "stage": self.stage.state,
            "limits": {
                "max_steps": self.app.settings.studio.max_steps,
                "max_tokens": self.app.settings.studio.max_tokens_per_run,
            },
            "usage": self.book.state(),
            "folders": self.folders(),
            "home": str(self.app.home),
        }

    def delete_conversation(self, id_: str) -> None:
        run = self.runs.current
        if run is not None and run.conversation.id == id_:
            raise StudioError("The agents are still working here.", hint="Stop them first.")
        self.toolbox.forget_images(self.conversations.get(id_))
        self.conversations.delete(id_)
        self.versions.forget(id_)
        self.hub.publish("conversation_deleted", id=id_)
