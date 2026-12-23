"""The user's own Claude Code program.

Anthropic lets people sign in to Claude Code with their plan, but not to other apps. So the Studio
runs the program the user installed, unchanged, and the user signs in inside that program. The
Studio reads its status and never sees a password or a token.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from forge_studio.logging_setup import get_logger
from forge_studio.outside import outside_program

log = get_logger("studio.claude_code")
CHECK_S = 25
INSTALL_PAGE = "https://code.claude.com/docs/en/setup"
SIGN_IN_COMMAND = "claude auth login"
# Set when the Studio itself was started from inside Claude Code.
_FROM_A_SESSION = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")


def find_program(configured: Path | None = None) -> str | None:
    if configured is not None:
        return str(configured) if configured.is_file() else None
    found = shutil.which("claude")
    if found:
        return found
    # An app started from the desktop often gets a shorter PATH than a terminal.
    places = [Path.home() / ".local/bin/claude", Path("/opt/homebrew/bin/claude"),
              Path("/usr/local/bin/claude")]  # fmt: skip
    if sys.platform == "win32":
        places = [Path.home() / ".local/bin/claude.exe",
                  Path(os.environ.get("APPDATA", "")) / "npm" / "claude.cmd"]  # fmt: skip
    return next((str(place) for place in places if place.is_file()), None)


def child_environment() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if k not in _FROM_A_SESSION}


def no_window() -> dict[str, Any]:
    """Keep Windows from opening a console next to the app."""
    if sys.platform == "win32":
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}


class ClaudeCode:
    def __init__(self, configured: Path | None = None) -> None:
        self._configured = configured
        self._status: dict[str, Any] = {"installed": False, "signed_in": False, "checked": False}

    @property
    def program(self) -> str | None:
        return find_program(self._configured)

    def status(self) -> dict[str, Any]:
        return {**self._status, "sign_in_command": SIGN_IN_COMMAND, "install_page": INSTALL_PAGE}

    async def check(self) -> dict[str, Any]:
        program = self.program
        status: dict[str, Any] = {"installed": program is not None, "signed_in": False,
                                  "checked": True}  # fmt: skip
        if program is not None:
            async with asyncio.TaskGroup() as both:  # when cancelled it waits until both have ended
                first = both.create_task(self._ask(program, "--version"))
                second = both.create_task(self._ask(program, "auth", "status", "--json"))
            version, answer = first.result(), second.result()
            status["version"] = version.split(" ")[0][:40]
            try:
                account = json.loads(answer)
            except ValueError:
                account = {}
            if isinstance(account, dict):
                status["signed_in"] = account.get("loggedIn") is True
                status["method"] = str(account.get("authMethod") or "")[:40] or None
        self._status = status
        return self.status()

    async def _ask(self, program: str, *arguments: str) -> str:
        try:
            with outside_program():
                process = await asyncio.create_subprocess_exec(
                    program, *arguments, stdin=asyncio.subprocess.DEVNULL,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
                    env=child_environment(), **no_window(),
                )  # fmt: skip
        except OSError as exc:
            log.warning("cannot start %s: %s", program, exc)
            return ""
        try:
            out, _ = await asyncio.wait_for(process.communicate(), CHECK_S)
        except TimeoutError:
            return ""
        finally:  # also when the app closes in the middle of it
            if process.returncode is None:
                with contextlib.suppress(ProcessLookupError):
                    process.kill()
                await process.wait()
        return out.decode("utf-8", "replace").strip()
