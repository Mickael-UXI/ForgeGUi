"""Helpers that start a tunnel program the user has installed and find its public address.

Nothing is downloaded or bundled, no account data is touched, and a tunnel is only ever started by
an explicit command. The output formats come from the programs' own source code (cloudflared
2026-12-17, tailscale 1.106.7) and from pyngrok 9.1.5 for ngrok; the programs themselves were not run.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import re
import shutil
from asyncio.subprocess import DEVNULL, PIPE, STDOUT, Process
from collections.abc import Callable
from dataclasses import dataclass

from forge_studio.errors import GatewayError, TunnelNotFound
from forge_studio.outside import outside_program
from forge_studio.security.secrets import redact_text

START_TIMEOUT_S = 60.0
STOP_TIMEOUT_S = 5.0
MAX_OUTPUT = 64_000
_CONTROL = re.compile(r"\x1b\[[0-9;]*[A-Za-z]|[\x00-\x08\x0b-\x1f\x7f]")


@dataclass(frozen=True)
class TunnelKind:
    name: str
    title: str
    arguments: Callable[[int], list[str]]
    address: re.Pattern[str]
    install_url: str


TUNNELS = {
    kind.name: kind
    for kind in (
        TunnelKind(
            "cloudflared",
            "Cloudflare quick tunnel",
            lambda port: ["tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"],
            re.compile(r"quick Tunnel has been created!.*?(https://[a-z0-9.-]+)", re.S),
            "https://github.com/cloudflare/cloudflared",
        ),
        TunnelKind(
            "tailscale",
            "Tailscale Funnel",
            lambda port: ["funnel", str(port)],
            re.compile(r"Available on the internet:\s+(https://[a-z0-9.-]+(?::\d+)?)", re.I),
            "https://tailscale.com",
        ),
        TunnelKind(
            "ngrok",
            "ngrok",
            lambda port: ["http", str(port), "--log", "stdout", "--log-format", "logfmt"],
            re.compile(r'msg="started tunnel"[^\n]*?\burl=(https://[a-z0-9.-]+)', re.I),
            "https://ngrok.com",
        ),
    )
}


def installed_tunnels() -> dict[str, str]:
    """Name -> path of the tunnel programs on PATH."""
    found = {name: shutil.which(name) for name in TUNNELS}
    return {name: path for name, path in found.items() if path}


class Tunnel:
    """One running tunnel program."""

    def __init__(self, name: str, port: int) -> None:
        self.kind = TUNNELS[name]
        self._port = port
        self._process: Process | None = None
        self._reader: asyncio.Task[None] | None = None
        self._output = ""
        self._news = asyncio.Event()

    async def start(self, timeout_s: float = START_TIMEOUT_S) -> str:
        """Start the program and return the public address it announces."""
        path = shutil.which(self.kind.name)
        if path is None:
            raise TunnelNotFound(
                f"{self.kind.name} is not installed (or not on PATH).",
                hint=f"Get it from {self.kind.install_url}. Forge never downloads it for you.",
            )
        # Its environment has no FORGE_* values: it does not need our settings or tokens.
        env = {k: v for k, v in os.environ.items() if not k.startswith("FORGE_")}
        with outside_program():
            self._process = await asyncio.create_subprocess_exec(
                path, *self.kind.arguments(self._port), stdin=DEVNULL, stdout=PIPE, stderr=STDOUT,
                env=env,
            )  # fmt: skip
        self._reader = asyncio.create_task(self._read())
        try:
            async with asyncio.timeout(timeout_s):
                while True:
                    found = self.kind.address.search(self._output)
                    if found:
                        return found[1].lower()
                    if self._reader.done():
                        raise self._failure("stopped before it gave an address")
                    self._news.clear()
                    await self._news.wait()
        except TimeoutError:
            await self.stop()
            raise self._failure(f"gave no address within {timeout_s:.0f} seconds") from None
        except BaseException:
            await self.stop()
            raise

    @property
    def running(self) -> bool:
        return self._process is not None and self._process.returncode is None

    async def stop(self) -> None:
        process, self._process = self._process, None
        if process is not None and process.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                process.terminate()
            try:
                await asyncio.wait_for(process.wait(), STOP_TIMEOUT_S)
            except TimeoutError:
                with contextlib.suppress(ProcessLookupError):
                    process.kill()
                await process.wait()
        if self._reader is not None:
            self._reader.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._reader

    async def _read(self) -> None:
        """Keep reading for as long as it runs, or the program would block on a full pipe."""
        assert self._process is not None and self._process.stdout is not None
        try:
            while chunk := await self._process.stdout.read(4096):
                text = _CONTROL.sub("", chunk.decode("utf-8", "replace"))
                self._output = (self._output + text)[-MAX_OUTPUT:]
                self._news.set()
        finally:
            self._news.set()

    def _failure(self, what: str) -> GatewayError:
        lines = [line.strip() for line in self._output.splitlines() if line.strip()][-5:]
        return GatewayError(
            f"{self.kind.name} {what}.",
            hint=f"Run it by hand to see why: {' '.join([self.kind.name, *self.kind.arguments(self._port)])}",
            details={"output": [redact_text(line)[:300] for line in lines]},
        )
