"""The person who uses the app: sign in with Discord, stay signed in, sign out.

Supabase speaks to Discord (docs/cloud.md), so the app holds no secret: it uses an authorization
code with PKCE in the system browser. The token that renews the sign-in goes into the system's
password store. The short-lived tokens stay in memory, and Discord's own token is used once, to join
the Discord server, and is then forgotten.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import json
import re
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit

import httpx2
import jwt

from forge_studio import __version__
from forge_studio.errors import AccountError, ConfigError, GatewayError, NotFound
from forge_studio.gateway.files import read_private_json, write_private_json
from forge_studio.logging_setup import get_logger
from forge_studio.security.secrets import KEYRING_SERVICE
from forge_studio.studio.accounts.reach import NO_CONNECTION, look, way_of_app
from forge_studio.studio.support import NEWEST, is_older

log = get_logger("studio.cloud")

CALLBACK_PATH = "/auth/discord"
# Which project a finished app belongs to. scripts/build_app.py writes it; the source has none.
BUILT_IN = Path(__file__).with_name("online.json")
GRACE_DAYS = 5  # the app works so long without internet after it last saw the account
DAY_S = 86_400
ATTEMPT_S = 900
RENEW_BEFORE_S = 120
LOOK_EVERY_S = 600
LOOK_AGAIN_S = 60  # while there is no connection
AVATAR_BYTES = 1_000_000
VERSION = re.compile(r"\d{1,4}(\.\d{1,4}){1,3}")
# What is kept about somebody on this computer, for the days without internet.
STANDING = frozenset(["role", "banned_until", "ban_reason", "muted_until", "mute_reason"])
SESSION = "FORGE_STUDIO_SESSION"  # its name in the password store
# Answers of Supabase after which only a new sign-in helps. Anything else may pass by itself.
ENDED = frozenset(
    ["refresh_token_not_found", "refresh_token_already_used", "session_not_found", "session_expired",
     "user_not_found", "user_banned", "bad_jwt", "invalid_grant"]
)  # fmt: skip
UPLOAD_S = 180  # for one file
# The rules of the database explain themselves with these codes; the sentences are made for people.
RAISED = frozenset(["P0001", "P0002", "42501"])
POSTGRES_SAYS = ("new row violates", "permission denied")  # with the same codes, not for people
OF_POSTGRES = {
    "42501": "You are not allowed to do this.",
    "23505": "You did this already.",
    "23514": "Something in the form cannot be used like this.",
    "22P02": "Something in the form cannot be used like this.",
}
PICTURES = ((b"\x89PNG", "image/png"), (b"\xff\xd8\xff", "image/jpeg"), (b"GIF8", "image/gif"))

NOT_FINISHED = "Whoever runs this Forge Studio has to finish its setup; docs/cloud.md shows how."
OWNER = "The Discord server is not set up completely, so you did not join it."
# Why somebody did not join the Discord server: the code of the Edge Function, in words.
NOT_JOINED = {
    "not_set_up": (OWNER, NOT_FINISHED),
    "bot_rights": (OWNER, "Its bot needs the right to give roles, and its role must stand higher."),
    "bot_token": (OWNER, "The token of its bot is not valid any more."),
    "banned_there": ("You are banned from the Discord server.", "You can use the app all the same."),
    "too_many_servers": ("Your Discord account is in too many servers to join another one.",
                         "Leave one, then sign out and in again."),
    "sign_in_again": ("Discord did not let you join the server.", "Sign out and in again."),
    "wait": ("Discord is busy, so you did not join the server.", "Sign out and in again later."),
}  # fmt: skip
SOMETHING = ("You did not join the Discord server.", "Sign out and in again to try once more.")


@dataclass(frozen=True)
class Place:
    """A Supabase project. The key is the publishable one: it names the project and opens nothing."""

    url: str
    key: str
    pictures: str = "https://cdn.discordapp.com"

    def __post_init__(self) -> None:
        if not (self.url or self.key):
            return  # no sign-in
        way = urlsplit(self.url)
        if way.scheme != "https" and way.hostname not in ("127.0.0.1", "localhost"):
            raise ConfigError("The address of the Supabase project must begin with https.")
        if not self.key:
            raise ConfigError("The publishable key of the Supabase project is missing.")
        if _is_secret(self.key):
            raise ConfigError(
                "This is the secret key of the Supabase project. It must never be in an app.",
                hint="Use the publishable key, and make a new secret key: this one was seen.",
            )


def _is_secret(key: str) -> bool:
    if key.startswith("sb_secret_"):
        return True
    with contextlib.suppress(jwt.PyJWTError):  # the older keys are tokens that name their role
        return jwt.decode(key, options={"verify_signature": False}).get("role") == "service_role"
    return False


def place_of(url: str, key: str) -> Place:
    """The project from the settings, or else the one that this app was built for."""
    if not (url or key):
        with contextlib.suppress(OSError):
            built = json.loads(BUILT_IN.read_text(encoding="utf-8"))
            url, key = str(built["url"]), str(built["key"])
    return Place(url.strip().rstrip("/"), key.strip())


@dataclass
class _Attempt:
    id: str
    verifier: str
    started: float


class SignInEnded(AccountError):
    code = "SIGN_IN_ENDED"

    def __init__(self) -> None:
        super().__init__("Your sign-in has ended.", hint="Sign in with Discord again.")


class TooOld(AccountError):
    """Whoever runs this Forge Studio ended the support of this version."""

    code = "UPDATE_FIRST"

    def __init__(self) -> None:
        super().__init__("This version of Forge Studio does not work any more.",
                         hint="Install the new version. Your projects, conversations and settings "
                         "stay where they are.")  # fmt: skip


class NoAnswer(AccountError):
    """The service cannot be asked now. That says nothing about the person."""

    code = NO_CONNECTION

    def __init__(self, message: str, hint: str | None, *, setting: bool = False) -> None:
        super().__init__(message, hint=hint)
        self.setting = setting


def _ends(until: Any) -> float:
    """When a ban or mute is over, as a time. 0: there is none."""
    if not isinstance(until, str) or not until:
        return 0
    if until == "infinity":
        return float("inf")
    return datetime.fromisoformat(until).replace(tzinfo=UTC).timestamp() if "+" not in until else (
        datetime.fromisoformat(until).timestamp()
    )  # fmt: skip


def kind_of(picture: bytes) -> str | None:
    if picture[:4] == b"RIFF" and picture[8:12] == b"WEBP":
        return "image/webp"
    return next((kind for start, kind in PICTURES if picture.startswith(start)), None)


class _Vault:
    """Keeps the one token that renews the sign-in: in the password store, or where there is none
    in a file that only the owner can read."""

    def __init__(self, file: Path) -> None:
        self._file = file
        self._unsaved: str | None = None  # neither place took it

    def read(self) -> str | None:
        if self._unsaved:
            return self._unsaved
        with contextlib.suppress(Exception):  # each system's store raises its own errors
            import keyring  # noqa: PLC0415 - optional

            if kept := keyring.get_password(KEYRING_SERVICE, SESSION):
                return str(kept)
        with contextlib.suppress(GatewayError):
            return str((read_private_json(self._file) or {}).get("token") or "") or None
        return None

    def write(self, token: str) -> None:
        self._unsaved = None
        try:
            import keyring  # noqa: PLC0415 - optional

            keyring.set_password(KEYRING_SERVICE, SESSION, token)
        except Exception as exc:
            log.info("no password store (%s); the sign-in is kept in a file", type(exc).__name__)
            try:
                write_private_json(self._file, {"token": token})
            except OSError as refused:  # it lasts until the app is closed
                log.warning("the sign-in cannot be saved: %s", refused)
                self._unsaved = token
        else:
            self._file.unlink(missing_ok=True)

    def clear(self) -> None:
        self._unsaved = None
        with contextlib.suppress(Exception):
            import keyring  # noqa: PLC0415 - optional

            keyring.delete_password(KEYRING_SERVICE, SESSION)
        self._file.unlink(missing_ok=True)


class Cloud:
    """Who is here, and the way to the online part of Forge Studio."""

    def __init__(self, folder: Path, place: Place, changed: Callable[[], None]) -> None:
        self.place = place
        self._changed = changed
        self._vault = _Vault(folder / "session.json")
        self._person_file = folder / "person.json"
        self._picture = folder / "person.picture"
        self._version_file = folder / "version.json"
        self._attempt: _Attempt | None = None
        self._access, self._access_ends = "", 0.0
        self._renewing = asyncio.Lock()  # a refresh token works once
        self._offline: dict[str, Any] | None = None  # why the service could not be asked
        self._problem: dict[str, Any] | None = None  # why the last sign-in is not there
        self._joined: dict[str, Any] | None = None
        self._person: dict[str, Any] | None = None
        self._visit = 0  # another one after every sign-in and sign-out
        self._oldest = ""  # the oldest version that still works; empty: all of them
        self._at_work = False  # what is open now is not taken away; the next start is another one
        with contextlib.suppress(GatewayError):
            self._oldest = str((read_private_json(self._version_file) or {}).get("oldest") or "")
        with contextlib.suppress(GatewayError):
            self._person = read_private_json(self._person_file)
        known = {"id", "name"} <= (self._person or {}).keys()
        if self._person is not None and (not known or self._vault.read() is None):
            self._person = None

    # --- who is here ----------------------------------------------------------------------

    @property
    def person(self) -> dict[str, Any] | None:
        return self._person

    @property
    def _left_s(self) -> float:
        """How long the app may still be used without seeing the account."""
        assert self._person is not None
        away = time.time() - float(self._person.get("seen", 0))
        return 0 if away < -DAY_S else GRACE_DAYS * DAY_S - max(away, 0)  # the clock was set back

    @property
    def inside(self) -> bool:
        return (
            self._person is not None and not self._banned and self._left_s > 0
            and not self.outdated
        )  # fmt: skip

    @property
    def outdated(self) -> bool:
        return self._must_update and not self._at_work

    @property
    def _must_update(self) -> bool:
        return self.configured and is_older(__version__, self._oldest)

    @property
    def _banned(self) -> bool:
        return self._person is not None and _ends(self._person.get("banned_until")) > time.time()

    def state(self) -> dict[str, Any]:
        """For the page. It holds no token and no e-mail address."""
        who, problem = self._person, self._problem
        if who is not None and self._banned:
            until = who["banned_until"]
            problem = {"code": "banned", "message": "This account is banned from Forge Studio.",
                       "hint": who.get("ban_reason"),
                       "until": None if until == "infinity" else until}  # fmt: skip
        elif who is not None and self._left_s <= 0:
            problem = {
                "code": "too_long", "message": "Forge Studio has to see your account again.",
                "hint": "It works for five days without internet. Connect once, and it opens again.",
                **{k: v for k, v in (self._offline or {}).items() if k == "setting"},
            }  # fmt: skip
        if self.outdated:
            why = TooOld()
            problem = {"code": "outdated", "message": why.message, "hint": why.hint}
        muted = who is not None and _ends(who.get("muted_until")) > time.time()
        return {
            "inside": self.inside,
            "waiting": self._attempt is not None
            and time.monotonic() - self._attempt.started < ATTEMPT_S,
            "person": who and {
                "id": who["id"], "name": who["name"], "role": who.get("role", "member"),
                "picture": str(int(self._picture.stat().st_mtime))
                if self._picture.is_file() else None,
                "muted": {"reason": who.get("mute_reason")} if muted else None,
            },
            "offline": self._offline,
            "days_left": max(1, round(self._left_s / DAY_S))
            if who is not None and self._offline and self._left_s > 0 else None,
            "problem": problem,
            "server": self._joined,
            "update": {"yours": __version__, "needs": self._oldest, "page": NEWEST}
            if self._must_update else None,
        }  # fmt: skip

    def picture(self) -> tuple[bytes, str] | None:
        try:
            data = self._picture.read_bytes()
        except OSError:
            return None
        kind = kind_of(data)
        return (data, kind) if kind else None

    # --- sign in --------------------------------------------------------------------------

    @property
    def configured(self) -> bool:
        return bool(self.place.url and self.place.key)

    async def start(self, port: int) -> str:
        """The address for the system browser. First it looks whether the service is there, because
        the browser could only show an error of its own."""
        self._problem = None
        if not self.configured:
            raise AccountError("Signing in is not set up in this Forge Studio.", hint=NOT_FINISHED)
        try:
            found = await self._ask("GET", "/auth/v1/settings", signed=False)
            if (found.get("external") or {}).get("discord") is False:
                raise AccountError(
                    "Signing in with Discord is not switched on yet.", hint=NOT_FINISHED
                )
        except AccountError as exc:
            self._fail(exc)
            raise
        await self._look_at_version()
        if self.outdated:
            self._changed()
            raise TooOld
        verifier = secrets.token_urlsafe(64)
        self._attempt = _Attempt(secrets.token_urlsafe(24), verifier, time.monotonic())
        digest = hashlib.sha256(verifier.encode()).digest()
        back = f"http://127.0.0.1:{port}{CALLBACK_PATH}?{urlencode({'attempt': self._attempt.id})}"
        query = {
            "provider": "discord", "redirect_to": back, "scopes": "guilds.join",
            "code_challenge": base64.urlsafe_b64encode(digest).rstrip(b"=").decode(),
            "code_challenge_method": "s256",
        }  # fmt: skip
        self._changed()
        return f"{self.place.url}/auth/v1/authorize?{urlencode(query)}"

    def cancel(self) -> None:
        self._attempt = None
        self._changed()

    def _fail(self, exc: AccountError, code: str = "failed") -> None:
        self._attempt = None
        self._problem = {"code": code, "message": exc.message, "hint": exc.hint,
                         "setting": getattr(exc, "setting", False)}  # fmt: skip
        self._changed()

    async def finish(self, query: dict[str, str]) -> None:
        """Take the browser's return. A return that does not belong to this app changes nothing."""
        attempt = self._attempt
        if (
            attempt is None
            or not secrets.compare_digest(query.get("attempt", "").encode(), attempt.id.encode())
            or time.monotonic() - attempt.started > ATTEMPT_S
        ):
            raise AccountError(
                "This sign-in is no longer valid.", hint="Start it again in Forge Studio."
            )
        self._attempt = None  # it works once
        try:
            await self._take(attempt, query)
        except AccountError as exc:
            self._fail(exc, "cancelled" if query.get("error") == "access_denied" else "failed")
            raise
        self._changed()

    async def _take(self, attempt: _Attempt, query: dict[str, str]) -> None:
        if query.get("error") == "access_denied":
            raise AccountError(
                "The sign-in was cancelled.",
                hint="Forge Studio needs it to open. You can start again at any time.",
            )
        if "error" in query or not query.get("code"):
            why = query.get("error_code") or query.get("error") or "no code"
            log.warning("Discord sign-in failed: %s", re.sub(r"[^\w -]", "", why)[:60])
            raise AccountError(
                "Discord could not finish the sign-in.",
                hint="Try again. If it goes on, copy the error report.",
            )
        tokens = await self._ask(
            "POST", "/auth/v1/token?grant_type=pkce", signed=False,
            body={"auth_code": query["code"], "code_verifier": attempt.verifier},
        )  # fmt: skip
        self._keep_tokens(tokens)
        self._visit += 1
        self._person = None  # whoever was here before, on the disk too
        self._person_file.unlink(missing_ok=True)
        self._picture.unlink(missing_ok=True)
        try:
            await self._look_up(str(tokens["user"]["id"]))
        except (KeyError, TypeError) as exc:
            raise _strange("no user") from exc
        if not self._banned:
            self._joined = await self._join(tokens.get("provider_token"))
        self._at_work = self.inside

    def _keep_tokens(self, tokens: dict[str, Any]) -> None:
        try:
            access, renew = str(tokens["access_token"]), str(tokens["refresh_token"])
        except KeyError as exc:
            raise _strange("no tokens") from exc
        self._vault.write(renew)  # first: the old one does not work any more
        self._access = access
        self._access_ends = time.time() + float(tokens.get("expires_in") or 3600)

    async def _join(self, token: Any) -> dict[str, Any]:
        """Enter the Discord server. The app opens whatever comes of it."""
        try:
            said = await self._ask("POST", "/functions/v1/forge/join",
                                   body={"provider_token": token or ""})  # fmt: skip
        except AccountError as exc:
            log.warning("could not ask to join the Discord server: %s", exc.code)
            said = {"joined": False, "why": "not_set_up" if exc.code == "MISSING" else "failed"}
        if said.get("joined") is True:
            return {"joined": True, "already": said.get("already") is True}
        message, hint = NOT_JOINED.get(str(said.get("why")), SOMETHING)
        return {"joined": False, "message": message, "hint": hint}

    async def _look_up(self, id_: str) -> None:
        """Read the profile and whether the person is banned or muted."""
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", id_):
            raise _strange("no user id")
        visit = self._visit
        # All that there is: a database that has not got the newest rules yet knows less.
        found = await self._ask(
            "GET", f"/rest/v1/profiles?id=eq.{id_}&select=name,avatar_url,standing(*)"
        )
        if visit != self._visit:
            return  # somebody signed out, or in, while the service was asked
        rows = found.get("rows")
        if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
            raise AccountError("This account has no profile.", hint=NOT_FINISHED, code="MISSING")
        row = rows[0]
        standing = row.get("standing")
        if isinstance(standing, list):
            standing = standing[0] if standing else {}
        old = self._person or {}
        self._person = {
            "id": id_, "name": str(row.get("name") or "")[:40], "avatar_url": row.get("avatar_url"),
            **{k: v for k, v in (standing or {}).items() if k in STANDING}, "seen": time.time(),
        }  # fmt: skip
        self._save(self._person_file, self._person)
        self._offline = None
        if old.get("avatar_url") != row.get("avatar_url") or not self._picture.is_file():
            await self._fetch_picture(row.get("avatar_url"))

    async def _fetch_picture(self, address: Any) -> None:
        """Keep the avatar here, so that the page needs no other server to show it."""
        visit = self._visit
        self._picture.unlink(missing_ok=True)
        found = await self.picture_of(address)
        if found is not None and visit == self._visit:
            with contextlib.suppress(OSError):
                self._picture.write_bytes(found[0])

    @staticmethod
    def _save(file: Path, about: dict[str, Any]) -> None:
        """What is only kept for the next start. A full disk must not end the look at the account."""
        try:
            write_private_json(file, about)
        except OSError as exc:
            log.warning("%s cannot be saved: %s", file.name, exc)

    # --- staying signed in ----------------------------------------------------------------

    async def keep(self) -> None:
        """Look at the account now and then: a ban works at once, and the sign-in stays fresh."""
        while True:
            try:
                await self.confirm()
            except Exception:  # the next look may work; without looks a ban would not count
                log.exception("the account could not be looked at")
            await asyncio.sleep(LOOK_AGAIN_S if self._offline else LOOK_EVERY_S)

    async def confirm(self) -> None:
        """Ask the service about the person. Without an answer nothing changes for some days."""
        before = self.state()
        if self._person is not None:
            try:
                await self._look_up(self._person["id"])
            except SignInEnded as exc:
                self._forget()
                self._fail(exc, "ended")
                return
            except AccountError as exc:
                self._offline = {"message": exc.message, "hint": exc.hint,
                                 "setting": getattr(exc, "setting", False)}  # fmt: skip
        if not self._offline:
            await self._look_at_version()
        self._at_work = self._at_work or self.inside
        if self.state() != before:
            self._changed()

    async def _look_at_version(self) -> None:
        """Which versions still work. It is kept, so that being offline does not bring an old one
        back. Without an answer, what was known stays."""
        try:
            said = await self._ask("GET", "/rest/v1/rpc/oldest_version", signed=False)
        except AccountError as exc:
            log.info("no word of the versions that still work: %s", exc.code)
            return
        oldest = said.get("rows")
        if not isinstance(oldest, str) or (oldest and not VERSION.fullmatch(oldest)):
            log.warning("the oldest version that works cannot be read")
        elif oldest != self._oldest:
            self._oldest = oldest
            self._save(self._version_file, {"oldest": oldest})

    async def _token(self) -> str:
        async with self._renewing:
            if self._access and time.time() < self._access_ends - RENEW_BEFORE_S:
                return self._access
            renew = self._vault.read()
            if renew is None:
                raise SignInEnded
            self._keep_tokens(
                await self._ask("POST", "/auth/v1/token?grant_type=refresh_token", signed=False,
                                body={"refresh_token": renew})
            )  # fmt: skip
            return self._access

    async def sign_out(self) -> None:
        """Ends this sign-in on the server too when it can be reached, and always here."""
        try:
            if self._person is not None:
                await self._ask("POST", "/auth/v1/logout?scope=local")
        except AccountError as exc:
            log.info("the server was not told of the sign-out: %s", exc.code)
        finally:
            self._forget()
            self._problem = None
            self._changed()

    def _forget(self) -> None:
        self._visit += 1
        self._vault.clear()
        self._access, self._access_ends = "", 0.0
        self._person, self._offline, self._joined, self._attempt = None, None, None, None
        self._at_work = False
        self._person_file.unlink(missing_ok=True)
        self._picture.unlink(missing_ok=True)

    # --- asking the service ---------------------------------------------------------------

    async def ask(
        self, method: str, path: str, *, body: Any = None, back: bool = False, wait: float = 30
    ) -> Any:
        """One request as the person who is signed in. ``back`` asks for the rows it changed."""
        more = {"Prefer": "return=representation"} if back else {}
        return await self._ask(method, path, body=body, headers=more, wait=wait)

    async def upload(self, path: str, data: bytes, kind: str) -> None:
        answer = await self._request("POST", path, content=data, headers={"Content-Type": kind},
                                     wait=UPLOAD_S)  # fmt: skip
        if not answer.is_success:
            raise _refused(answer.status_code, _said(answer), path)

    async def download(self, path: str, most: int) -> bytes:
        """The bytes of a file, never more than ``most``."""
        headers = {"apikey": self.place.key, "Authorization": f"Bearer {await self._token()}"}
        data = bytearray()
        try:
            async with (
                httpx2.AsyncClient(timeout=UPLOAD_S, follow_redirects=False) as http,
                http.stream("GET", self.place.url + path, headers=headers) as answer,
            ):
                if not answer.is_success:
                    log.warning("a file was refused: %d", answer.status_code)
                    raise NotFound("This file is not there any more.")
                async for part in answer.aiter_bytes():
                    data += part
                    if len(data) > most:
                        raise NotFound("This file is not what it should be.")
        except httpx2.HTTPError as exc:
            raise await self._unreachable(exc) from exc
        return bytes(data)

    async def picture_of(self, address: Any) -> tuple[bytes, str] | None:
        """An avatar at Discord's picture address. From nowhere else."""
        path = re.fullmatch(r"https://cdn\.discordapp\.com(/[\w./-]{1,200})", str(address or ""))
        if path is None:
            return None
        try:
            async with httpx2.AsyncClient(timeout=10, follow_redirects=False) as http:
                answer = await http.get(f"{self.place.pictures}{path[1]}?size=128")
        except httpx2.HTTPError as exc:
            log.info("no avatar: %s", type(exc).__name__)
            return None
        kind = kind_of(answer.content)
        if answer.status_code != httpx2.codes.OK or len(answer.content) > AVATAR_BYTES or not kind:
            return None
        return answer.content, kind

    async def _request(
        self, method: str, path: str, *, headers: dict[str, str], signed: bool = True,
        wait: float = 30, **what: Any,
    ) -> httpx2.Response:  # fmt: skip
        headers = {"apikey": self.place.key, **headers}
        if signed:
            headers["Authorization"] = f"Bearer {await self._token()}"
        try:
            async with httpx2.AsyncClient(timeout=wait, follow_redirects=False) as http:
                return await http.request(method, self.place.url + path, headers=headers, **what)
        except httpx2.HTTPError as exc:
            raise await self._unreachable(exc) from exc

    async def _unreachable(self, exc: httpx2.HTTPError) -> NoAnswer:
        log.warning("the online service cannot be reached: %s", type(exc).__name__)
        found = await look(way_of_app("Supabase", self.place.url))
        if found.ok:
            return NoAnswer("The connection broke off.", "Try again.")
        return NoAnswer(found.message, found.hint, setting=found.setting)

    async def _ask(
        self, method: str, path: str, *, body: Any = None, signed: bool = True,
        headers: dict[str, str] | None = None, wait: float = 30,
    ) -> dict[str, Any]:  # fmt: skip
        """One request. A list in the answer is given back as ``rows``."""
        answer = await self._request(method, path, headers=headers or {}, signed=signed, wait=wait,
                                     json=body)  # fmt: skip
        said = _said(answer)
        if said is not None and answer.is_success:
            return said if isinstance(said, dict) else {"rows": said}
        raise _refused(answer.status_code, said, path)


