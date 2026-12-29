"""Sign in with ChatGPT, for an open-source app that runs on the user's computer.

Follows OpenAI's guide "ChatGPT plan usage in open source" (developers.openai.com/siwc, read in
December 2026): an authorization code with PKCE in the system browser, a client that OpenAI issues
at the first sign-in, and tokens kept in a file that only the owner can read.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import secrets
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx2
import jwt
from pydantic import BaseModel, Field

from forge_studio.errors import AccountError
from forge_studio.gateway.files import write_private_json
from forge_studio.logging_setup import get_logger
from forge_studio.studio.accounts.reach import NO_CONNECTION
from forge_studio.studio.kept import read_kept

log = get_logger("studio.chatgpt")

APP_NAME = "Forge Studio"
FIRST_CLIENT_ID = "dynamic_agent_client"  # only starts a registration, never used afterwards
RESOURCE = "https://api.openai.com/v1"
PLAN_SCOPE = "chatgpt.tokens.use.direct"
SCOPES = f"openid profile email offline_access resource.invoke {PLAN_SCOPE}"
NEW_ACCOUNT = "new"
CALLBACK_PATH = "/auth/callback"
ATTEMPT_S = 900  # some people need more than ten minutes to sign in
RENEW_BEFORE_S = 300
LEEWAY_S = 5
SIGN_IN_AGAIN = frozenset(
    ["invalid_grant", "invalid_refresh_token", "token_expired", "refresh_token_expired",
     "refresh_token_invalidated", "refresh_token_reused"]
)  # fmt: skip


@dataclass(frozen=True)
class Endpoints:
    issuer: str = "https://auth.openai.com"
    authorize: str = "https://auth.openai.com/api/accounts/authorize"
    token: str = "https://auth.openai.com/api/accounts/oauth/token"  # noqa: S105 - an address
    keys: str = "https://auth.openai.com/.well-known/jwks.json"
    discovery: str = "https://auth.openai.com/.well-known/openid-configuration"
    api: str = "https://api.openai.com/v1"


@dataclass
class _Attempt:
    state: str
    nonce: str
    verifier: str
    redirect_uri: str
    client_id: str | None  # the issued one, when this account signed in before
    started: float


class _Book(BaseModel):
    active: str | None = None
    accounts: dict[str, dict[str, Any]] = Field(default_factory=dict)


class _Host(BaseModel):
    ext_agent_host_id: str = ""


class ChatGptPlan:
    """The user's ChatGPT account: sign in, keep the token fresh, sign out."""

    def __init__(self, folder: Path, endpoints: Endpoints | None = None) -> None:
        self.endpoints = endpoints or Endpoints()
        self._file = folder / "chatgpt.json"
        self._host_file = folder / "host.json"
        self._unsaved: dict[str, Any] | None = None  # the disk was full
        self._attempts: dict[str, _Attempt] = {}
        self._renewing = asyncio.Lock()  # a refresh token works once

    # --- status ---------------------------------------------------------------------------

    def _book(self) -> dict[str, Any]:
        """``active`` is the client id of the account in use, ``accounts`` holds all of them."""
        return self._unsaved or read_kept(self._file, _Book).model_dump()

    def _record(self, client_id: str | None = None) -> dict[str, Any]:
        book = self._book()
        return dict(book["accounts"].get(client_id or book["active"]) or {})

    def _write(self, record: dict[str, Any]) -> None:
        """Save the account and make it the one in use. Other accounts stay as they are."""
        accounts = {**self._book()["accounts"], record["client_id"]: record}
        book = {"active": record["client_id"], "accounts": accounts}
        try:
            write_private_json(self._file, book)
        except OSError as exc:  # a refresh token works once, so the new one must not get lost
            log.warning("the ChatGPT account cannot be saved: %s", exc)
            self._unsaved = book
        else:
            self._unsaved = None

    def status(self) -> dict[str, Any]:
        record = self._record()
        signed_in = bool(record.get("refresh_token") or record.get("access_token"))
        return {
            "signed_in": signed_in,
            "plan_allowed": PLAN_SCOPE in record.get("scopes", []),
            "email": record.get("email"),
            "others": [
                {"id": id_, "email": other.get("email")}
                for id_, other in self._book()["accounts"].items()
                if id_ != record.get("client_id")
            ],
            "welcomed": bool(record.get("welcomed")),
        }

    def welcomed(self) -> None:
        """The page explained once whose plan pays; it need not do that again."""
        record = self._record()
        if record:
            self._write({**record, "welcomed": True})

    def _host_id(self) -> str:
        host = read_kept(self._host_file, _Host)
        if not host.ext_agent_host_id:
            host.ext_agent_host_id = f"urn:uuid:{uuid.uuid4()}"
            write_private_json(self._host_file, host.model_dump())
        return host.ext_agent_host_id

    # --- sign in --------------------------------------------------------------------------

    def start(self, port: int, account: str | None = None) -> str:
        """The address to open in the system browser. Never log it: it can hold an ID token.

        ``account`` is the id of a saved account, NEW_ACCOUNT, or None for the last one used.
        """
        record = {} if account == NEW_ACCOUNT else self._record(account)
        client_id = record.get("client_id")
        attempt = _Attempt(
            state=secrets.token_urlsafe(32),
            nonce=secrets.token_urlsafe(32),
            verifier=secrets.token_urlsafe(64),
            redirect_uri=f"http://127.0.0.1:{port}{CALLBACK_PATH}",
            client_id=client_id,
            started=time.monotonic(),
        )
        self._attempts = {
            key: old
            for key, old in self._attempts.items()
            if time.monotonic() - old.started < ATTEMPT_S
        }
        self._attempts[attempt.state] = attempt
        digest = hashlib.sha256(attempt.verifier.encode()).digest()
        query = {
            "client_id": client_id or FIRST_CLIENT_ID,
            "ext_agent_host_id": self._host_id(),
            "response_type": "code",
            "redirect_uri": attempt.redirect_uri,
            "scope": SCOPES,
            "resource": RESOURCE,
            "state": attempt.state,
            "nonce": attempt.nonce,
            "code_challenge_method": "S256",
            "code_challenge": base64.urlsafe_b64encode(digest).rstrip(b"=").decode(),
        }
        if client_id is None:
            query["agent_name_hint"] = APP_NAME
        else:
            query |= {
                name: record[key]
                for name, key in (("id_token_hint", "id_token"), ("login_hint", "email"))
                if record.get(key)
            }
        return f"{self.endpoints.authorize}?{urlencode(query)}"

    async def finish(self, query: dict[str, str]) -> None:
        """Take the browser's return. Nothing is saved until the ID token is checked."""
        attempt = self._attempts.pop(query.get("state", ""), None)
        if attempt is None or time.monotonic() - attempt.started > ATTEMPT_S:
            raise AccountError(
                "This sign-in is no longer valid.", hint="Start it again in Forge Studio."
            )
        if "error" in query:
            if query["error"] == "access_denied":
                raise AccountError(
                    "You did not allow Forge Studio to use your ChatGPT plan.",
                    hint="Nothing was changed. You can start again, or use an API key.",
                )
            raise AccountError(f"ChatGPT refused the sign-in ({query['error'][:80]}).")
        issued = query.get("client_id")
        if attempt.client_id and issued and issued != attempt.client_id:
            raise AccountError("ChatGPT answered for a different registration.")
        client_id = attempt.client_id or issued
        if not client_id or client_id == FIRST_CLIENT_ID or not query.get("code"):
            raise AccountError("The sign-in came back incomplete.", hint="Start it again.")
        async with self._http() as http:
            tokens = await self._post_token(
                http,
                {
                    "grant_type": "authorization_code",
                    "client_id": client_id,
                    "code": query["code"],
                    "code_verifier": attempt.verifier,
                    "redirect_uri": attempt.redirect_uri,
                    "resource": RESOURCE,
                },
            )
            identity = await self._check_identity(http, tokens, client_id, attempt.nonce)
        async with self._renewing:  # a renewal that is under way saves its own account first
            old = self._record(client_id) if client_id in self._book()["accounts"] else {}
            if old.get("subject") not in (None, identity["sub"]):
                raise AccountError(
                    "You signed in to a different ChatGPT account than before.",
                    hint="Use “Use another account” to change accounts.",
                )
            self._save(
                {
                    "issuer": self.endpoints.issuer,
                    "client_id": client_id,
                    "subject": identity["sub"],
                    "email": identity.get("email"),
                    "welcomed": bool(old.get("welcomed")),
                },
                tokens,
            )

    async def _check_identity(
        self, http: httpx2.AsyncClient, tokens: dict[str, Any], client_id: str, nonce: str
    ) -> dict[str, Any]:
        id_token = tokens.get("id_token")
        try:
            header = jwt.get_unverified_header(id_token or "")
            if header.get("alg") != "RS256":
                raise jwt.InvalidTokenError("wrong algorithm")
            keys = await http.get(self.endpoints.keys)
            keys.raise_for_status()
            key = jwt.PyJWKSet.from_dict(keys.json())[header["kid"]]
            identity: dict[str, Any] = jwt.decode(
                str(id_token), key.key, algorithms=["RS256"], issuer=self.endpoints.issuer,
                audience=client_id, leeway=LEEWAY_S,
                options={"require": ["iss", "aud", "sub", "exp", "iat", "nonce"]},
            )  # fmt: skip
            if not secrets.compare_digest(str(identity["nonce"]).encode(), nonce.encode()):
                raise jwt.InvalidTokenError("wrong nonce")
        except (jwt.PyJWTError, KeyError, ValueError, httpx2.HTTPError) as exc:
            log.warning("ID token refused: %s", type(exc).__name__)
            raise AccountError(
                "ChatGPT's answer could not be verified, so it was not used.",
                hint="Check this computer's clock and try again.",
            ) from exc
        return identity

    # --- tokens ---------------------------------------------------------------------------

    def _save(self, account: dict[str, Any], tokens: dict[str, Any]) -> None:
        granted = tokens.get("scope")
        self._write(
            {
                **account,
                "id_token": tokens.get("id_token") or account.get("id_token"),
                "access_token": tokens["access_token"],
                "refresh_token": tokens.get("refresh_token") or account.get("refresh_token"),
                "expires_at": time.time() + float(tokens.get("expires_in", 3600)),
                "scopes": str(granted).split() if granted else account.get("scopes", []),
            },
        )

    async def access_token(self) -> str:
        """A token for the next request, renewed when it is about to end."""
        async with self._renewing:
            record = self._record()
            if not (record.get("access_token") or record.get("refresh_token")):
                raise AccountError("ChatGPT is not connected.", action="connect")
            if PLAN_SCOPE not in record.get("scopes", []):
                raise AccountError(
                    "Forge Studio may not use your ChatGPT plan yet.",
                    hint="Continue with ChatGPT and allow it, or use an API key.",
                    action="connect",
                )
            if record.get("access_token") and time.time() < record["expires_at"] - RENEW_BEFORE_S:
                return str(record["access_token"])
            if not record.get("refresh_token"):
                self._drop_tokens(record)
                raise self._ended()
            async with self._http() as http:
                try:
                    tokens = await self._post_token(
                        http,
                        {
                            "grant_type": "refresh_token",
                            "client_id": record["client_id"],
                            "refresh_token": record["refresh_token"],
                            "resource": RESOURCE,
                        },
                    )
                except _TokenRefused as exc:
                    if exc.error in SIGN_IN_AGAIN:
                        self._drop_tokens(record)
                        raise self._ended() from exc
                    raise
            self._save(record, tokens)
            return str(tokens["access_token"])

    @staticmethod
    def _ended() -> AccountError:
        return AccountError("Your ChatGPT sign-in has ended.", hint="Sign in again.",
                            action="connect")  # fmt: skip

    def _drop_tokens(self, record: dict[str, Any], *, keep_hint: bool = True) -> None:
        """Forget the tokens but keep which client belongs to the account, as OpenAI asks."""
        gone = {"access_token", "refresh_token", "expires_at", "scopes"}
        if not keep_hint:
            gone.add("id_token")
        self._write({k: v for k, v in record.items() if k not in gone})

    async def sign_out(self) -> bool:
        """True when OpenAI confirmed that the session is over. The tokens are gone either way."""
        async with self._renewing:
            record = self._record()
            confirmed = not record.get("refresh_token")
            try:
                if not confirmed:
                    async with self._http() as http:
                        found = await http.get(self.endpoints.discovery)
                        found.raise_for_status()
                        answer = await http.post(
                            found.json()["revocation_endpoint"],
                            data={
                                "token": record["refresh_token"],
                                "token_type_hint": "refresh_token",
                                "client_id": record["client_id"],
                            },
                        )
                        confirmed = answer.status_code == httpx2.codes.OK
            except (httpx2.HTTPError, KeyError, ValueError) as exc:
                log.warning("could not end the ChatGPT session: %s", type(exc).__name__)
            finally:
                if record:
                    self._drop_tokens(record, keep_hint=False)
            return confirmed

    def _http(self) -> httpx2.AsyncClient:
        return httpx2.AsyncClient(timeout=30, follow_redirects=False)

    async def _post_token(self, http: httpx2.AsyncClient, form: dict[str, str]) -> dict[str, Any]:
        try:
            answer = await http.post(self.endpoints.token, data=form)
        except httpx2.HTTPError as exc:
            raise AccountError(
                "ChatGPT's sign-in service cannot be reached.",
                hint="Check the connection.",
                code=NO_CONNECTION,
            ) from exc
        try:
            body = answer.json()
        except ValueError:
            body = {}
        body = body if isinstance(body, dict) else {}
        if answer.status_code != httpx2.codes.OK or not isinstance(body.get("access_token"), str):
            raise _TokenRefused(answer.status_code, _error_code(body))
        return dict(body)


class _TokenRefused(AccountError):
    code = "SIGN_IN_REFUSED"

    def __init__(self, status: int, error: str) -> None:
        super().__init__(f"ChatGPT did not accept the sign-in ({error or status}).",
                         hint="Try again.")  # fmt: skip
        self.error = error


def _error_code(body: Any) -> str:
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict):
        error = error.get("code") or error.get("type")
    return str(error or "")[:80]
