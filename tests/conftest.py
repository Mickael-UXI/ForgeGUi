"""Shared fixtures.

Blender-dependent tests are parametrized over every launcher present on the machine (the real
``blender`` binary and/or the ``bpy`` module) and skipped, with a reason, when none exists.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest

from forge_studio.config import ForgeSettings, load_settings
from forge_studio.context import AppContext


def detect_launchers() -> list[str]:
    found: list[str] = []
    if shutil.which("blender") or os.environ.get("FORGE_BLENDER_PATH"):
        found.append("binary")
    if importlib.util.find_spec("bpy") is not None:
        found.append("bpy")
    return found


LAUNCHERS = detect_launchers()


def make_settings(home: Path, launcher: str = "auto", **overrides: Any) -> ForgeSettings:
    """Settings isolated from the developer's real config and environment."""
    blender: dict[str, Any] = {"mode": launcher}
    if launcher == "binary" and os.environ.get("FORGE_BLENDER_PATH"):
        blender["path"] = os.environ["FORGE_BLENDER_PATH"]
    if launcher == "bpy":
        blender["bpy_python"] = sys.executable
    cli: dict[str, Any] = {"home": home, "blender": blender, "logging": {"to_file": False}}
    cli.update(overrides)
    return load_settings(
        project_dir=home, user_config=home / "no-user-config.toml", env={}, cli=cli
    )


@pytest.fixture
def forge_home(tmp_path: Path) -> Path:
    home = tmp_path / "forge-home"
    home.mkdir()
    return home


@pytest.fixture(params=LAUNCHERS or ["none"])
def launcher(request: pytest.FixtureRequest) -> str:
    if request.param == "none":
        pytest.skip("no Blender launcher available (install Blender or `pip install .[bpy]`)")
    return str(request.param)


@pytest.fixture
async def app(forge_home: Path, launcher: str) -> AsyncIterator[AppContext]:
    context = AppContext(make_settings(forge_home, launcher))
    try:
        yield context
    finally:
        await context.aclose()


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "blender: needs a Blender launcher (binary or bpy)")
    config.addinivalue_line("markers", "blender_binary: needs the real blender executable")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    skip_binary = pytest.mark.skip(reason="needs the real `blender` executable")
    skip_any = pytest.mark.skip(reason="needs Blender or the bpy module")
    for item in items:
        if "blender_binary" in item.keywords and "binary" not in LAUNCHERS:
            item.add_marker(skip_binary)
        elif "blender" in item.keywords and not LAUNCHERS:
            item.add_marker(skip_any)
