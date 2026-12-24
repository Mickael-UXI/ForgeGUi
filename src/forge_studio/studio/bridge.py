"""A second small door on this computer, whose address stays the same at every start.

The window's own address changes each time. Roblox sends people back only to an address that was
registered before, and the plugin in Roblox Studio has to find the app again, so both use this
one. It is open only while one of them needs it, and nothing of the window can be reached here.
"""

from __future__ import annotations

import asyncio
import socket
from collections.abc import Sequence

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send

from forge_studio.errors import GatewayError, StudioError
from forge_studio.gateway.server import _listen, _Server
from forge_studio.logging_setup import get_logger

log = get_logger("studio.bridge")
# Registered at Roblox as http://localhost:PORT/auth/roblox, and known to the plugin.
PORTS = (38917, 38918, 38919)
CLOSE_AFTER_S = 1


class _SameComputer:
    """A page on the internet can send requests here too, so the name it was called by counts."""

    def __init__(self, app: ASGIApp, port: int) -> None:
        self._app = app
        names = ("127.0.0.1", "localhost")
        self._hosts = {*names, *(f"{name}:{port}" for name in names)}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"].startswith("http://"):
            # Some programs send the whole address, which HTTP allows (RFC 9112, 3.2.2).
            path = "/" + scope["path"].removeprefix("http://").partition("/")[2]
            scope = {**scope, "path": path, "raw_path": path.encode()}
        if scope["type"] == "http" and Request(scope).headers.get("host") not in self._hosts:
            await Response("Wrong host.", status_code=403)(scope, receive, send)
        elif scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
        else:
            await self._app(scope, receive, send)


class Bridge:
    def __init__(self, routes: Sequence[Route], ports: Sequence[int] = PORTS) -> None:
        self._routes = list(routes)
        self._ports = ports
        self._opening = asyncio.Lock()
        self._listener: socket.socket | None = None
        self._server: _Server | None = None
        self._serving: asyncio.Task[None] | None = None
        self.port: int | None = None

    async def open(self) -> int:
        """Open it if it is not open yet. The port is the first one that is free."""
        async with self._opening:
            if self.port is None:
                self._listener = self._bind()
                port = int(self._listener.getsockname()[1])
                app = _SameComputer(Starlette(routes=self._routes), port)
                self._server = _Server(
                    uvicorn.Config(
                        app, log_config=None, access_log=False, server_header=False,
                        proxy_headers=False, timeout_graceful_shutdown=CLOSE_AFTER_S,
                        limit_concurrency=40, lifespan="off",
                    )
                )  # fmt: skip
                self._serving = asyncio.create_task(self._server.serve(sockets=[self._listener]))
                self.port = port
            return self.port

    def _bind(self) -> socket.socket:
        for port in self._ports:
            try:
                return _listen("127.0.0.1", port)
            except GatewayError:
                log.info("port %d is taken", port)
        raise StudioError(
            "The door for Roblox cannot be opened.",
            hint="Forge Studio is perhaps open twice. Close the other window and try again.",
        )

    async def close(self) -> None:
        if self._server is not None and self._serving is not None:
            self._server.should_exit = True
            await asyncio.gather(self._serving, return_exceptions=True)
        if self._listener is not None:
            self._listener.close()
        self._listener = self._server = self._serving = self.port = None
