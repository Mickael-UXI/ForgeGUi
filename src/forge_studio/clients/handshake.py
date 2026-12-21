"""Start a configured server the way a client does, and ask it for its tools."""

from __future__ import annotations

import asyncio
import tempfile
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from forge_studio.security.secrets import redact_text

TIMEOUT_S = 45.0


@dataclass(frozen=True)
class Handshake:
    ok: bool
    tools: int = 0
    server: str = ""
    elapsed_ms: int = 0
    error: str | None = None


def _reason(exc: BaseException, command: str) -> str:
    while isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        exc = exc.exceptions[0]
    if isinstance(exc, TimeoutError):
        return "no answer in time"
    if isinstance(exc, FileNotFoundError | PermissionError):  # Windows does not name the program
        return f"cannot start {command}: {exc.strerror or type(exc).__name__}"
    return f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__


async def _talk(command: str, args: Sequence[str], env: Mapping[str, str], log: Any) -> Handshake:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    # The SDK adds only a handful of safe variables (PATH, HOME, ...) to ``env``. A graphical
    # client starts servers with a bare environment too, so a missing setting shows up here.
    params = StdioServerParameters(
        command=command, args=list(args), env=dict(env), cwd=str(Path.home())
    )
    async with stdio_client(params, errlog=log) as streams, ClientSession(*streams) as session:
        hello = await session.initialize()
        listed = await session.list_tools()
        info = getattr(hello, "server_info", None) or getattr(hello, "serverInfo", None)
        name = f"{info.name} {info.version}" if info else ""
        return Handshake(True, len(listed.tools), name)


async def handshake(entry: Mapping[str, Any], timeout_s: float = TIMEOUT_S) -> Handshake:
    """MCP ``initialize`` and ``tools/list`` against the exact command in a client's entry."""
    if "command" not in entry:
        return Handshake(False, error="the entry has no command to start")
    started = time.monotonic()
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as log:
        try:
            async with asyncio.timeout(timeout_s):
                result = await _talk(
                    str(entry["command"]), entry.get("args", ()), entry.get("env") or {}, log
                )
        except (Exception, asyncio.CancelledError) as exc:
            log.seek(0)
            lines = [line.strip() for line in log.read().splitlines() if line.strip()]
            detail = f" (server said: {redact_text(lines[-1][:300])})" if lines else ""
            return Handshake(False, error=_reason(exc, str(entry["command"])) + detail)
    elapsed = int((time.monotonic() - started) * 1000)
    return Handshake(True, result.tools, result.server, elapsed)
