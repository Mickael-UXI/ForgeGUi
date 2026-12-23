"""The Studio's web server. It listens on 127.0.0.1 only and answers only its own window."""

from __future__ import annotations

import asyncio
import contextlib
import functools
import hmac
import html
import json
import os
import re
import secrets
import subprocess
import sys
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import Annotated, Any, Literal, TypeVar, get_args

import uvicorn
from pydantic import BaseModel, ConfigDict, Field, RootModel, ValidationError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    Response,
    StreamingResponse,
)
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from forge_studio.catalog import risk_of
from forge_studio.config import ForgeSettings
from forge_studio.context import AppContext
from forge_studio.errors import AccountError, ForgeError, NotFound, StudioError
from forge_studio.gateway.server import _listen, _Server
from forge_studio.logging_setup import get_logger
from forge_studio.media import audio, draw, poster, uikit
from forge_studio.media.ambience import ELEMENTS, PLACES
from forge_studio.media.audio import SPACES
from forge_studio.media.draw import FontName
from forge_studio.media.icons import ICONS
from forge_studio.media.music import FORMS, MOODS, STYLES
from forge_studio.media.screen import DEVICES
from forge_studio.media.screens import TEMPLATES
from forge_studio.media.sounds import SOUNDS
from forge_studio.models.audio import CreateAmbienceInput, CreateMusicInput, CreateSoundInput
from forge_studio.models.media import CreateVfxInput
from forge_studio.models.picture import CreateThumbnailInput
from forge_studio.models.render import Look, RenderPreviewInput
from forge_studio.models.ui import CreateUiKitInput, CreateUiScreenInput, Role
from forge_studio.models.video import Move
from forge_studio.outside import outside_program
from forge_studio.profiles import DISPATCHER, tools_in
from forge_studio.services import audio_making, poster_making, ui_making
from forge_studio.services.media_service import draw_effect, effect_facts
from forge_studio.studio import goals
from forge_studio.studio.accounts.chatgpt import CALLBACK_PATH
from forge_studio.studio.accounts.keys import ApiKey
from forge_studio.studio.app import Studio
from forge_studio.studio.attachments import OPENABLE
from forge_studio.studio.cloud import CALLBACK_PATH as DISCORD_CALLBACK
from forge_studio.studio.conversations import AGENT_NAMES, Agent, Conversation, FixReason
from forge_studio.studio.door import DOOR_PATH
from forge_studio.studio.folders import places
from forge_studio.studio.painting import PaintInput
from forge_studio.studio.preferences import Preferences
from forge_studio.studio.runs import Mode, To, members
from forge_studio.studio.skills import MAX_PACK_BYTES
from forge_studio.studio.support import report
from forge_studio.studio.toolbox import Decision
from forge_studio.studio.vault import Vault
from forge_studio.tools.registry import ToolDefinition

log = get_logger("studio.server")
WEB = Path(__file__).parent / "web"
COOKIE = "forge_studio"
# For the system browser after a sign-in. The callback checks the state it carries.
PUBLIC = frozenset([CALLBACK_PATH, DISCORD_CALLBACK, "/static/callback.css"])
# What works before somebody has signed in, besides /api/cloud/...
BEFORE_SIGN_IN = frozenset(["/api/state", "/api/events", "/api/report"])
SAFE_METHODS = frozenset(["GET", "HEAD"])
CLOSE_CONNECTIONS_AFTER_S = 2
CONTENT_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; "
    "img-src 'self' blob: data:; media-src 'self' blob:; connect-src 'self' blob:; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'"
)


MOST_SHOWN_TEXT = 200_000
PLAYED = {
    ".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/mp4", ".webm": "video/webm",
    ".mkv": "video/webm", ".wav": "audio/wav", ".mp3": "audio/mpeg", ".ogg": "audio/ogg",
    ".flac": "audio/flac", ".m4a": "audio/mp4",
}  # fmt: skip


# --- what the page may send ---------------------------------------------------------------------


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SendBody(_Body):
    text: str
    to: To
    mode: Mode = "talk"
    files: list[str] = Field(default_factory=list, max_length=200)


class ShowFileBody(_Body):
    name: str = Field(max_length=700)
    how: Literal["folder", "program"]


class FixBody(_Body):
    message: str
    reason: FixReason
    text: str = ""
    to: To


class RetryBody(_Body):
    message: str
    agent: Agent


class PauseBody(_Body):
    paused: bool


class ConfirmBody(_Body):
    criteria: list[Annotated[str, Field(max_length=500)]] = Field(max_length=goals.MAX_CRITERIA)
    check: str | None = Field(None, max_length=500)
    max_rounds: int = Field(8, ge=1, le=50)
    max_tokens: int = Field(1_000_000, ge=1_000, le=100_000_000)


class AnswerBody(_Body):
    answer: str | None = Field(None, max_length=20_000)
    files: list[str] = Field(default_factory=list, max_length=200)


class TitleBody(_Body):
    title: str = Field(max_length=500)


class DecisionBody(_Body):
    decision: Decision


class KeyBody(_Body):
    key: str = Field(max_length=2000)


