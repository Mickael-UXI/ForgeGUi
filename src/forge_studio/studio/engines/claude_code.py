"""Claude through the Claude Code program that the user installed and signed in to.

The program runs unchanged and once per turn. It gets no tools of its own (``--tools ""``), only
the Studio's MCP address, so every change still passes the toolbox and its permission question.
Flags and messages: code.claude.com/docs/en/headless and version 2.1.355 of the program.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import re
import tempfile
from collections import deque
from collections.abc import Callable
from pathlib import Path
from typing import Any

from forge_studio.errors import AccountError, StudioError
from forge_studio.logging_setup import get_logger
from forge_studio.outside import outside_program
from forge_studio.security.secrets import redact_text
from forge_studio.studio.accounts.claude_code import SIGN_IN_COMMAND, child_environment, no_window
from forge_studio.studio.accounts.reach import NO_CONNECTION
from forge_studio.studio.engines.base import OVERLOADED, Brief, Thinking, says_too_long, too_long
from forge_studio.studio.limits import window_of_claude_code
from forge_studio.studio.reasoning import ALL, nearest
from forge_studio.studio.turn import Turn

log = get_logger("studio.claude_code")
SERVER = "forge"
PASS_VARIABLE = "FORGE_STUDIO_TURN"  # noqa: S105 - a variable's name
MAX_LINE = 32 * 1024 * 1024  # a line can carry a whole picture
TOOL_CALL_MS = 6 * 60 * 60 * 1000  # a call can wait hours for the user's permission
STOP_S = 5
# How the program names a connection that failed: "API Error: Connection refused — … (ECONNREFUSED)".
_NO_WAY = re.compile(
    r"\b(ECONN\w+|ENOTFOUND|EAI_AGAIN|ETIMEDOUT|EHOSTUNREACH|ENETUNREACH|\w*CERT_\w+)\b"
    r"|connection (error|refused|closed)|unable to connect|fetch failed", re.I
)  # fmt: skip
_MODEL = re.compile(r"[\w.:/@][\w.:/@\[\]-]*")

# Opens the Studio's MCP address for one turn: gives (address, password, close).
OpenDoor = Callable[[Turn, Brief], tuple[str, str, Callable[[], None]]]


class ClaudeCodeEngine:
    def __init__(
        self, program: str, open_door: OpenDoor, folder: Path,
        settings: Callable[[], dict[str, Any] | None] = lambda: None,
    ) -> None:  # fmt: skip
        self._settings = settings  # what wins over the user's settings of the program, if anything
        self._program = program
        self._open_door = open_door
        self._folder = folder  # an empty place to run in: no project files, no CLAUDE.md

    async def models(self) -> list[dict[str, str]]:
        """The program has no command that lists models; these names always mean the newest."""
        return [
            {"id": "opus", "name": "Opus"},
            {"id": "sonnet", "name": "Sonnet"},
            {"id": "haiku", "name": "Haiku"},
        ]

    async def thinking(self, model: str | None) -> Thinking:
        return Thinking(model, dict(ALL))

    async def run(self, brief: Brief, turn: Turn) -> None:
        turn.message.level = brief.level
        address, password, close = self._open_door(turn, brief)
        self._folder.mkdir(parents=True, exist_ok=True)
        try:
            with tempfile.TemporaryDirectory(prefix="forge-turn-") as temporary:
                command = self._command(Path(temporary), brief, address)
                environment = {
                    **child_environment(),
                    PASS_VARIABLE: password,  # not in a file or argument others could read
                    "CLAUDE_CODE_MCP_AUTO_BACKGROUND_MS": "0",
                    "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT": "0",
                }
                await self._talk(command, environment, _asked(brief), turn)
        finally:
            close()

    def _command(self, temporary: Path, brief: Brief, address: str) -> list[str]:
        instructions = temporary / "instructions.md"
        instructions.write_text(brief.instructions, encoding="utf-8")
        servers = temporary / "mcp.json"
        entry = {
            "type": "http",
            "url": address,
            "headers": {"Authorization": f"Bearer ${{{PASS_VARIABLE}}}"},
            "timeout": TOOL_CALL_MS,
        }
        servers.write_text(json.dumps({"mcpServers": {SERVER: entry}}), encoding="utf-8")
        command = [
            self._program, "--print", "--output-format", "stream-json", "--verbose",
            "--include-partial-messages", "--no-session-persistence", "--disable-slash-commands",
            "--system-prompt-file", str(instructions),
            "--mcp-config", str(servers), "--strict-mcp-config",
            "--tools", "", "--allowedTools", f"mcp__{SERVER}",
        ]  # fmt: skip
        if brief.pictures:
            command += ["--input-format", "stream-json"]
        effort = nearest(ALL, brief.level)
        if effort is not None:
            command += ["--effort", effort[1]]
        settings = self._settings()
        if settings:
            file = temporary / "settings.json"
            file.write_text(json.dumps(settings), encoding="utf-8")
            command += ["--settings", str(file)]
        if brief.model:
            if not _MODEL.fullmatch(brief.model):  # npm's claude.cmd passes through a shell
                raise StudioError("No model has such a name.", hint="Choose a model from the list.")
            command += ["--model", brief.model]
        return command

    async def _talk(
        self, command: list[str], environment: dict[str, str], asked: bytes, turn: Turn
    ) -> None:
        try:
            with outside_program():
                process = await asyncio.create_subprocess_exec(
                    *command, cwd=self._folder, env=environment, limit=MAX_LINE,
                    stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE, **no_window(),
                )  # fmt: skip
        except OSError as exc:
            raise AccountError(
                f"Claude Code could not be started: {exc.strerror or exc}.",
                hint="Install it again, then check the account.", action="connect",
            ) from exc  # fmt: skip
        assert process.stdin and process.stdout and process.stderr
        errors = asyncio.create_task(_last_lines(process.stderr))
        reader = _Reader(turn)
        try:
            with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                process.stdin.write(asked)
                await process.stdin.drain()
            process.stdin.close()
            async for line in process.stdout:
                reader.take(line)
            await process.wait()
        finally:
            await _stop(process)
            said = await errors
        reader.finish(process.returncode, said)


def _asked(brief: Brief) -> bytes:
    """The prompt as it is, or one line of JSON when pictures go with it."""
    if not brief.pictures:
        return brief.prompt.encode()
    content: list[dict[str, Any]] = [
        {"type": "image", "source": {"type": "base64", "media_type": picture.mime,
                                     "data": base64.b64encode(picture.data).decode()}}
        for picture in brief.pictures
    ]  # fmt: skip
    content.append({"type": "text", "text": brief.prompt})
    line = {"type": "user", "message": {"role": "user", "content": content}}
    return json.dumps(line).encode() + b"\n"


class _Reader:
    """Follows the program's messages, one JSON object per line."""

    def __init__(self, turn: Turn) -> None:
        self._turn = turn
        self._result: dict[str, Any] | None = None
        self._error: str | None = None  # category of the last failed answer
        self._door_problem: str | None = None

    def take(self, line: bytes) -> None:
        try:
            message = json.loads(line)
        except ValueError:
            return  # not a message
        if not isinstance(message, dict):
            return
        kind = message.get("type")
        if kind == "system" and message.get("subtype") == "init":
            self._turn.message.model = str(message.get("model") or "") or None
            servers = {s.get("name"): s.get("status") for s in message.get("mcp_servers", [])}
            if servers.get(SERVER) not in ("connected", "pending"):
                self._door_problem = str(servers.get(SERVER) or "missing")
        elif kind == "stream_event" and message.get("parent_tool_use_id") is None:
            event = message.get("event", {})
            if event.get("type") == "message_start":
                self._error = None  # Claude Code tried again, and got through
                self._turn.next_answer()
                self._count_input((event.get("message") or {}).get("usage") or {})
            delta = event.get("delta") or {}
            if event.get("type") == "content_block_delta" and delta.get("type") == "text_delta":
                self._turn.add_text(str(delta.get("text", "")))
            if event.get("type") == "message_delta":
                spoken = (event.get("usage") or {}).get("output_tokens")
                self._turn.add_usage(0, int(spoken or 0))
        elif kind == "assistant" and message.get("error"):
            self._error = str(message["error"])
        elif kind == "rate_limit_event" and isinstance(message.get("rate_limit_info"), dict):
            window = window_of_claude_code(message["rate_limit_info"])
            self._turn.tell_limits([window] if window else [])
        elif kind == "result":
            self._result = message

    def _count_input(self, usage: dict[str, Any]) -> None:
        names = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
        new, kept, again = (int(usage.get(name) or 0) for name in names)
        self._turn.add_usage(new + kept + again, 0, again)

    def finish(self, code: int | None, said: str) -> None:
        if self._error in ("authentication_failed", "oauth_org_not_allowed"):
            raise AccountError(
                "Claude Code is not signed in.",
                hint=f"Run `{SIGN_IN_COMMAND}` in a terminal, then check the account again.",
                action="connect",
            )
        if self._error in ("rate_limit", "billing_error", "account_on_hold"):
            text = str((self._result or {}).get("result") or "Your Claude account hit a limit.")
            raise AccountError(text[:300], code="USAGE_LIMIT")
        if self._result is None:
            log.warning("claude ended with code %s: %s", code, redact_text(said))
            raise AccountError(
                f"Claude Code ended without an answer (code {code}).",
                hint=redact_text(said)[-300:] or "Run `claude` in a terminal to see why.",
            )
        if self._result.get("is_error"):
            text = str(self._result.get("result") or self._result.get("subtype") or "")
            if says_too_long(text):
                raise too_long()
            broken = _NO_WAY.search(text) is not None
            busy = self._error in ("server_error", "overloaded")
            raise AccountError(f"Claude Code could not finish: {redact_text(text)[:300]}",
                               code=NO_CONNECTION if broken
                               else OVERLOADED if busy else None)  # fmt: skip
        if self._door_problem:
            raise AccountError(
                f"Claude Code could not reach Forge's tools ({self._door_problem}).",
                hint="Update Claude Code and try again.",
            )


async def _last_lines(stream: asyncio.StreamReader) -> str:
    lines: deque[str] = deque(maxlen=20)
    with contextlib.suppress(ValueError):  # one endless line
        async for line in stream:
            lines.append(line.decode("utf-8", "replace").rstrip())
    return "\n".join(lines)


async def _stop(process: asyncio.subprocess.Process) -> None:
    if process.returncode is not None:
        return
    with contextlib.suppress(ProcessLookupError):
        process.terminate()
    try:
        await asyncio.wait_for(process.wait(), STOP_S)
    except TimeoutError:
        with contextlib.suppress(ProcessLookupError):
            process.kill()
        await process.wait()
