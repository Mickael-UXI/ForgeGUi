"""Open the Studio: in a window of its own where the system has a web view, else in the browser."""

from __future__ import annotations

import asyncio
import contextlib
import signal
import sys
import threading
import webbrowser
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any

from forge_studio.config import ForgeSettings
from forge_studio.errors import StudioError
from forge_studio.logging_setup import get_logger
from forge_studio.studio.accounts.chatgpt import APP_NAME
from forge_studio.studio.server import RunningStudio

log = get_logger("studio.window")
SIZE = (1440, 900)
SMALLEST = (960, 620)
BACKGROUND = "#23272B"  # the page's own, so the window does not flash while it loads
START_S = 60


def web_view() -> Any | None:
    """pywebview, when it is installed and its engine can show our page."""
    try:
        import webview  # noqa: PLC0415 - optional

        engine = webview.initialize()
    except Exception as exc:  # nothing to draw with, or no display
        log.info("No window of our own: %s", exc)
        return None
    if engine.renderer == "mshtml":  # Internet Explorer's engine: WebView2 is not installed
        log.info("No window of our own: Microsoft Edge WebView2 is missing")
        return None
    return webview


@contextlib.asynccontextmanager
async def only_one(home: Path) -> AsyncIterator[None]:
    """Two apps on one folder would open the same project twice. The system frees the lock itself
    when the program ends, however it ends."""
    folder = home / "studio"
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "app.lock").open("a+b") as file:
        try:
            if sys.platform == "win32":
                import msvcrt  # noqa: PLC0415

                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl  # noqa: PLC0415

                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise StudioError(
                "Forge Studio is already open.", hint="Use the window that is open, or close it."
            ) from None
        yield


async def serve_until(
    settings: ForgeSettings, ready: Callable[[str], None], stop: asyncio.Event
) -> None:
    async with only_one(settings.resolved_home), RunningStudio(settings) as running:
        ready(running.address)
        await stop.wait()


def run_in_browser(settings: ForgeSettings, announce: Callable[[str], None], *, show: bool) -> None:
    """Serve until Ctrl-C. ``show`` opens the page in the default browser."""

    async def main() -> None:
        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        for number in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(number, stop.set)
            except NotImplementedError:  # Windows
                signal.signal(number, lambda *_: loop.call_soon_threadsafe(stop.set))

        def ready(address: str) -> None:
            announce(address)
            if show:
                webbrowser.open(address)

        await serve_until(settings, ready, stop)

    asyncio.run(main())


class Background:
    """The Studio served from a thread of its own, for programs whose main thread is a window."""

    def __init__(self, settings: ForgeSettings) -> None:
        self.settings = settings
        self.address = ""
        self._failure: BaseException | None = None
        self._started = threading.Event()
        self._loop = asyncio.new_event_loop()
        self._stop = asyncio.Event()
        self._thread = threading.Thread(target=self._serve, name="forge-studio-server")

    def _ready(self, address: str) -> None:
        self.address = address
        self._started.set()

    def _serve(self) -> None:
        try:
            self._loop.run_until_complete(serve_until(self.settings, self._ready, self._stop))
        except BaseException as exc:
            self._failure = exc
        finally:
            self._started.set()
            self._loop.close()

    def __enter__(self) -> Background:
        self._thread.start()
        self._started.wait(START_S)
        if self._failure is not None or not self.address:
            self.__exit__()
            raise self._failure or StudioError("Forge Studio did not start in time.")
        return self

    def __exit__(self, *_: object) -> None:
        with contextlib.suppress(RuntimeError):  # the loop is already closed after a failure
            self._loop.call_soon_threadsafe(self._stop.set)
        self._thread.join()


def run_in_window(webview: Any, settings: ForgeSettings) -> None:
    """The window needs the main thread, so the server gets its own."""
    with Background(settings) as background:
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        webview.create_window(
            APP_NAME, background.address, width=SIZE[0], height=SIZE[1], min_size=SMALLEST,
            background_color=BACKGROUND, text_select=True,
        )  # fmt: skip
        webview.start()