class CheckBody(_Body):
    answer: bool = False  # ask the model for one word as well


class SignInBody(_Body):
    account: str | None = Field(None, max_length=200)


class ToolBody(_Body):
    arguments: dict[str, Any] = Field(default_factory=dict)


class PathBody(_Body):
    path: str = Field(max_length=4000)


class BlenderBody(_Body):
    path: str | None = Field(None, max_length=4000)


class ImproveBody(_Body):
    text: str = Field(min_length=1, max_length=20_000)
    agent: Agent


class FolderBody(_Body):
    path: str | None = Field(None, max_length=4000)


class FileBody(_Body):
    path: str = Field(max_length=1000)
    text: str = Field(max_length=3_000_000)
    seen: float | None = None  # `changed` of the version that was edited; None: a new file


class NewBody(_Body):
    path: str = Field(max_length=1000)


class MoveBody(NewBody):
    to: str = Field(max_length=1000)


class TabsBody(_Body):
    tabs: list[str] = Field(max_length=40)


class TrySoundBody(_Body):
    kind: Literal["sound"]
    arguments: CreateSoundInput


class TryAmbienceBody(_Body):
    kind: Literal["ambience"]
    arguments: CreateAmbienceInput


class TryMusicBody(_Body):
    kind: Literal["music"]
    arguments: CreateMusicInput


class TryVfxBody(_Body):
    kind: Literal["vfx"]
    arguments: CreateVfxInput


class TryKitBody(_Body):
    kind: Literal["ui_kit"]
    arguments: CreateUiKitInput


class TryScreenBody(_Body):
    kind: Literal["ui_screen"]
    arguments: CreateUiScreenInput


class TryThumbnailBody(_Body):
    kind: Literal["thumbnail"]
    arguments: CreateThumbnailInput


class TryBody(
    RootModel[
        TrySoundBody
        | TryAmbienceBody
        | TryMusicBody
        | TryVfxBody
        | TryKitBody
        | TryScreenBody
        | TryThumbnailBody
    ]
):
    """Something that is only listened to or looked at."""


class MediaBody(_Body):
    kind: str = Field(max_length=20)
    name: str = Field(max_length=200)


class SkillBody(_Body):
    text: str = Field(max_length=100_000)


Handler = Callable[[Request], Awaitable[Any]]
BodyT = TypeVar("BodyT", bound=BaseModel)


async def _read(request: Request, model: type[BodyT]) -> BodyT:
    try:
        return model.model_validate(await request.json())
    except (ValueError, ValidationError) as exc:
        raise StudioError("The app sent something it should not.", code="BAD_REQUEST") from exc


async def _bytes(request: Request, most: int) -> bytes:
    data = bytearray()
    async for piece in request.stream():
        data += piece
        if len(data) > most:
            raise StudioError(f"This file is too large. At most {most // 2**20} MB.")
    return bytes(data)


def _answering(handler: Handler) -> Handler:
    """Turn results and known errors into JSON. Unknown errors stay in the log."""

    async def answer(request: Request) -> Response:
        try:
            result = await handler(request)
        except ForgeError as exc:
            problem = {"code": exc.code, "message": exc.message, "hint": exc.hint,
                       "action": getattr(exc, "action", None)}  # fmt: skip
            status = 404 if isinstance(exc, NotFound) else 409
            return JSONResponse({"error": problem}, status_code=status)
        except Exception:
            log.exception("%s failed", request.url.path)
            problem = {"code": "INTERNAL_ERROR", "hint": "The log has the details.",
                       "message": "Something went wrong inside Forge Studio.", "action": None}  # fmt: skip
            return JSONResponse({"error": problem}, status_code=500)
        return result if isinstance(result, Response) else JSONResponse(result or {})

    return answer


# --- the guard ----------------------------------------------------------------------------------


class StudioGuard:
    """Only the window that got the key may talk to the server.

    Any page in a browser can send requests to 127.0.0.1, so a request needs the cookie that the
    window received, the right Host, and for changes the right Origin as well.
    """

    def __init__(self, app: Any, studio: Studio, key: str) -> None:
        self._app = app
        self._studio = studio
        self._key = key
        self._cookie = secrets.token_urlsafe(32)
        self._host = f"127.0.0.1:{studio.port}"

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "lifespan":
            await self._app(scope, receive, send)
            return
        if scope["type"] != "http":
            await send({"type": "websocket.close", "code": 1008})
            return
        request = Request(scope)
        if request.headers.get("host") != self._host:
            await _refuse("Wrong host.")(scope, receive, send)
        elif scope["path"] == DOOR_PATH:
            await self._studio.door.admit(self._app, scope, receive, send)
        elif scope["path"] in PUBLIC:
            await self._app(scope, receive, send)
        elif scope["path"] == "/" and "key" in request.query_params:
            await self._welcome(request)(scope, receive, send)
        elif not hmac.compare_digest(
            request.cookies.get(COOKIE, "").encode(), self._cookie.encode()
        ):
            await _refuse("Open Forge Studio from its icon or with `forge studio`.")(
                scope, receive, send
            )
        elif request.method not in SAFE_METHODS and (
            request.headers.get("origin") != f"http://{self._host}"
        ):
            await _refuse("Wrong origin.")(scope, receive, send)
        elif self._studio.locked and _needs_sign_in(scope["path"]):
            await _SIGN_IN_FIRST(scope, receive, send)
        else:
            await self._app(scope, receive, _with_headers(send))

    def _welcome(self, request: Request) -> Response:
        """Change the key in the address for a cookie, so the address does not stay useful."""
        if not hmac.compare_digest(request.query_params["key"].encode(), self._key.encode()):
            return _refuse("This address is no longer valid.")
        response = Response(status_code=303, headers={"Location": "/"})
        response.set_cookie(COOKIE, self._cookie, httponly=True, samesite="strict", path="/")
        return response


