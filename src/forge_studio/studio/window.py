"""Open the Studio: in a window of its own where the system has a web view, else in the browser."""

from __future__ import annotations

import asyncio
import contextlib
import signal
import threading
import webbrowser
from collections.abc import Callable
from typing import Any

from forge_studio.config import ForgeSettings
from forge_studio.logging_setup import get_logger
from forge_studio.studio.accounts.chatgpt import APP_NAME
from forge_studio.studio.server import RunningStudio

log = get_logger("studio.window")
SIZE = (1440, 900)
SMALLEST = (960, 620)
BACKGROUND = "#23272B"  # the page's own, so the window does not flash while it loads
START_S = 60


def web_view() -> Any | None:
    """pywebview, when it is installed and has something to draw with."""
    try:
        import webview  # noqa: PLC0415 - optional
    except ImportError:
        return None
    return webview


async def serve_until(
    settings: ForgeSettings, ready: Callable[[str], None], stop: asyncio.Event
) -> None:
    async with RunningStudio(settings) as running:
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


def run_in_window(webview: Any, settings: ForgeSettings) -> None:
    """The window needs the main thread, so the server gets its own."""
    address: list[str] = []
    failure: list[BaseException] = []
    started = threading.Event()
    loop = asyncio.new_event_loop()
    stop = asyncio.Event()

    def ready(value: str) -> None:
        address.append(value)
        started.set()

    def serve() -> None:
        try:
            loop.run_until_complete(serve_until(settings, ready, stop))
        except BaseException as exc:
            failure.append(exc)
        finally:
            started.set()
            loop.close()

    thread = threading.Thread(target=serve, name="forge-studio-server")
    thread.start()
    try:
        started.wait(START_S)
        if failure:
            raise failure[0]
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        webview.create_window(
            APP_NAME, address[0], width=SIZE[0], height=SIZE[1], min_size=SMALLEST,
            background_color=BACKGROUND, text_select=True,
        )  # fmt: skip
        webview.start()
    finally:
        with contextlib.suppress(RuntimeError):  # the loop is already closed after a failure
            loop.call_soon_threadsafe(stop.set)
        thread.join()
