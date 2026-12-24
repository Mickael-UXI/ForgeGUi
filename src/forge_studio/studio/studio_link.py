"""The live link with Roblox Studio: the app's side.

The plugin in Studio asks for work and waits for the answer (long polling), because a plugin can
only make requests. It shows the secret that was written into its file. One Studio window is one
session. What comes back from a game is text of whoever made the game: data, never instructions.
"""

from __future__ import annotations

import asyncio
import contextlib
import hmac
import json
import secrets
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from forge_studio.errors import GatewayError, NotFound, StudioError
from forge_studio.gateway.files import read_private_json, write_private_json
from forge_studio.ids import new_ulid
from forge_studio.logging_setup import get_logger
from forge_studio.roblox import studio_plugin
from forge_studio.studio.answers import read_bytes

log = get_logger("studio.link")
HOLD_S = 20.0  # how long a request of the plugin waits for work
GONE_S = 12.0  # without a request for this long, the window was closed
ANSWER_S = 60.0
MOST_BYTES = 12 * 1024 * 1024
MOST_WINDOWS = 8


class NoStudio(StudioError):
    code = "NO_STUDIO"

    def __init__(self) -> None:
        super().__init__(
            "No game is connected.",
            hint="Open your game in Roblox Studio. The area Roblox shows how to connect it.",
        )


@dataclass
class Job:
    kind: str
    title: str
    args: dict[str, Any]
    answer: asyncio.Future[dict[str, Any]]
    id: str = field(default_factory=new_ulid)


@dataclass
class Window:
    """One open game in Roblox Studio."""

    name: str
    place: int
    current: bool  # whether its plugin is the one that this app would install
    id: str = field(default_factory=lambda: secrets.token_urlsafe(12))
    jobs: asyncio.Queue[Job] = field(default_factory=asyncio.Queue)
    given: dict[str, Job] = field(default_factory=dict)
    holding: int = 0
    seen: float = field(default_factory=time.monotonic)

    @property
    def here(self) -> bool:
        return self.holding > 0 or bool(self.given) or time.monotonic() - self.seen < GONE_S