def _needs_sign_in(path: str) -> bool:
    inner = path.startswith("/api/") and not path.startswith("/api/cloud/")
    return inner and path not in BEFORE_SIGN_IN


_SIGN_IN_FIRST = JSONResponse(
    {"error": {"code": "SIGN_IN_FIRST", "message": "Sign in with Discord first.", "hint": None,
               "action": None}},
    status_code=403,
)  # fmt: skip


def _refuse(message: str) -> Response:
    return Response(message, status_code=403, media_type="text/plain")


def _with_headers(send: Any) -> Any:
    async def wrapped(message: Any) -> None:
        if message["type"] == "http.response.start":
            message["headers"] = [
                *message.get("headers", []),
                (b"content-security-policy", CONTENT_POLICY.encode()),
                (b"x-content-type-options", b"nosniff"),
                (b"referrer-policy", b"no-referrer"),
                (b"cross-origin-resource-policy", b"same-origin"),
            ]
        await send(message)

    return wrapped


# --- the routes ---------------------------------------------------------------------------------


def build_routes(studio: Studio) -> list[Route | Mount]:
    routes: list[Route | Mount] = []

    def route(path: str, method: str = "GET") -> Callable[[Handler], Handler]:
        def register(handler: Handler) -> Handler:
            routes.append(Route(path, _answering(handler), methods=[method]))
            return handler

        return register

    def agent_of(request: Request) -> Agent:
        name = str(request.path_params["agent"])
        if name not in AGENT_NAMES:
            raise NotFound("There is no such account.")
        return name

    def keyed(request: Request) -> ApiKey:
        found = studio.keys.get(agent_of(request))
        if found is None:
            raise NotFound("This one needs no key.")
        return found

    @route("/")
    async def index(_: Request) -> Response:
        page = (WEB / "index.html").read_text(encoding="utf-8")
        if studio.preferences.value.look.is_light:  # known before the script runs: no black flash
            page = page.replace("<html ", "<html data-light ", 1)
        return HTMLResponse(page, headers={"Cache-Control": "no-store"})

    @route("/api/state")
    async def state(_: Request) -> dict[str, Any]:
        if studio.locked:  # nothing of the work that is on this computer
            look = studio.preferences.value.model_dump()
            return {"cloud": studio.person(), "preferences": look, "seq": studio.hub.seq}
        return studio.state()

    @route("/api/events")
    async def events(request: Request) -> Response:
        after = request.headers.get("last-event-id") or request.query_params.get("after", "0")
        stream = _event_stream(studio, int(after) if after.isdecimal() else 0)
        return StreamingResponse(
            stream, media_type="text/event-stream", headers={"Cache-Control": "no-store"}
        )

    @route("/api/report")
    async def error_report(_: Request) -> dict[str, str]:
        return {"text": await asyncio.to_thread(report, studio)}

    @route("/api/update", "POST")
    async def look_for_update(_: Request) -> dict[str, Any]:
        await studio.check_updates(asked=True)
        return {"update": studio.update}

    @route("/api/journey")
    async def journey(_: Request) -> dict[str, Any]:
        return studio.journey.state()

    @route("/api/journey/beat", "POST")
    async def beat(_: Request) -> dict[str, Any]:
        return studio.journey.beat()

    # conversations

    @route("/api/conversations", "POST")
    async def create(_: Request) -> dict[str, Any]:
        return studio.conversations.create().model_dump()

    @route("/api/conversations/{id}")
    async def read(request: Request) -> dict[str, Any]:
        found = studio.conversations.get(request.path_params["id"])
        return {**found.model_dump(), "seq": studio.hub.seq}

    @route("/api/conversations/{id}", "PATCH")
    async def rename(request: Request) -> dict[str, Any]:
        body = await _read(request, TitleBody)
        changed = studio.conversations.rename(request.path_params["id"], body.title)
        studio.hub.publish("conversation", **changed.head())
        return changed.head()

    @route("/api/conversations/{id}", "DELETE")
    async def delete(request: Request) -> None:
        await studio.delete_conversation(request.path_params["id"])

    @route("/api/conversations/{id}/messages", "POST")
    async def send(request: Request) -> dict[str, Any]:
        body = await _read(request, SendBody)
        conversation = studio.conversations.get(request.path_params["id"])
        sent = await studio.runs.start(conversation, body.text, body.to, body.mode, body.files)
        studio.versions.forget(conversation.id)  # what was corrected is settled now
        return sent.model_dump()

    # files that the user attached

    @route("/api/conversations/{id}/files", "POST")
    async def attach(request: Request) -> dict[str, Any]:
        conversation = studio.conversations.get(request.path_params["id"])
        name = request.query_params.get("name", "")
        return (await studio.files.add(conversation.id, name, request.stream())).model_dump()

    @route("/api/conversations/{id}/files/picture/{name:path}")
    async def attached_picture(request: Request) -> Response:
        at = request.path_params
        path = await asyncio.to_thread(studio.files.view, at["id"], at["name"])
        return FileResponse(path, media_type="image/png", headers={"Cache-Control": "no-store"})

    @route("/api/conversations/{id}/files/play/{name:path}")
    async def attached_film(request: Request) -> Response:
        at = request.path_params
        path = studio.files.path(at["id"], at["name"])
        type_ = PLAYED.get(path.suffix.lower())
        if type_ is None:
            raise NotFound("This is neither a video nor a sound.")
        return FileResponse(path, media_type=type_, headers={"Cache-Control": "no-store"})

    @route("/api/conversations/{id}/files/about/{name:path}")
    async def about_attached(request: Request) -> dict[str, Any]:
        """Where it is, whether a program may open it, and what it says if it is a text."""
        at = request.path_params
        (part,) = await asyncio.to_thread(studio.files.parts, at["id"], [at["name"]])
        path, text = studio.files.path(at["id"], at["name"]), None
        if part.sort in ("text", "roblox"):
            text = await asyncio.to_thread(studio.files.text, at["id"], at["name"])
        return {
            "path": str(path), "opens": path.suffix.lower() in OPENABLE,
            "text": text and text[:MOST_SHOWN_TEXT], "cut": len(text or "") > MOST_SHOWN_TEXT,
        }  # fmt: skip

    @route("/api/conversations/{id}/files/show", "POST")
    async def show_attached(request: Request) -> None:
        body = await _read(request, ShowFileBody)
        path = studio.files.path(request.path_params["id"], body.name)
        if body.how == "folder":
            _reveal(path)
        elif path.suffix.lower() in OPENABLE:
            _open(path)
        else:
            raise StudioError("This kind of file is not opened from here.",
                              hint="Look at it in its folder.")  # fmt: skip

    @route("/api/conversations/{id}/retry", "POST")
    async def retry(request: Request) -> None:
        body = await _read(request, RetryBody)
        conversation = studio.conversations.get(request.path_params["id"])
        await studio.runs.retry(conversation, body.message, body.agent)

    @route("/api/run/stop", "POST")
    async def stop(_: Request) -> None:
        await studio.runs.stop()

    @route("/api/run/pause", "POST")
    async def pause(request: Request) -> None:
        studio.runs.pause((await _read(request, PauseBody)).paused)

    def conversation_of(request: Request) -> Conversation:
        return studio.conversations.get(request.path_params["id"])

    @route("/api/conversations/{id}/fix", "POST")
    async def fix(request: Request) -> dict[str, Any]:
        body = await _read(request, FixBody)
        conversation = conversation_of(request)
        made = await studio.versions.fix(
            conversation, body.message, body.reason, body.text, body.to
        )
        return made.model_dump()

    @route("/api/conversations/{id}/versions/{message}", "POST")
    async def use_version(request: Request) -> None:
        await studio.versions.use(conversation_of(request), request.path_params["message"])

    @route("/api/conversations/{id}/versions/{message}/scene.glb")
    async def version_model(request: Request) -> Response:
        path = studio.versions.model(conversation_of(request), request.path_params["message"])
        return FileResponse(
            path, media_type="model/gltf-binary", headers={"Cache-Control": "no-store"}
        )

    @route("/api/conversations/{id}/compare/{left}/{right}")
    async def compare(request: Request) -> dict[str, Any]:
        at = request.path_params
        return studio.versions.compare(conversation_of(request), at["left"], at["right"])

    @route("/api/conversations/{id}/goal", "POST")
    async def confirm_goal(request: Request) -> None:
        body = await _read(request, ConfirmBody)
        await goals.confirm(studio.runs, conversation_of(request), **body.model_dump())

    @route("/api/conversations/{id}/goal/go-on", "POST")
    async def go_on(request: Request) -> None:
        body = await _read(request, AnswerBody)
        await goals.go_on(studio.runs, conversation_of(request), body.answer, body.files)

    @route("/api/conversations/{id}/goal/approve", "POST")
    async def approve_goal(request: Request) -> None:
        await goals.approve(studio.runs, conversation_of(request))

    @route("/api/conversations/{id}/goal", "DELETE")
    async def drop_goal(request: Request) -> None:
        goals.drop(studio.runs, conversation_of(request))

    @route("/api/approvals/{id}", "POST")
    async def approve(request: Request) -> None:
        body = await _read(request, DecisionBody)
        studio.toolbox.answer(request.path_params["id"], body.decision)

    @route("/api/improve", "POST")
    async def improve(request: Request) -> dict[str, Any]:
        body = await _read(request, ImproveBody)
        better = await studio.improve(body.agent, body.text)
        return {"text": better.text, "changes": better.changes}

    # folders: `which` is "vault" or "code"

    @route("/api/places")
    async def look_at_places(request: Request) -> dict[str, Any]:
        path = request.query_params.get("path")
        return await asyncio.to_thread(places, Path(path) if path else None)

    @route("/api/folders/{which}", "PUT")
    async def open_folder(request: Request) -> dict[str, Any]:
        body = await _read(request, FolderBody)
        studio.open_folder(request.path_params["which"], body.path)
        return studio.folders()

    @route("/api/folders/{which}/tree")
    async def tree(request: Request) -> dict[str, Any]:
        folder = studio.folder(request.path_params["which"])
        return {"entries": await asyncio.to_thread(folder.tree)}

    @route("/api/folders/{which}/search")
    async def search(request: Request) -> dict[str, Any]:
        folder = studio.folder(request.path_params["which"])
        words = request.query_params.get("q", "")[:200]
        return {"found": await asyncio.to_thread(folder.search, words)}

    @route("/api/folders/{which}/file")
    async def read_file(request: Request) -> dict[str, Any]:
        folder = studio.folder(request.path_params["which"])
        file = await asyncio.to_thread(folder.read, request.query_params.get("path", ""))
        return file.shown()

    @route("/api/folders/{which}/file", "PUT")
    async def write_file(request: Request) -> dict[str, Any]:
        folder = studio.folder(request.path_params["which"])
        body = await _read(request, FileBody)
        return (await asyncio.to_thread(folder.write, body.path, body.text, body.seen)).shown()

    @route("/api/folders/{which}/folder", "POST")
    async def make_folder(request: Request) -> None:
        folder = studio.folder(request.path_params["which"])
        folder.make_folder((await _read(request, NewBody)).path)

    @route("/api/folders/{which}/move", "POST")
    async def move(request: Request) -> dict[str, Any]:
        folder = studio.folder(request.path_params["which"])
        body = await _read(request, MoveBody)
        if isinstance(folder, Vault) and body.path.endswith(".md"):
            return {"mended": await asyncio.to_thread(folder.rename, body.path, body.to)}
        folder.move(body.path, body.to)
        return {"mended": 0}

    @route("/api/folders/{which}/bin", "POST")
    async def throw_away(request: Request) -> dict[str, Any]:
        folder = studio.folder(request.path_params["which"])
        body = await _read(request, NewBody)
        return {"now": await asyncio.to_thread(folder.throw_away, body.path)}

    def vault() -> Vault:
        folder = studio.folder("vault")
        assert isinstance(folder, Vault)
        return folder

    @route("/api/vault/graph")
    async def graph(_: Request) -> dict[str, Any]:
        return await asyncio.to_thread(vault().graph)

    @route("/api/vault/note")
    async def note(request: Request) -> dict[str, Any]:
        return await asyncio.to_thread(vault().note, request.query_params.get("path", ""))

    @route("/api/vault/today", "POST")
    async def today(_: Request) -> dict[str, Any]:
        return {"path": await asyncio.to_thread(vault().today)}

    # skills

    @route("/api/skills")
    async def skills(_: Request) -> dict[str, Any]:
        return {"skills": studio.skills.shown()}

    @route("/api/skills", "PUT")
    async def save_skill(request: Request) -> dict[str, Any]:
        return {"name": studio.skills.save((await _read(request, SkillBody)).text).name}

    @route("/api/skills/file", "POST")
    async def install_skill(request: Request) -> dict[str, Any]:
        data = await _bytes(request, MAX_PACK_BYTES)
        return {"name": (await asyncio.to_thread(studio.skills.install, data)).name}

    @route("/api/skills/{name}", "DELETE")
    async def remove_skill(request: Request) -> None:
        studio.skills.remove(request.path_params["name"])

    # accounts

    @route("/api/preferences", "PUT")
    async def prefer(request: Request) -> None:
        studio.choose(await _read(request, Preferences))

    @route("/api/accounts/{agent}/check", "POST")
    async def check(request: Request) -> dict[str, Any]:
        body = await _read(request, CheckBody)
        return await studio.check(agent_of(request), answer=body.answer)

    @route("/api/accounts/chatgpt/sign-in", "POST")
    async def sign_in(request: Request) -> dict[str, Any]:
        return studio.sign_in_chatgpt((await _read(request, SignInBody)).account)

    @route("/api/accounts/chatgpt/sign-out", "POST")
    async def sign_out(_: Request) -> dict[str, Any]:
        confirmed = await studio.chatgpt.sign_out()
        studio.tell_accounts()
        return {"confirmed": confirmed}

    @route("/api/accounts/chatgpt/welcomed", "POST")
    async def welcomed(_: Request) -> None:
        studio.chatgpt.welcomed()
        studio.tell_accounts()

    @route("/api/cloud/sign-in", "POST")
    async def cloud_sign_in(_: Request) -> dict[str, Any]:
        return await studio.sign_in_discord()

    @route("/api/cloud/sign-out", "POST")
    async def cloud_sign_out(_: Request) -> None:
        await studio.cloud.sign_out()

    @route("/api/cloud/cancel", "POST")
    async def cloud_cancel(_: Request) -> None:
        studio.cloud.cancel()

    @route("/api/cloud/retry", "POST")
    async def cloud_retry(_: Request) -> dict[str, Any]:
        await studio.cloud.confirm()
        return studio.person()

    @route("/api/cloud/avatar")
    async def cloud_avatar(_: Request) -> Response:
        found = studio.cloud.picture()
        if found is None:
            raise NotFound("There is no picture.")
        data, kind = found
        return Response(data, media_type=kind, headers={"Cache-Control": "private, max-age=60"})

    @route("/api/accounts/{agent}/key", "PUT")
    async def save_key(request: Request) -> None:
        keyed(request).save((await _read(request, KeyBody)).key)
        studio.new_way(agent_of(request))

    @route("/api/accounts/{agent}/key", "DELETE")
    async def forget_key(request: Request) -> None:
        keyed(request).forget()
        studio.new_way(agent_of(request))

    @route("/api/thinking/{to}")
    async def thinking(request: Request) -> dict[str, Any]:
        to = str(request.path_params["to"])
        if to not in AGENT_NAMES and to not in ("both", "team"):
            raise NotFound("There is no such account.")
        agents = members(to, studio.preferences.value)
        return {"agents": await studio.thinking(agents)}

    @route("/api/accounts/{agent}/models")
    async def models(request: Request) -> dict[str, Any]:
        engine = await studio.engine(agent_of(request))
        return {"models": await engine.models()}

    @route(CALLBACK_PATH)
    async def signed_in(request: Request) -> Response:
        return await _finish_sign_in(studio, request)

    @route(DISCORD_CALLBACK)
    async def discord_signed_in(request: Request) -> Response:
        return await _finish_cloud_sign_in(studio, request)

    @route("/api/tabs", "PUT")
    async def keep_tabs(request: Request) -> None:
        studio.keep_tabs((await _read(request, TabsBody)).tabs)

    # sounds and pictures

    @route("/api/media/try", "POST")
    async def try_out(request: Request) -> Response:
        wanted = (await _read(request, TryBody)).root
        data, type_, facts = await asyncio.to_thread(
            _make, wanted.arguments, studio.app.media.picture
        )
        headers = {"Cache-Control": "no-store", "X-Forge-Facts": json.dumps(facts)}
        return Response(data, media_type=type_, headers=headers)

    @route("/api/media/choices")
    async def media_choices(request: Request) -> Any:
        """The names that the engine knows, so that the page has no list of its own."""
        groups: dict[str, list[str]] = {}
        for name, preset in SOUNDS.items():
            groups.setdefault(preset.group, []).append(name)
        return {
            "sounds": groups, "places": list(PLACES), "elements": list(ELEMENTS), "moods": list(MOODS),
            "styles": list(STYLES), "forms": {k: list(v) for k, v in FORMS.items()}, "spaces": ["dry", *SPACES],
            "looks": {k: {role: getattr(v, role) for role in get_args(Role)} for k, v in uikit.LOOKS.items()},
            "templates": list(TEMPLATES), "icons": list(ICONS),
            "devices": {k: [w, h] for k, (w, h, _) in DEVICES.items()},
            "formats": poster.FORMATS, "covers": list(poster.TEMPLATES), "backs": list(poster.BACKS),
            "effects": list(poster.EFFECTS), "marks": list(poster.MARKS), "fonts": list(get_args(FontName)),
            "moves": list(get_args(Move)), "lights": list(get_args(Look)),
        }  # fmt: skip

    @route("/api/media/screen/{name}")
    async def screen_recipe(request: Request) -> Any:
        return studio.app.media.recipe_of_screen(request.path_params["name"])

    @route("/api/media/pictures")
    async def pictures(_: Request) -> Any:
        """Everything that can stand in a thumbnail or a film, renders included."""
        return {"names": await asyncio.to_thread(studio.app.media.picture_names)}

    @route("/api/media/picture/any/{name}")
    async def any_picture(request: Request) -> Response:
        path = studio.app.media.picture_file(request.path_params["name"])
        return FileResponse(path, media_type="image/png", headers={"Cache-Control": "no-store"})

    @route("/api/media/view", "POST")
    async def view(request: Request) -> Response:
        """A look at the scene for trying out a camera. It leaves no file in the project."""
        data = await studio.stage.view(await _read(request, RenderPreviewInput))
        return Response(data, media_type="image/png", headers={"Cache-Control": "no-store"})

    @route("/api/media/paint", "POST")
    async def paint(request: Request) -> Any:
        return (await studio.paint(await _read(request, PaintInput))).model_dump(mode="json")

    @route("/api/media/bin", "POST")
    async def throw_media_away(request: Request) -> None:
        body = await _read(request, MediaBody)
        studio.app.media.throw_away(body.kind, body.name)
        studio.hub.publish("media")

    @route("/api/media/{kind}/{name}")
    async def media(request: Request) -> Response:
        path = studio.app.media.find(request.path_params["kind"], request.path_params["name"])
        type_ = {".wav": "audio/wav", ".mp4": "video/mp4"}.get(path.suffix, "image/png")
        return FileResponse(path, media_type=type_, headers={"Cache-Control": "no-store"})

    # the scene

    @route("/api/tools")
    async def tools(_: Request) -> dict[str, Any]:
        return {"tools": [_tool_in_words(t) for t in tools_in("full") if t.name != DISPATCHER]}

    @route("/api/stage.glb")
    async def model(_: Request) -> Response:
        if not studio.stage.path.is_file():
            raise NotFound("There is no model yet.")
        return FileResponse(
            studio.stage.path, media_type="model/gltf-binary", headers={"Cache-Control": "no-store"}
        )

    @route("/api/images/{id}")
    async def image(request: Request) -> Response:
        path = studio.toolbox.image_path(request.path_params["id"])
        return FileResponse(
            path, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"}
        )

    @route("/api/tools/{name}", "POST")
    async def run_tool(request: Request) -> dict[str, Any]:
        body = await _read(request, ToolBody)
        result = await studio.toolbox.call_as_user(request.path_params["name"], body.arguments)
        return result.model_dump(mode="json")

    @route("/api/blender", "POST")
    async def look_for_blender(request: Request) -> None:
        body = await _read(request, BlenderBody)
        await studio.look_for_blender(Path(body.path) if body.path else None)

    @route("/api/blender/install", "POST")
    async def install_blender(request: Request) -> None:
        studio.blender_setup.start()

    @route("/api/blender/cancel", "POST")
    async def cancel_blender(request: Request) -> None:
        await studio.blender_setup.cancel()

    @route("/api/reveal", "POST")
    async def reveal(request: Request) -> None:
        path = studio.app.policy.resolve(Path((await _read(request, PathBody)).path))
        if not path.exists():
            raise NotFound("This file is gone.")
        _reveal(path)

    routes.append(Mount("/static", StaticFiles(directory=WEB)))
    return routes


