"""The Luau code that skills hand out: its habits here, its behaviour in tests/luau with Lune."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
PACK = ROOT / "src/forge_studio/skillpack"
OURS = sorted(p for p in PACK.rglob("*.luau") if p.relative_to(PACK).parts[0].startswith("forge-"))


def _code(path: Path) -> str:
    """Without comments and texts, which may name what is not allowed."""
    text = re.sub(r"--\[\[.*?\]\]", "", path.read_text(encoding="utf-8"), flags=re.S)
    text = re.sub(r'"[^"\n]*"', '""', text)
    return re.sub(r"--.*", "", text)


def test_there_is_code_to_check() -> None:
    assert len(OURS) > 15


@pytest.mark.parametrize("path", OURS, ids=lambda p: f"{p.parents[0].name}/{p.name}")
def test_the_code_keeps_its_own_rules(path: Path) -> None:
    text, code = path.read_text(encoding="utf-8"), _code(path)
    assert text.startswith("--!strict\n") and text.endswith("\n")
    assert not re.search(r"(?<![\w.:])(wait|spawn|delay)\(", code), "the library task is used"
    assert not re.search(r"\b(_G|loadstring|getfenv|setfenv)\b", code)
    assert "TODO" not in text and not re.search(r"rbxassetid://\d", text)
    assert ":SetAsync(" not in code
    assert max(map(len, text.splitlines())) <= 130


def test_the_skills_name_files_that_exist() -> None:
    for skill in PACK.glob("forge-*/SKILL.md"):
        for named in re.findall(
            r"`((?:assets|scripts|references)/[\w./-]+)`", skill.read_text("utf-8")
        ):
            homes = [skill.parent, *(p.parent for p in PACK.glob("*/SKILL.md"))]
            assert any((home / named).exists() for home in homes), f"{skill.parent.name}: {named}"


def test_the_kits_work_in_the_simulation() -> None:
    lune = os.environ.get("FORGE_TEST_LUNE")
    if not lune:
        pytest.skip("set FORGE_TEST_LUNE to the lune program to run the tests in tests/luau")
    done = subprocess.run(
        [lune, "run", "tests/luau/run.luau"],
        check=False,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert int(re.findall(r"(\d+) passed, 0 failed", done.stdout)[0]) >= 49
