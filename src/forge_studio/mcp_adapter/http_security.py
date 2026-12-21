"""HTTP transport hardening: bearer-token middleware and the bind policy."""

from __future__ import annotations

import hmac
import ipaddress
import json
from typing import Any

from mcp.server.auth.middleware.bearer_auth import AuthenticatedUser
from mcp.server.auth.provider import AccessToken
from mcp.server.transport_security import RequestBodyLimitMiddleware

from forge_studio.config import HttpSettings
from forge_studio.errors import ConfigError

Scope = dict[str, Any]
CLIENT_SCOPE_KEY = "forge.client"  # set by the gateway's guard, never taken from a request

__all__ = ["BearerAuthMiddleware", "RequestBodyLimitMiddleware", "identify", "is_loopback",
           "validate_bind"]  # fmt: skip


def identify(scope: Scope, client: str) -> None:
    """Record who is calling: for the audit log, and so the SDK ties MCP sessions to this client."""
    scope[CLIENT_SCOPE_KEY] = client
    scope["user"] = AuthenticatedUser(AccessToken(token="", client_id=client, scopes=[]))


def is_loopback(host: str) -> bool:
    if host in {"localhost", ""}:
        return host == "localhost"
    try:
        return ipaddress.ip_address(host.strip("[]")).is_loopback
    except ValueError:
        return False


def validate_bind(http: HttpSettings) -> None:
    """Refuse unsafe bind configurations before opening any socket.

    Loopback is always allowed (token optional). Anything else needs an explicit
    ``allow_remote`` *and* a token, and ``0.0.0.0``/``::`` never runs without a token.
    """
    token = http.token.get_secret_value() if http.token else ""
    if is_loopback(http.host):
        return
    if not http.allow_remote:
        raise ConfigError(
            f"Refusing to bind to non-loopback address {http.host!r}.",
            hint="Use 127.0.0.1, or set http.allow_remote=true together with FORGE_HTTP_TOKEN.",
        )
    if not token:
        raise ConfigError(
            f"Refusing to bind to {http.host!r} without an auth token.",
            hint="Set FORGE_HTTP_TOKEN (a long random string) before exposing the server.",
        )


class BearerAuthMiddleware:
    """Pure-ASGI middleware: ``Authorization: Bearer <token>`` is required on every request.

    Constant-time comparison; the token is never logged or echoed back.
    """

    def __init__(self, app: Any, token: str) -> None:
        if not token:
            raise ValueError("BearerAuthMiddleware needs a non-empty token")
        self._app = app
        self._token = token.encode()

    async def __call__(self, scope: Scope, receive: Any, send: Any) -> None:
        if scope["type"] not in {"http", "websocket"}:
            await self._app(scope, receive, send)  # lifespan events
            return
        supplied = b""
        for key, value in scope.get("headers", []):
            if key == b"authorization":
                scheme, _, credential = value.partition(b" ")
                if scheme.lower() == b"bearer":
                    supplied = credential.strip()
                break
        if hmac.compare_digest(supplied, self._token):
            await self._app(scope, receive, send)
            return
        if scope["type"] == "http":
            body = json.dumps(
                {"error": "unauthorized", "message": "Missing or invalid bearer token."}
            ).encode()
            await send(
                {
                    "type": "http.response.start",
                    "status": 401,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"www-authenticate", b'Bearer realm="forge-studio-mcp"'),
                        (b"content-length", str(len(body)).encode()),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
        else:
            await send({"type": "websocket.close", "code": 1008})