def _make(
    params: CreateSoundInput
    | CreateAmbienceInput
    | CreateMusicInput
    | CreateVfxInput
    | CreateUiKitInput
    | CreateUiScreenInput
    | CreateThumbnailInput,
    picture: ui_making.Finder,
) -> tuple[bytes, str, dict[str, Any]]:
    """The file, its type, and what the page needs to know to show it."""
    if isinstance(params, CreateVfxInput):
        return draw_effect(params), "image/png", effect_facts(params)
    if isinstance(params, CreateUiKitInput):
        look = uikit.look_of(params.style, {str(k): v for k, v in params.colors.items()})
        drawn = draw.png(uikit.specimen(look, params.title))
        return drawn, "image/png", {"contrast": uikit.readability(look)}
    if isinstance(params, CreateUiScreenInput):
        it = ui_making.designed(params, picture)
        findings = [f.model_dump() for f in it.findings]
        facts = {"findings": findings, "places": it.places, "parts": it.written}
        return draw.png(it.drawn), "image/png", facts
    if isinstance(params, CreateThumbnailInput):
        made = poster_making.made(
            params, picture, shrink=1 if params.format == "roblox_icon" else 2
        )
        about = {
            "findings": [vars(f) for f in made.findings], "placed": made.placed,
            **poster_making.settled(made.plan),
        }  # fmt: skip
        return draw.png(made.picture), "image/png", about
    if isinstance(params, CreateMusicInput):
        samples, _, facts = audio_making.played(audio_making.arranged(params))
    elif isinstance(params, CreateAmbienceInput):
        samples, facts = audio_making.ambience_of(params)
    else:
        samples, facts = audio_making.sound(params)
    return audio.to_wav(samples), "audio/wav", facts