class StudioLink:
    def __init__(
        self,
        file: Path,
        open_door: Callable[[], Awaitable[int]],
        ports: Sequence[int],
        tell: Callable[[], None],
    ) -> None:
        self._file = file
        self._open_door = open_door
        self._ports = ports
        self._tell = tell
        self._windows: dict[str, Window] = {}
        self._chosen: str | None = None
        self._watching: asyncio.Task[None] | None = None
        saved: dict[str, Any] = {}
        with contextlib.suppress(GatewayError):
            saved = read_private_json(file) or {}
        self._token = str(saved.get("token") or "")
        self.folder = studio_plugin.plugins_folder()

    # --- the plugin -----------------------------------------------------------------------

    async def start(self) -> None:
        """When somebody has installed the plugin: listen for it, and keep it up to date."""
        if not self._token:
            return
        try:
            await self._open_door()
        except StudioError as exc:
            log.warning("%s", exc.message)
        if self.folder is not None and self._installed() == "old":
            with contextlib.suppress(OSError):
                await asyncio.to_thread(self._write, self.folder)

    def _installed(self) -> str:
        if self.folder is None or not self._token:
            return "no"
        return studio_plugin.installed(self.folder, self._token, self._ports)

    def _write(self, folder: Path) -> Path:
        return studio_plugin.install(folder, self._token, self._ports)

    async def install(self) -> Path:
        """Put the plugin where Roblox Studio finds it."""
        place = self.folder
        if place is None:
            raise StudioError("Roblox Studio is not known on this system.",
                              hint="It exists for Windows and Mac.")  # fmt: skip
        if not self._token:
            self._token = secrets.token_urlsafe(32)
            write_private_json(self._file, {"token": self._token})
        try:
            path = await asyncio.to_thread(self._write, place)
        except OSError as exc:
            raise StudioError("The plugin could not be written.", hint=f"{place}: {exc.strerror}") from exc  # fmt: skip
        await self._open_door()
        self._tell()
        return path

    def uninstall(self) -> None:
        if self.folder is not None:
            (self.folder / studio_plugin.FILE).unlink(missing_ok=True)
        self._token = ""
        self._file.unlink(missing_ok=True)
        for window in list(self._windows.values()):
            self._drop(window)
        self._tell()

    # --- the windows ----------------------------------------------------------------------

    def state(self) -> dict[str, Any]:
        here = self._here()
        chosen = self._pick(here)
        return {
            "plugin": self._installed(), "possible": self.folder is not None,
            "windows": [
                {"id": w.id, "name": w.name, "place": w.place, "current": w.current,
                 "chosen": w is chosen}
                for w in here
            ],
        }  # fmt: skip

    def _here(self) -> list[Window]:
        return [w for w in self._windows.values() if w.here]

    def _pick(self, here: list[Window]) -> Window | None:
        return next((w for w in here if w.id == self._chosen), here[-1] if here else None)

    @property
    def connected(self) -> bool:
        return bool(self._here())

    def choose(self, id_: str) -> None:
        if id_ not in self._windows:
            raise NotFound("This game is not connected any more.")
        self._chosen = id_
        self._tell()

    def needed(self) -> Window:
        """The game that a change goes to."""
        window = self._pick(self._here())
        if window is None:
            raise NoStudio
        return window

    async def ask(self, kind: str, title: str = "", **args: Any) -> dict[str, Any]:
        """Have something done in the open game."""
        window = self.needed()
        job = Job(kind, title, {**args, "title": title}, asyncio.get_running_loop().create_future())
        window.jobs.put_nowait(job)
        try:
            async with asyncio.timeout(ANSWER_S):
                return await job.answer
        except TimeoutError:
            raise StudioError(
                "Roblox Studio gave no answer.",
                hint="Look at its window: a question may be open there. Then look whether the "
                "change arrived before you repeat it.",
            ) from None
        finally:
            window.given.pop(job.id, None)

    def _drop(self, window: Window) -> None:
        self._windows.pop(window.id, None)
        left = list(window.given.values())
        while not window.jobs.empty():
            left.append(window.jobs.get_nowait())
        for job in left:
            if not job.answer.done():
                job.answer.set_exception(NoStudio())

    async def _watch(self) -> None:
        """Notice windows that were closed, for they do not always say goodbye."""
        while self._windows:
            await asyncio.sleep(GONE_S / 4)
            gone = [w for w in self._windows.values() if not w.here]
            for window in gone:
                self._drop(window)
            if gone:
                self._tell()

    async def close(self) -> None:
        for window in list(self._windows.values()):
            self._drop(window)
        if self._watching is not None:
            self._watching.cancel()
            await asyncio.gather(self._watching, return_exceptions=True)

    # --- what the plugin asks ---------------------------------------------------------------

    def routes(self) -> list[Route]:
        return [
            Route(f"/link/{name}", self._guarded(work), methods=["POST"])
            for name, work in (("hello", self._hello), ("next", self._next), ("bye", self._bye))
        ]

    def _guarded(self, work: Callable[[Request, dict[str, Any]], Awaitable[Response]]) -> Any:
        async def handler(request: Request) -> Response:
            shown = request.headers.get("x-forge-token", "")
            right = self._token and hmac.compare_digest(shown.encode(), self._token.encode())
            # A page in a browser always says where it comes from; the plugin never does.
            if not right or "origin" in request.headers:
                return JSONResponse({}, status_code=403)
            try:
                body = json.loads(await read_bytes(request, MOST_BYTES))
            except (ValueError, StudioError):
                body = None
            if not isinstance(body, dict):
                return JSONResponse({}, status_code=400)
            return await work(request, body)

        return handler

    async def _hello(self, _: Request, body: dict[str, Any]) -> Response:
        while len(self._windows) >= MOST_WINDOWS:
            self._drop(next(iter(self._windows.values())))
        place = body.get("place")
        window = Window(
            str(body.get("name") or "")[:100], place if isinstance(place, int) else 0,
            body.get("version") == studio_plugin.version(),
        )  # fmt: skip
        self._windows[window.id] = window
        if self._watching is None or self._watching.done():
            self._watching = asyncio.create_task(self._watch())
        self._tell()
        return JSONResponse({"session": window.id})

    async def _next(self, request: Request, body: dict[str, Any]) -> Response:
        window = self._windows.get(str(body.get("session")))
        if window is None:
            return JSONResponse({}, status_code=410)
        window.seen = time.monotonic()
        self._take(window, body.get("done"))
        window.holding += 1
        try:
            job = await self._work_for(window, request)
        finally:
            window.holding -= 1
            window.seen = time.monotonic()
        if job is None:
            return JSONResponse({"job": None})
        return JSONResponse(
            {"job": {"id": job.id, "kind": job.kind, "title": job.title, "args": job.args}}
        )

    async def _work_for(self, window: Window, request: Request) -> Job | None:
        until = time.monotonic() + HOLD_S
        while (left := until - time.monotonic()) > 0:
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(min(left, 1.0)):
                    job = await window.jobs.get()
                if job.answer.done():
                    continue  # nobody waits for it any more
                window.given[job.id] = job
                return job
            if window.id not in self._windows or await request.is_disconnected():
                return None
        return None

    def _take(self, window: Window, done: Any) -> None:
        if not isinstance(done, dict):
            return
        job = window.given.pop(str(done.get("id")), None)
        if job is None or job.answer.done():
            return
        value = done.get("value")
        if done.get("ok") is True:
            job.answer.set_result(value if isinstance(value, dict) else {})
        else:
            said = " ".join(str(done.get("problem") or "no reason given").split())[:400]
            job.answer.set_exception(StudioError(f"Roblox Studio says: {said}"))

    async def _bye(self, _: Request, body: dict[str, Any]) -> Response:
        window = self._windows.get(str(body.get("session")))
        if window is not None:
            self._drop(window)
            self._tell()
        return JSONResponse({})
