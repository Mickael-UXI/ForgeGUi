"""The gateway's front gate: every request passes here before any other code sees it."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Iterable, MutableMapping
from ipaddress import ip_address
from typing import Any
from urllib.parse import urlsplit

from forge_studio.gateway.audit import AuditLog
from forge_studio.gateway.oauth import LOGIN_PATH, OAuthDoor
from forge_studio.gateway.ratelimit import RateLimiter
from forge_studio.gateway.tokens import TokenStore
from forge_studio.mcp_adapter.http_security import identify

Scope = MutableMapping[str, Any]
Send = Callable[[MutableMapping[str, Any]], Awaitable[None]]
App = Callable[..., Awaitable[None]]

OPEN_PATHS = frozenset({"/healthz"})
MCP_PATH = "/mcp"
LOOPBACK_NAMES = ("127.0.0.1", "localhost", "[::1]")
# Refused requests are cheap to send, so each address may cause only a few audit lines a minute.
REFUSALS_PER_MINUTE = 20


def origin_of(url: str) -> str:
    """``https://host[:port]`` of an address, in the form browsers send it."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}".lower()


def _is_ip(host: str) -> bool:
    try:
        ip_address(urlsplit(f"//{host}").hostname or "")
    except ValueError:
        return False
    return True


class Guard:
    """ASGI wrapper. In this order: Host, Origin, token, rate limit.

    - Host: a web page can point its own name at 127.0.0.1 (DNS rebinding); only the names the
      gateway really has are answered.
    - Origin: browsers send it. A page may call the gateway only when it is listed, and there are
      no CORS headers at all, so no page can read an answer.
    - A valid token is never locked out by somebody else's wrong ones, even though all requests
      through a tunnel come from the same address.
    """

    def __init__(
        self,
        app: App,
        tokens: TokenStore,
        audit: AuditLog,
        limiter: RateLimiter,
        *,
        port: int,
        allowed_origins: Iterable[str] = (),
        any_ip: bool = False,
    ) -> None:
        self._app = app
        self._tokens = tokens
        self._audit = audit
        self._limiter = limiter
        self._refusals = RateLimiter(REFUSALS_PER_MINUTE, REFUSALS_PER_MINUTE)
        self._hosts = {f"{name}:{port}" for name in LOOPBACK_NAMES}
        self._any_ip = any_ip
        self._door: OAuthDoor | None = None
        self._origins = {origin_of(origin) for origin in allowed_origins}

    def open_login(self, door: OAuthDoor) -> None:
        """Let clients log in with OAuth as well. Its pages need no token, the rest still does."""
        self._door = door

    def allow_url(self, url: str) -> None:
        """Answer under a public address too (a tunnel's, or the one of a reverse proxy)."""
        host = urlsplit(url).netloc.lower()
        self._hosts |= {host, f"{host}:443"} if url.startswith("https://") else {host}

    def _knows(self, host: str) -> bool:
        """On a network address any bare IP is fine: rebinding needs a name, never an IP."""
        return host in self._hosts or (self._any_ip and _is_ip(host))

    async def __call__(self, scope: Scope, receive: Any, send: Send) -> None:
        if scope["type"] == "lifespan":
            await self._app(scope, receive, send)
            return
        if scope["type"] != "http":  # there are no WebSocket endpoints
            await send({"type": "websocket.close", "code": 1008})
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        address = str((scope.get("client") or ("unknown",))[0])

        if not self._knows(headers.get("host", "").lower()):
            await self._refuse(send, address, 421, "WRONG_HOST", "Unknown Host header.")
            return
        origin = headers.get("origin")
        door = self._door if self._door and scope["path"] in self._door.paths else None
        # The login page sends its form to itself; browsers name the page's own address then.
        own_page = door is not None and scope["path"] == LOGIN_PATH and origin == door.origin
        if origin is not None and origin.lower() not in self._origins and not own_page:
            await self._refuse(
                send, address, 403, "ORIGIN_NOT_ALLOWED", "This web page may not call the gateway."
            )
            return
        if door is not None or scope["path"] in OPEN_PATHS:
            if not await self._limited(send, f"open:{address}"):
                await (door.app if door else self._app)(scope, receive, send)
            return
        scheme, _, credential = headers.get("authorization", "").partition(" ")
        label = self._identify(scope["path"], scheme.lower(), credential.strip())
        if label is None:
            await self._refuse(
                send, address, 401, "UNAUTHORIZED", "Missing or invalid bearer token.",
                {"www-authenticate": self._challenge()},
            )  # fmt: skip
            return
        if await self._limited(send, f"client:{label}"):
            return
        identify(scope, label)  # type: ignore[arg-type]
        await self._app(scope, receive, send)

    def _identify(self, path: str, scheme: str, credential: str) -> str | None:
        if scheme != "bearer":
            return None
        client = self._tokens.verify(credential)
        if client is not None:
            return client.label
        if self._door is not None and path == MCP_PATH:  # OAuth tokens are for this address only
            return self._door.verify(credential)
        return None

    def _challenge(self) -> str:
        return self._door.challenge if self._door else 'Bearer realm="forge-gateway"'

    async def _limited(self, send: Send, key: str) -> bool:
        wait = self._limiter.take(key)
        if wait:
            await _answer(send, 429, "RATE_LIMITED", "Too many requests.",
                          {"retry-after": str(wait)})  # fmt: skip
        return wait > 0

    async def _refuse(
        self, send: Send, address: str, status: int, code: str, message: str,
        headers: dict[str, str] | None = None,
    ) -> None:  # fmt: skip
        wait = self._refusals.take(address)
        if wait:
            await _answer(send, 429, "RATE_LIMITED", "Too many refused requests.",
                          {"retry-after": str(wait)})  # fmt: skip
            return
        self._audit.write("refused", address=address, status=status, reason=code)
        await _answer(send, status, code, message, headers)


async def _answer(
    send: Send, status: int, code: str, message: str, headers: dict[str, str] | None = None
) -> None:
    body = json.dumps({"ok": False, "error": {"code": code, "message": message}}).encode()
    fields = {
        "content-type": "application/json",
        "content-length": str(len(body)),
        "cache-control": "no-store",
        **(headers or {}),
    }
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [(k.encode(), v.encode()) for k, v in fields.items()],
        }
    )
    await send({"type": "http.response.body", "body": body})