def _tool_in_words(tool: ToolDefinition) -> dict[str, Any]:
    """What the page needs to draw a form for a tool."""
    return {
        "name": tool.name, "title": tool.title, "group": tool.group, "risk": risk_of(tool),
        "what": tool.description.split("\n", 1)[0], "schema": tool.input_model.model_json_schema(),
    }  # fmt: skip


async def _event_stream(studio: Studio, after: int) -> AsyncIterator[bytes]:
    yield b"retry: 1000\n\n"
    async for event in studio.hub.follow(after):
        if event is None:
            yield b": still here\n\n"
        else:
            body = json.dumps({"kind": event.kind, **event.data}, ensure_ascii=False)
            yield f"id: {event.seq}\ndata: {body}\n\n".encode()


SIGN_IN_PAGE = """<!doctype html><html lang="{language}"><meta charset="utf-8">
<meta name="viewport" content="width=device-width"><title>Forge Studio</title>
<link rel="stylesheet" href="/static/callback.css">
<main><h1>{title}</h1><p>{text}</p></main></html>"""
BACK_TO_THE_APP = "You can close this tab and go back to Forge Studio."


@functools.cache
def _portuguese() -> dict[str, str]:
    """The page's own translations, for the one page that runs no script."""
    lines = (WEB / "js" / "pt.js").read_text(encoding="utf-8").splitlines()
    pairs = (re.fullmatch(r'  ("(?:[^"\\]|\\.)*"): ("(?:[^"\\]|\\.)*"),', line) for line in lines)
    return {json.loads(pair[1]): json.loads(pair[2]) for pair in pairs if pair}


