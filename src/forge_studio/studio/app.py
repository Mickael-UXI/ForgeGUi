"""The Studio put together: accounts, agents, conversations and the stage."""

from __future__ import annotations

import asyncio
import webbrowser
from pathlib import Path
from typing import TYPE_CHECKING, Any

from forge_studio import __version__
from forge_studio.backends.discovery import probe_version
from forge_studio.cli.userconfig import set_value
from forge_studio.errors import AccountError, StudioError
from forge_studio.logging_setup import get_logger
from forge_studio.studio.accounts.chatgpt import ChatGptPlan, Endpoints
from forge_studio.studio.accounts.claude_code import ClaudeCode
from forge_studio.studio.accounts.keys import ApiKey
from forge_studio.studio.conversations import AGENTS, Agent, ConversationStore
from forge_studio.studio.door import DOOR_PATH, AgentDoor
from forge_studio.studio.engines.base import Engine
from forge_studio.studio.engines.claude_code import ClaudeCodeEngine
from forge_studio.studio.events import EventHub
from forge_studio.studio.preferences import PreferenceFile, Preferences
from forge_studio.studio.runs import Runs
from forge_studio.studio.stage import Stage
from forge_studio.studio.toolbox import Toolbox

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
            "claude": ApiKey("ANTHROPIC_API_KEY"), "chatgpt": ApiKey("OPENAI_API_KEY")
        }  # fmt: skip
        self.runs = Runs(
            self.conversations, self.hub, self.toolbox, self.engine, lambda: self.preferences.value,
            self._scene_in_words, max_steps=settings.max_steps,
            max_tokens=settings.max_tokens_per_run,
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
        if self._checking is not None:
            self._checking.cancel()
            await asyncio.gather(self._checking, return_exceptions=True)
        await self.runs.stop()
        await self.stage.stop()

    # --- accounts -------------------------------------------------------------------------

    async def engine(self, agent: Agent) -> Engine:
        """The engine of the connection the user chose. Never another one: it may cost money."""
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

    def accounts(self) -> dict[str, Any]:
        plan = self.chatgpt.status()
        code = self.claude_code.status()
        sources = {agent: self.keys[agent].source() for agent in AGENTS}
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
        }  # fmt: skip

    def tell_accounts(self) -> None:
        self.hub.publish("accounts", accounts=self.accounts())

    def sign_in_chatgpt(self, account: str | None) -> dict[str, Any]:
        address = self.chatgpt.start(self.port, account)
        return {"opened": bool(self._open_browser(address)), "address": address}

    def choose(self, value: Preferences) -> None:
        self.preferences.replace(value)
        self.hub.publish("preferences", preferences=value.model_dump())
        self.tell_accounts()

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
            "home": str(self.app.home),
        }

    def delete_conversation(self, id_: str) -> None:
        run = self.runs.current
        if run is not None and run.conversation.id == id_:
            raise StudioError("The agents are still working here.", hint="Stop them first.")
        self.toolbox.forget_images(self.conversations.get(id_))
        self.conversations.delete(id_)
        self.hub.publish("conversation_deleted", id=id_)
