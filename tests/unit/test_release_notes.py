"""The release notes are made from the changelog, and refuse to be made without an entry."""

from __future__ import annotations

import subprocess
import sys

import pytest

from forge_studio import __version__


def notes(root: object, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "scripts/release_notes.py", *args],
        cwd=str(root), capture_output=True, text=True, encoding="utf-8", check=False,
        env={"PYTHONIOENCODING": "utf-8", **__import__("os").environ},
    )  # fmt: skip


def test_this_version_has_notes(request: pytest.FixtureRequest) -> None:
    root = request.config.rootpath
    assert notes(root, "--version").stdout.strip() == __version__
    made = notes(root)
    assert made.returncode == 0, made.stderr
    assert f"ForgeStudio-Setup-{__version__}.exe" in made.stdout
    assert "not signed" in made.stdout
    assert "### Added" in made.stdout
    assert "{v}" not in made.stdout
