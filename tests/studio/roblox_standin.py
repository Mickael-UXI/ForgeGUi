"""A local stand-in for Roblox: Open Cloud's assets, its keys and its sign-in.

It answers in the formats of Roblox's documentation. It is no proof that the real one does the same.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
from collections.abc import Iterator
from contextlib import contextmanager
from threading import Thread
from typing import Any
from urllib.parse import urlencode

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse, Response
from starlette.routing import Route

KEY = "roblox-key-" + "k" * 1500  # they are long
CLIENT = "840974200211308101"


class Roblox:
    def __init__(self) -> None:
        self.url = ""
        self.uploads: list[dict[str, Any]] = []
        self.key: dict[str, Any] = {
            "name": "Forge", "authorizedUserId": 77, "enabled": True, "expired": False,
            "scopes": [{"name": "asset", "operations": ["read", "write"], "userIds": ["*"], "groupIds": ["4242"]}],
        }  # fmt: skip
        self.looks = 1  # how often an upload is not ready yet
        self.moderation = "Approved"
        self.refuses: dict[str, Any] | None = None  # the error of an upload
        self.answers: list[tuple[int, dict[str, Any]]] = []  # instead of taking an upload
        self.scope = "openid profile asset:read asset:write"
        self.denies = False
        self.token_life = 900
        self.refreshed = 0
        self.revoked: list[str] = []
        self._codes: dict[str, dict[str, str]] = {}
        self._access: set[str] = set()
        self._refresh: set[str] = set()
        self._asked: dict[str, int] = {}

    def _known(self, request: Request) -> bool:
        bearer = request.headers.get("authorization", "").removeprefix("Bearer ")
        return request.headers.get("x-api-key") == KEY or bearer in self._access

    async def introspect_key(self, request: Request) -> Response:
        if (await request.json())["apiKey"] != KEY:
            return JSONResponse({"errors": [{"code": 0, "message": "Invalid API Key"}]}, 400)
        return JSONResponse(self.key)

    async def create(self, request: Request) -> Response:
        if not self._known(request):
            return Response(status_code=401)
        if self.answers:
            status, body = self.answers.pop(0)
            return JSONResponse(body, status)
        form = await request.form()
        file: Any = form["fileContent"]
        about = json.loads(str(form["request"]))
        data = await file.read()
        self.uploads.append({**about, "type": file.content_type, "size": len(data)})
        return JSONResponse({"path": f"operations/op-{len(self.uploads)}"})

    async def operation(self, request: Request) -> Response:
        if not self._known(request):
            return Response(status_code=401)
        id_ = request.path_params["id"]
        self._asked[id_] = self._asked.get(id_, 0) + 1
        if self._asked[id_] <= self.looks:
            return JSONResponse({"path": f"operations/{id_}"})
        if self.refuses:
            return JSONResponse({"path": f"operations/{id_}", "done": True, "error": self.refuses})
        return JSONResponse(
            {"path": f"operations/{id_}", "done": True, "response": self._asset(id_)}
        )

    def _asset(self, id_: str) -> dict[str, Any]:
        number = int(id_.removeprefix("op-"))
        return {
            "assetId": str(9000 + number),
            "moderationResult": {"moderationState": self.moderation},
        }

    async def asset(self, request: Request) -> Response:
        return JSONResponse(self._asset(f"op-{int(request.path_params['id']) - 9000}"))

    # --- the sign-in ---

    async def authorize(self, request: Request) -> Response:
        asked = dict(request.query_params)
        assert asked["client_id"] == CLIENT and asked["code_challenge_method"] == "S256"
        back = {"state": asked["state"]}
        if self.denies:
            return RedirectResponse(
                f"{asked['redirect_uri']}?{urlencode({**back, 'error': 'access_denied'})}"
            )
        code = secrets.token_urlsafe(8)
        self._codes[code] = asked
        return RedirectResponse(f"{asked['redirect_uri']}?{urlencode({**back, 'code': code})}")

    async def token(self, request: Request) -> Response:
        form = {k: str(v) for k, v in (await request.form()).items()}
        assert form["client_id"] == CLIENT and "client_secret" not in form
        if form["grant_type"] == "refresh_token":
            if form["refresh_token"] not in self._refresh:
                return JSONResponse({"error": "invalid_grant"}, 400)
            self._refresh.remove(form["refresh_token"])  # it works once
            self.refreshed += 1
        else:
            asked = self._codes.pop(form["code"], None)
            digest = hashlib.sha256(form["code_verifier"].encode()).digest()
            challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
            if (
                not asked
                or asked["code_challenge"] != challenge
                or asked["redirect_uri"] != form["redirect_uri"]
            ):
                return JSONResponse({"error": "invalid_grant"}, 400)
        access, refresh = secrets.token_urlsafe(8), secrets.token_urlsafe(8)
        self._access.add(access)
        self._refresh.add(refresh)
        return JSONResponse({
            "access_token": access, "refresh_token": refresh, "token_type": "Bearer",
            "expires_in": self.token_life, "scope": self.scope,
        })  # fmt: skip

    async def user(self, request: Request) -> Response:
        if not self._known(request):
            return Response(status_code=401)
        return JSONResponse({"sub": "77", "name": "Builder", "preferred_username": "builder77"})

    async def resources(self, request: Request) -> Response:
        assert str((await request.form())["token"]) in self._access
        owner = {"id": "77", "type": "User"}
        return JSONResponse({"resource_infos": [
            {"owner": owner, "resources": {"creator": {"ids": ["U", "G4242"]}}}
        ]})  # fmt: skip

    async def revoke(self, request: Request) -> Response:
        self.revoked.append(str((await request.form())["token"]))
        return Response()


@contextmanager
def roblox_running(port: int) -> Iterator[Roblox]:
    roblox = Roblox()
    roblox.url = f"http://127.0.0.1:{port}"
    app = Starlette(
        routes=[
            Route("/api-keys/v1/introspect", roblox.introspect_key, methods=["POST"]),
            Route("/assets/v1/assets", roblox.create, methods=["POST"]),
            Route("/assets/v1/assets/{id}", roblox.asset),
            Route("/assets/v1/operations/{id}", roblox.operation),
            Route("/oauth/v1/authorize", roblox.authorize),
            Route("/oauth/v1/token", roblox.token, methods=["POST"]),
            Route("/oauth/v1/token/resources", roblox.resources, methods=["POST"]),
            Route("/oauth/v1/token/revoke", roblox.revoke, methods=["POST"]),
            Route("/oauth/v1/userinfo", roblox.user),
        ]
    )
    server = uvicorn.Server(uvicorn.Config(app, port=port, log_level="error"))
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    try:
        yield roblox
    finally:
        server.should_exit = True
        thread.join(5)