def _returned(studio: Studio, request: Request, title: str, text: str) -> Response:
    """The page the system browser shows. It never repeats anything from the address."""
    chosen = studio.preferences.value.language
    if chosen == "auto":
        chosen = "pt" if request.headers.get("accept-language", "").startswith("pt") else "en"
    words = _portuguese() if chosen == "pt" else {}
    page = SIGN_IN_PAGE.format(
        language="pt-BR" if chosen == "pt" else "en",
        title=html.escape(words.get(title, title)), text=html.escape(words.get(text, text)),
    )  # fmt: skip
    headers = {
        "Content-Security-Policy": "default-src 'none'; style-src 'self'",
        "Referrer-Policy": "no-referrer", "Cache-Control": "no-store",
    }  # fmt: skip
    return HTMLResponse(page, headers=headers)


async def _finish_sign_in(studio: Studio, request: Request) -> Response:
    result: dict[str, Any] = {"ok": True}
    title, text = "ChatGPT is connected", BACK_TO_THE_APP
    try:
        await studio.chatgpt.finish(dict(request.query_params))
        studio.new_way("chatgpt")
    except ForgeError as problem:
        exc = await studio.why("chatgpt", problem) if isinstance(problem, AccountError) else problem
        result = {"ok": False, "message": exc.message, "hint": exc.hint}
        title, text = exc.message, exc.hint or ""
    studio.tell_accounts()  # first, so that the page knows the account when it reads the result
    studio.hub.publish("sign_in", **result)
    return _returned(studio, request, title, text)


