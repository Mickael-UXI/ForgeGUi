"""The Windows app without a console: every problem is told in a message box."""

from __future__ import annotations

import os
import sys
from typing import TYPE_CHECKING

from forge_studio.errors import ForgeError

if TYPE_CHECKING:
    from forge_studio.config import ForgeSettings

NAME = "Forge Studio"


def main() -> int:
    for name in ("stdout", "stderr"):  # None in a windowed program; libraries write to them
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))  # noqa: SIM115
    try:
        _run()
    except ForgeError as exc:
        tell(f"{exc.message}\n\n{exc.hint or ''}".strip())
        return 1
    except Exception as exc:
        from forge_studio.logging_setup import get_logger  # noqa: PLC0415

        get_logger("studio.desktop").exception("Forge Studio could not start")
        tell(f"Forge Studio could not start.\n\n{type(exc).__name__}: {exc}")
        return 1
    return 0


def _run() -> None:
    from forge_studio.config import load_settings  # noqa: PLC0415
    from forge_studio.logging_setup import setup_logging  # noqa: PLC0415
    from forge_studio.studio.window import run_in_browser, run_in_window, web_view  # noqa: PLC0415

    settings = load_settings()
    setup_logging(settings.logging, settings.resolved_home / "logs")
    view = web_view()
    if view is not None:
        run_in_window(view, settings)
    elif sys.platform == "win32":
        _run_beside_a_box(settings)
    else:
        run_in_browser(settings, tell, show=True)


def _run_beside_a_box(settings: ForgeSettings) -> None:
    """Without a web view the page opens in the browser, and the box is how to end the app."""
    import webbrowser  # noqa: PLC0415

    from forge_studio.studio.window import Background  # noqa: PLC0415

    with Background(settings) as background:
        webbrowser.open(background.address)
        tell("Forge Studio is open in your browser.\n\nChoose OK when you are done, to close it.")


def tell(text: str) -> None:
    if sys.platform == "win32":
        import ctypes  # noqa: PLC0415

        ctypes.windll.user32.MessageBoxW(None, text, NAME, 0x10040)  # information, in front
    else:
        sys.stderr.write(f"{NAME}: {text}\n")