def _said(answer: httpx2.Response) -> Any:
    """The JSON of an answer. None: it is not from Supabase, but a page of the network in between."""
    try:
        return answer.json() if answer.content else {}
    except ValueError:
        return None


def _strange(what: str) -> NoAnswer:
    log.warning("unexpected answer of the online service: %s", what)
    return NoAnswer("The online service gave an answer that cannot be used.",
                    "Try again in a few minutes.")  # fmt: skip


def _refused(status: int, said: Any, path: str) -> AccountError:
    code = said.get("error_code") or said.get("code") or "" if isinstance(said, dict) else ""
    code = re.sub(r"\W", "", str(code))[:60]
    log.warning("the online service answered %d %s to %s", status, code, path.partition("?")[0])
    if code in ENDED or (code == "PGRST303" and status == httpx2.codes.UNAUTHORIZED):
        return SignInEnded()
    if isinstance(said, dict) and (sentence := _sentence(code, said)):
        return AccountError(sentence, code="REFUSED")
    if isinstance(said, dict) and status == httpx2.codes.NOT_FOUND:
        return AccountError("The online part of Forge Studio is not set up completely.",
                            hint=NOT_FINISHED, code="MISSING")  # fmt: skip
    return NoAnswer(f"The online service answered with an error ({status}).",
                    "Try again in a few minutes.")  # fmt: skip


def _sentence(code: str, said: dict[str, Any]) -> str | None:
    """What a rule of the database or the Edge Function says to the person."""
    error = said.get("error")
    if isinstance(error, dict) and isinstance(error.get("message"), str):  # the Edge Function
        return str(error["message"])[:300]
    message = str(said.get("message") or "")
    if code in RAISED and not message.startswith(POSTGRES_SAYS):
        return message[:300]
    return OF_POSTGRES.get(code)