async def _finish_cloud_sign_in(studio: Studio, request: Request) -> Response:
    """The window learns the result from the event of the account."""
    title, text = "You are signed in", BACK_TO_THE_APP
    try:
        await studio.cloud.finish(dict(request.query_params))
    except ForgeError as problem:
        title, text = problem.message, problem.hint or ""
    return _returned(studio, request, title, text)


def _reveal(path: Path) -> None:
    """Show a file in the system's file manager."""
    if sys.platform == "win32":
        command = ["explorer", f"/select,{path}"]
    elif sys.platform == "darwin":
        command = ["open", "-R", str(path)]
    else:
        command = ["xdg-open", str(path if path.is_dir() else path.parent)]
    _started(command, "The file manager could not be opened.", path)


def _open(path: Path) -> None:
    """Open a file with the program that the user has for it. Only for kinds that hold no program."""
    if sys.platform == "win32":
        try:
            os.startfile(path)  # noqa: S606 - a kind of file that holds no program
        except OSError as exc:
            raise StudioError("No program is set for this kind of file.", hint=str(path)) from exc
        return
    command = ["open" if sys.platform == "darwin" else "xdg-open", str(path)]
    _started(command, "No program is set for this kind of file.", path)


def _started(command: list[str], sorry: str, path: Path) -> None:
    try:
        with outside_program():
            subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # noqa: S603
    except OSError as exc:
        raise StudioError(sorry, hint=str(path)) from exc


