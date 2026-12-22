"""The shipped skills follow the format's limits and only name tools that exist."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

from forge_studio.tools.registry import discover_tools  # noqa: E402

PACK = Path(__file__).parents[2] / "src/forge_studio/skillpack"
SKILLS = sorted(PACK.glob("*/SKILL.md"))
ALLOWED = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}


@pytest.mark.parametrize("path", SKILLS, ids=lambda p: p.parent.name)
def test_a_skill_is_well_formed(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), "the header only counts from the first line"
    head, body = text[4:].split("\n---\n", 1)
    facts = yaml.safe_load(head)
    assert set(facts) <= ALLOWED
    assert facts["name"] == path.parent.name and re.fullmatch(r"[a-z0-9-]{1,64}", facts["name"])
    assert 80 < len(facts["description"]) <= 1024
    assert "Use when" in facts["description"] and "Do not use" in facts["description"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", facts["metadata"]["version"])
    assert facts["metadata"]["area"]
    assert len(text.splitlines()) < 500
    for part in ("## Procedure", "## Done means", "## Do not", "## Examples", "## Changes"):
        assert part in body, part
    assert len(re.findall(r"^\*\*.+?\*\*", body.split("## Examples")[1], re.M)) >= 3


@pytest.mark.parametrize("path", SKILLS, ids=lambda p: p.parent.name)
def test_a_skill_names_only_tools_that_exist(path: Path) -> None:
    named = set(re.findall(r"`(forge_[a-z0-9_]+)`", path.read_text(encoding="utf-8")))
    assert named, "a skill that names no tool does not help"
    assert not named - {t.name for t in discover_tools()}
