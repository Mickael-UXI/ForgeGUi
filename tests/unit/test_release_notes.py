"""The release notes are made from the changelog, and refuse to be made without an entry."""

from __future__ import annotations

import re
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
    assert "\n### " in made.stdout
    assert "{v}" not in made.stdout


def test_the_notes_read_well_on_the_release_page(request: pytest.FixtureRequest) -> None:
    made = notes(request.config.rootpath).stdout
    assert re.findall(r"\]\((?!https://)", made) == []
    # The repository is private: the page must not send people to it, nor offer its source code.
    assert "Mickael-UXI/ForgeGUi" not in made and ".tar.gz" not in made and ".whl" not in made
    # Lines are not broken in the middle of a sentence, and tables and lists stay what they are.
    assert "administrator rights and no Python" in made
    assert "\n| File | For |\n|---|---|\n| `ForgeStudio-Setup" in made
    starts = ("- ", "#", "|", "**")
    lines = [line.strip() for line in made.splitlines() if line.strip()]
    assert all(s.startswith(starts) or s[0].isupper() for s in lines)
