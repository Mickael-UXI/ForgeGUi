"""How the app starts and ends, without a real window."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from forge_studio.config import ForgeSettings
from forge_studio.errors import StudioError
from forge_studio.studio import desktop, window


@pytest.fixture
def settings(tmp_path: Path) -> ForgeSettings:
    return ForgeSettings(home=tmp_path)


class FakeView:
    """What run_in_window needs of pywebview."""

    def __init__(self, during: Any) -> None:
        self.settings: dict[str, Any] = {}
        self.address = ""
        self.during = during

    def create_window(self, _title: str, address: str, **_: Any) -> None:
        self.address = address

    def start(self) -> None:
        self.during()


def test_the_app_opens_once_and_again_after_it_was_closed(settings: ForgeSettings) -> None:
    def second() -> None:
        with pytest.raises(StudioError, match="already open"):
            window.run_in_window(FakeView(lambda: None), settings)

    view = FakeView(second)
    window.run_in_window(view, settings)
    assert view.address.startswith("http://127.0.0.1:")
    window.run_in_window(FakeView(lambda: None), settings)


def test_internet_explorers_engine_is_not_used(monkeypatch: pytest.MonkeyPatch) -> None:
    for renderer, usable in (("mshtml", False), ("edgechromium", True)):
        fake = SimpleNamespace(initialize=lambda r=renderer: SimpleNamespace(renderer=r))
        monkeypatch.setitem(__import__("sys").modules, "webview", fake)
        assert (window.web_view() is fake) is usable


def test_a_problem_is_told_in_words(
    monkeypatch: pytest.MonkeyPatch, settings: ForgeSettings
) -> None:
    told: list[str] = []
    monkeypatch.setattr(desktop, "tell", told.append)
    monkeypatch.setattr("forge_studio.config.load_settings", lambda: settings)
    monkeypatch.setattr(window, "web_view", lambda: FakeView(lambda: None))
    assert desktop.main() == 0
    assert told == []

    def broken(*_: Any) -> None:
        raise StudioError("Forge Studio is already open.", hint="Use that one.")

    monkeypatch.setattr(window, "run_in_window", broken)
    assert desktop.main() == 1
    assert told == ["Forge Studio is already open.\n\nUse that one."]
