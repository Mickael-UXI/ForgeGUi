"""Uploads to Roblox through Open Cloud's Assets API, for the account of whoever uses the app.

Facts: https://create.roblox.com/docs/cloud/guides/usage-assets (read on 24 December 2026). A file
is sent once. When the answer gets lost nobody knows whether Roblox has it, so nothing is repeated
on its own: a second copy would stay in the account.
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import httpx2

from forge_studio.errors import AccountError, ForgeError, StudioError, ValidationFailed

API = "https://apis.roblox.com"
MOST_BYTES = 20 * 1024 * 1024
MOST_NAME, MOST_ABOUT = 50, 1000
SEND_S, ASK_S = 180.0, 30.0
WAITS_S = (1, 1, 2, 2, 3, 3, 5, 5, 5, 8, 8, 10, 10, 10, 10)  # between two looks at an upload
AssetKind = Literal["Image", "Audio", "Model"]
State = Literal["working", "reviewing", "approved", "rejected"]
TYPES: dict[str, tuple[AssetKind, str]] = {
    ".png": ("Image", "image/png"), ".jpg": ("Image", "image/jpeg"),
    ".jpeg": ("Image", "image/jpeg"), ".wav": ("Audio", "audio/wav"),
    ".mp3": ("Audio", "audio/mpeg"), ".ogg": ("Audio", "audio/ogg"),
    ".flac": ("Audio", "audio/flac"), ".glb": ("Model", "model/gltf-binary"),
    ".fbx": ("Model", "model/fbx"),
}  # fmt: skip
_STATES: dict[str, State] = {
    "Approved": "approved", "Rejected": "rejected", "Reviewing": "reviewing",
}  # fmt: skip
_OPERATION = re.compile(r"(?:operations/)?([A-Za-z0-9_\-]{1,100})")
Headers = Callable[[], Awaitable[dict[str, str]]]


@dataclass(frozen=True)
class Creator:
    """To whom an upload belongs."""

    kind: Literal["user", "group"]
    id: int

    def __str__(self) -> str:
        return f"{self.kind}:{self.id}"


@dataclass(frozen=True)
class Sent:
    operation: str
    asset_id: int | None = None
    state: State = "working"


class LostAnswer(StudioError):
    """The file was on its way when the connection broke."""

    code = "LOST_ANSWER"


def checked(path: Path) -> tuple[AssetKind, str, bytes]:
    """The file, if Roblox takes one like it."""
    known = TYPES.get(path.suffix.lower())
    if known is None:
        raise ValidationFailed(
            f"Roblox takes no {path.suffix or 'such'} files from here.",
            hint="Pictures (png, jpg), sounds (wav, mp3, ogg, flac) and models (glb, fbx) work.",
        )
    size = path.stat().st_size
    if size > MOST_BYTES:
        longer = " A song may be cut or made shorter." if known[0] == "Audio" else ""
        raise ValidationFailed(
            f"'{path.name}' has {size / 2**20:.0f} MB; Roblox takes at most 20 MB.",
            hint=f"Make it smaller and try again.{longer}",
        )
    return *known, path.read_bytes()


class OpenCloud:
    def __init__(self, headers: Headers, api: str = API) -> None:
        self._headers = headers
        self._api = api

    async def send(self, path: Path, name: str, about: str, creator: Creator) -> Sent:
        """Send one file, and stay until Roblox has made an asset of it or a minute is over."""
        kind, type_, data = await asyncio.to_thread(checked, path)
        wanted = {
            "assetType": kind, "displayName": name[:MOST_NAME], "description": about[:MOST_ABOUT],
            "creationContext": {"creator": {f"{creator.kind}Id": str(creator.id)}},
        }  # fmt: skip
        form = {
            "request": (None, json.dumps(wanted), "application/json"),
            "fileContent": (f"file{path.suffix.lower()}", data, type_),
        }
        try:
            answer = await self._ask("POST", "/assets/v1/assets", SEND_S, files=form)
        except httpx2.ConnectError as exc:
            raise _no_way() from exc
        except httpx2.HTTPError as exc:
            raise LostAnswer(
                "The connection broke while the file was on its way.",
                hint="Roblox may have it all the same. Look under Creations in Roblox's Creator "
                "Hub before you send it again.",
            ) from exc
        found = _OPERATION.fullmatch(str(answer.get("path") or answer.get("operationId") or ""))
        if found is None:
            raise StudioError("Roblox's answer could not be understood.",
                              hint="Look under Creations in Roblox's Creator Hub.")  # fmt: skip
        return await self.follow(found[1])

    async def follow(self, operation: str) -> Sent:
        """Wait for an upload. What is not ready after a minute can be asked for again."""
        for wait in (0, *WAITS_S):
            await asyncio.sleep(wait)
            sent = await self.look(operation)
            if sent.state != "working":
                return sent
        return sent

    async def look(self, operation: str) -> Sent:
        try:
            answer = await self._ask("GET", f"/assets/v1/operations/{operation}", ASK_S)
        except (httpx2.HTTPError, _Busy):
            return Sent(operation)  # the file is there; only the news is missing
        if not answer.get("done"):
            return Sent(operation)
        made = answer.get("response") or {}
        if answer.get("error") or not str(made.get("assetId", "")).isdigit():
            raise ValidationFailed(
                f"Roblox did not take the file: {_words(answer.get('error')) or 'no reason given'}",
                hint="Nothing was added to your account.",
            )
        said = str((made.get("moderationResult") or {}).get("moderationState") or "")
        # An asset without a word about its check can be used, but the check may still come.
        return Sent(operation, int(made["assetId"]), _STATES.get(said, "reviewing"))

    async def state_of(self, asset_id: int) -> State | None:
        """What became of the check of an asset. None: Roblox does not say it now."""
        try:
            answer = await self._ask("GET", f"/assets/v1/assets/{asset_id}", ASK_S)
        except (httpx2.HTTPError, ForgeError):
            return None
        said = str((answer.get("moderationResult") or {}).get("moderationState") or "")
        return _STATES.get(said)

    async def _ask(self, method: str, path: str, wait: float, **more: Any) -> dict[str, Any]:
        headers = await self._headers()
        async with httpx2.AsyncClient(timeout=wait, follow_redirects=False) as http:
            answer = await http.request(method, self._api + path, headers=headers, **more)
        try:
            body = answer.json()
        except ValueError:
            body = {}
        if answer.status_code == httpx2.codes.OK and isinstance(body, dict):
            return body
        raise _refused(answer.status_code, _words(body))


class _Busy(StudioError):
    code = "BUSY"


def _no_way() -> StudioError:
    return StudioError("Roblox cannot be reached.", hint="Nothing was sent. Check the connection.")


def _words(body: Any) -> str:
    """The sentence in an error of Roblox, short and in one line."""
    if isinstance(body, dict):
        errors = body.get("errors")
        if isinstance(errors, list) and errors and isinstance(errors[0], dict):
            body = errors[0]
        text = body.get("message") or body.get("detail") or ""
        return " ".join(str(text).split())[:300]
    return ""


def _refused(status: int, words: str) -> ForgeError:
    if status in (401, 403):
        return AccountError(
            f"Roblox refused the upload{': ' + words if words else '.'}",
            hint="The key needs the API system 'assets' with read and write, for the account or "
            "group that you upload to. A key can also have ended, or be bound to another address.",
            action="connect",
        )
    if status == 429:
        return _Busy(
            "Roblox takes no more uploads right now.",
            hint="Nothing was sent. Wait a minute. Sounds also have a limit for each month.",
        )
    if status >= 500:
        return _Busy("Roblox has a problem of its own.", hint="Try again in a few minutes.")
    return ValidationFailed(f"Roblox did not take the file: {words or status}",
                            hint="Nothing was added to your account.")  # fmt: skip
