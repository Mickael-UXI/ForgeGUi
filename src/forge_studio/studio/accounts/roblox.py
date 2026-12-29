"""The Roblox account that uploads belong to: a sign-in with Roblox, or an API key of one's own.

Roblox wants apps that others use to ask for access with OAuth 2.0
(https://create.roblox.com/docs/cloud/auth/oauth2-overview), so that way comes first when this app
is registered there: an authorization code with PKCE and no secret. A key is for people who made it
for themselves. It stays in the password store of the computer and goes to Roblox only.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import json
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlencode

import httpx2

from forge_studio.errors import AccountError, GatewayError
from forge_studio.gateway.files import read_private_json, write_private_json
from forge_studio.logging_setup import get_logger
from forge_studio.roblox.open_cloud import API, Creator
from forge_studio.studio.accounts.keys import ApiKey
from forge_studio.studio.accounts.reach import NO_CONNECTION
from forge_studio.studio.cloud import BUILT_IN

log = get_logger("studio.roblox")

CALLBACK_PATH = "/auth/roblox"
SCOPES = "openid profile asset:read asset:write"
KEY_PAGE = "https://create.roblox.com/dashboard/credentials?activeTab=ApiKeysTab"
MOST_KEY_CHARS = 5000
ATTEMPT_S = 900
RENEW_BEFORE_S = 120
ASK_S = 30
ALL = "*"
Via = Literal["account", "key"]


def client_of(chosen: str) -> str:
    """The public id of this app at Roblox: from the settings, or the one that it was built with."""
    if chosen:
        return chosen
    with contextlib.suppress(OSError, ValueError, KeyError):
        return str(json.loads(BUILT_IN.read_text(encoding="utf-8")).get("roblox", ""))
    return ""


@dataclass
class _Attempt:
    state: str
    verifier: str
    redirect: str
    started: float


class RobloxAccount:
    def __init__(self, folder: Path, client: str, api: str = API) -> None:
        self.key = ApiKey("ROBLOX_API_KEY", MOST_KEY_CHARS)
        self._client = client
        self._api = api
        self._file = folder / "roblox.json"
        self._attempt: _Attempt | None = None
        self._renewing = asyncio.Lock()  # a refresh token works once
        self._record: dict[str, Any] = {}
        with contextlib.suppress(GatewayError):
            self._record = read_private_json(self._file) or {}

    # --- what is there --------------------------------------------------------------------

    @property
    def can_sign_in(self) -> bool:
        return bool(self._client)

    @property
    def via(self) -> Via | None:
        """The sign-in counts more than a key, because it can be ended at Roblox at any time."""
        if self._client and self._record.get("refresh_token"):
            return "account"
        return "key" if self.key.source() else None

    def state(self) -> dict[str, Any]:
        """For the page. It holds no key and no token."""
        about = self._about()
        return {
            "via": self.via, "can_sign_in": self.can_sign_in, "key": self.key.source(),
            "name": about.get("name"), "user": about.get("user"), "groups": about.get("groups", []),
            "problem": about.get("problem"), "ends": about.get("ends"), "page": KEY_PAGE,
        }  # fmt: skip

    def _about(self) -> dict[str, Any]:
        via = self.via
        return dict(self._record.get(f"about_{via}") or {}) if via else {}

    def _write(self, **changes: Any) -> None:
        self._record = {k: v for k, v in {**self._record, **changes}.items() if v is not None}
        try:
            write_private_json(self._file, self._record)
        except OSError as exc:  # until the app is closed it knows them all the same
            log.warning("the Roblox account cannot be saved: %s", exc)

    def creator(self, group: int | None) -> Creator:
        """Who an upload belongs to: the group that was chosen, or else the person."""
        if group is not None:
            return Creator("group", group)
        user = self._about().get("user")
        if user is None:
            raise AccountError("Roblox is not connected.", action="connect",
                               hint="Connect it in the area Roblox.")  # fmt: skip
        return Creator("user", int(user))

    async def headers(self) -> dict[str, str]:
        """What a request to Roblox needs, always fresh."""
        via = self.via
        if via == "account":
            return {"Authorization": f"Bearer {await self._access_token()}"}
        key = self.key.read() if via == "key" else None
        if not key:
            raise AccountError("Roblox is not connected.", action="connect",
                               hint="Connect it in the area Roblox.")  # fmt: skip
        return {"x-api-key": key}

    # --- a key ----------------------------------------------------------------------------

    async def use_key(self, value: str) -> None:
        """Keep a key, but only one that can do what it is for."""
        about = await self.look_at_key(value.strip())
        if about.get("problem"):
            raise AccountError(about["problem"]["message"], hint=about["problem"]["hint"])
        self.key.save(value)
        self._write(about_key=about)

    async def check(self) -> None:
        """Look again at what the key may do now."""
        key = self.key.read()
        if self.via == "key" and key:
            self._write(about_key=await self.look_at_key(key))

    async def look_at_key(self, value: str) -> dict[str, Any]:
        """Whose key this is and what it opens, in Roblox's own words."""
        answer = await self._ask("POST", "/api-keys/v1/introspect", json={"apiKey": value})
        body = _body(answer)
        if answer.status_code != httpx2.codes.OK or "authorizedUserId" not in body:
            return {"problem": {"message": "Roblox does not know this key.",
                                "hint": "Copy the whole key again; Roblox shows it only once."}}  # fmt: skip
        about: dict[str, Any] = {
            "name": str(body.get("name") or "")[:100], "user": int(body["authorizedUserId"]),
            "groups": [], "ends": body.get("expirationTimeUtc"),
        }  # fmt: skip
        opens = [s for s in body.get("scopes") or [] if s.get("name") == "asset"]
        about["groups"] = sorted(
            {int(g) for s in opens for g in s.get("groupIds") or [] if str(g).isdigit()}
        )
        writes = any("write" in (s.get("operations") or []) for s in opens)
        if body.get("expired") or body.get("enabled") is False:
            about["problem"] = {"message": "This key has ended or is switched off.",
                                "hint": "Make a new one, or switch it on in Roblox's Creator Hub."}  # fmt: skip
        elif not writes:
            about["problem"] = {
                "message": "This key may not upload anything.",
                "hint": "Give it the API system “assets” with the operations read and write.",
            }
        return about

    def forget_key(self) -> None:
        self.key.forget()
        self._write(about_key=None)

    # --- a sign-in ------------------------------------------------------------------------

    def start(self, port: int) -> str:
        """The address to open in the system browser."""
        if not self._client:
            raise AccountError("This Forge Studio is not registered at Roblox yet.",
                               hint="Use an API key of your own; docs/roblox.md shows how.")  # fmt: skip
        attempt = _Attempt(
            secrets.token_urlsafe(32), secrets.token_urlsafe(64),
            f"http://localhost:{port}{CALLBACK_PATH}", time.monotonic(),
        )  # fmt: skip
        self._attempt = attempt
        digest = hashlib.sha256(attempt.verifier.encode()).digest()
        query = {
            "client_id": self._client, "redirect_uri": attempt.redirect, "scope": SCOPES,
            "response_type": "code", "state": attempt.state, "code_challenge_method": "S256",
            "code_challenge": base64.urlsafe_b64encode(digest).rstrip(b"=").decode(),
        }  # fmt: skip
        return f"{self._api}/oauth/v1/authorize?{urlencode(query)}"

    async def finish(self, query: dict[str, str]) -> None:
        """Take the browser's return."""
        attempt, self._attempt = self._attempt, None
        known = attempt is not None and secrets.compare_digest(
            query.get("state", "").encode(), attempt.state.encode()
        )
        if attempt is None or not known or time.monotonic() - attempt.started > ATTEMPT_S:
            raise AccountError("This sign-in is no longer valid.",
                               hint="Start it again in Forge Studio.")  # fmt: skip
        if "error" in query or not query.get("code"):
            raise AccountError("Roblox was not connected.",
                               hint="Nothing was changed. You can start again.")  # fmt: skip
        tokens = await self._token({
            "grant_type": "authorization_code", "code": query["code"],
            "code_verifier": attempt.verifier, "redirect_uri": attempt.redirect,
        })  # fmt: skip
        if not {"asset:read", "asset:write"} <= set(str(tokens.get("scope", "")).split()):
            raise AccountError("Forge Studio may not upload to this account.",
                               hint="Start again and allow access to assets.")  # fmt: skip
        fresh = {"Authorization": f"Bearer {tokens['access_token']}"}
        who = _body(await self._ask("GET", "/oauth/v1/userinfo", headers=fresh))
        if not str(who.get("sub", "")).isdigit():
            raise AccountError("Roblox did not say whose account this is.", hint="Start again.")
        about = {
            "name": str(who.get("preferred_username") or who.get("name") or "")[:100],
            "user": int(who["sub"]), "groups": await self._groups(tokens["access_token"]),
        }  # fmt: skip
        self._keep(tokens, about_account=about)

    async def _groups(self, token: str) -> list[int]:
        """The groups that the person allowed uploads to."""
        form = {"token": token, "client_id": self._client}
        body = _body(await self._ask("POST", "/oauth/v1/token/resources", data=form))
        ids = [
            str(id_)
            for info in body.get("resource_infos") or []
            for id_ in ((info.get("resources") or {}).get("creator") or {}).get("ids") or []
        ]
        return sorted({int(id_[1:]) for id_ in ids if id_[:1] == "G" and id_[1:].isdigit()})

    def _keep(self, tokens: dict[str, Any], **more: Any) -> None:
        self._write(
            access_token=tokens["access_token"],
            refresh_token=tokens.get("refresh_token") or self._record.get("refresh_token"),
            expires_at=time.time() + float(tokens.get("expires_in", 600)), **more,
        )  # fmt: skip

    async def _access_token(self) -> str:
        async with self._renewing:
            record = self._record
            if record.get("access_token") and time.time() < record["expires_at"] - RENEW_BEFORE_S:
                return str(record["access_token"])
            form = {"grant_type": "refresh_token", "refresh_token": record["refresh_token"]}
            try:
                self._keep(await self._token(form))
            except AccountError as exc:
                if exc.code != NO_CONNECTION:
                    self._drop()
                raise
            return str(self._record["access_token"])

    def _drop(self) -> None:
        self._write(access_token=None, refresh_token=None, expires_at=None, about_account=None)

    async def sign_out(self) -> None:
        """Roblox is told that the access is over. Here it is gone either way."""
        token = self._record.get("refresh_token")
        self._drop()
        if token:
            with contextlib.suppress(AccountError):
                form = {"token": token, "client_id": self._client}
                await self._ask("POST", "/oauth/v1/token/revoke", data=form)

    async def _token(self, form: dict[str, str]) -> dict[str, Any]:
        form = {**form, "client_id": self._client}
        answer = await self._ask("POST", "/oauth/v1/token", data=form)
        body = _body(answer)
        if answer.status_code >= httpx2.codes.INTERNAL_SERVER_ERROR:
            raise _no_answer()
        if answer.status_code != httpx2.codes.OK or not isinstance(body.get("access_token"), str):
            log.warning("Roblox refused a token: %s", str(body.get("error"))[:80])
            raise AccountError("Your sign-in with Roblox has ended.", hint="Connect it again.",
                               action="connect")  # fmt: skip
        return body

    async def _ask(self, method: str, path: str, **more: Any) -> httpx2.Response:
        try:
            async with httpx2.AsyncClient(timeout=ASK_S, follow_redirects=False) as http:
                return await http.request(method, self._api + path, **more)
        except httpx2.HTTPError as exc:
            raise _no_answer() from exc


def _no_answer() -> AccountError:
    return AccountError("Roblox cannot be reached.", hint="Check the connection and try again.",
                        code=NO_CONNECTION)  # fmt: skip


def _body(answer: httpx2.Response) -> dict[str, Any]:
    try:
        body = answer.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}