# --- running it ---------------------------------------------------------------------------------


class RunningStudio:
    """The server and everything behind it, as an async context."""

    def __init__(self, settings: ForgeSettings, **studio_options: Any) -> None:
        self._settings = settings
        self._options = studio_options
        self._stack = contextlib.AsyncExitStack()
        self.address = ""  # holds the key: give it to the window, never to a log
        self.studio: Studio

    async def __aenter__(self) -> RunningStudio:
        async with self._stack as stack:
            listener = _listen("127.0.0.1", self._settings.studio.port)
            stack.callback(listener.close)
            port = int(listener.getsockname()[1])
            app = AppContext(self._settings)
            stack.push_async_callback(app.aclose)
            self.studio = Studio(app, port, **self._options)
            key = secrets.token_urlsafe(32)
            web: Starlette = self.studio.door.build(build_routes(self.studio))
            server = _Server(
                uvicorn.Config(
                    StudioGuard(web, self.studio, key), log_config=None, access_log=False,
                    log_level=self._settings.logging.level.lower(), server_header=False,
                    proxy_headers=False, timeout_graceful_shutdown=CLOSE_CONNECTIONS_AFTER_S,
                )
            )  # fmt: skip
            serving = asyncio.create_task(server.serve(sockets=[listener]))

            async def close() -> None:
                await self.studio.stop()
                server.should_exit = True
                await asyncio.gather(serving, return_exceptions=True)

            stack.push_async_callback(close)
            while not server.started:
                if serving.done():
                    await serving
                    raise StudioError("Forge Studio could not start; see the log.")
                await asyncio.sleep(0.02)
            await self.studio.start()
            self.address = f"http://127.0.0.1:{port}/?key={key}"
            self._stack = stack.pop_all()
        return self

    async def __aexit__(self, *details: Any) -> None:
        await self._stack.__aexit__(*details)
