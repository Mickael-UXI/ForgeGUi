"""Skills: working instructions that an agent reads when a task fits them.

A skill is a folder with a ``SKILL.md`` in the open Agent Skills format. Some come with Forge; the
user can add their own in ``FORGE_HOME/skills``. Agents see the names and descriptions, and read
the rest only when they need it. Nothing in a skill is ever run.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from forge_studio.errors import StudioError
from forge_studio.logging_setup import get_logger
from forge_studio.security.paths import atomic_write_text

log = get_logger("studio.skills")
SHIPPED = Path(__file__).parents[1] / "skillpack"
MAX_CHARS = 60_000
MAX_DESCRIPTION = 1024
_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_PARTS = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*\r?\n(.*)\Z", re.S)


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    area: str
    body: str
    own: bool  # the user's, not one that came with Forge


def parse(text: str, *, own: bool = True) -> Skill:
    if len(text) > MAX_CHARS:
        raise StudioError("This skill is too long.", hint=f"At most {MAX_CHARS:,} characters.")
    parts = _PARTS.match(text)
    try:
        head = yaml.safe_load(parts[1]) if parts else None
    except yaml.YAMLError:
        head = None
    if parts is None or not isinstance(head, dict):
        raise StudioError("A skill begins with its name and description between two --- lines.")
    name, description = str(head.get("name", "")), str(head.get("description", "")).strip()
    if len(name) > 64 or not _NAME.fullmatch(name):
        raise StudioError("The name of a skill has small letters, digits and single hyphens.")
    if not description or len(description) > MAX_DESCRIPTION:
        raise StudioError(f"A skill needs a description of at most {MAX_DESCRIPTION} characters.")
    if not parts[2].strip():
        raise StudioError("This skill has no instructions.")
    extra = head.get("metadata")
    area = str(extra.get("area", "")) if isinstance(extra, dict) else ""
    return Skill(name, description, area or "Your own", parts[2].strip(), own)


class SkillShelf:
    def __init__(self, own: Path, turned_off: Callable[[], Collection[str]]) -> None:
        self._own = own
        self._turned_off = turned_off
        self._shipped = self._read(SHIPPED, own=False)

    @staticmethod
    def _read(folder: Path, *, own: bool) -> dict[str, Skill]:
        found = {}
        for path in sorted(folder.glob("*/SKILL.md")):
            try:
                skill = parse(path.read_text(encoding="utf-8"), own=own)
            except (OSError, UnicodeDecodeError, StudioError) as exc:
                log.warning("the skill %s cannot be used: %s", path.parent.name, exc)
                continue
            found[skill.name] = skill
        return found

    def all(self) -> list[Skill]:
        """The user's own version of a shipped skill takes its place."""
        return sorted((self._shipped | self._read(self._own, own=True)).values(),
                      key=lambda s: s.name)  # fmt: skip

    def active(self) -> list[Skill]:
        off = self._turned_off()
        return [s for s in self.all() if s.name not in off]

    def shown(self) -> list[dict[str, Any]]:
        off = self._turned_off()
        return [
            {"name": s.name, "description": s.description, "area": s.area, "body": s.body,
             "own": s.own, "shipped": s.name in self._shipped, "on": s.name not in off}
            for s in self.all()
        ]  # fmt: skip

    def save(self, text: str) -> Skill:
        skill = parse(text)
        atomic_write_text(self._own / skill.name / "SKILL.md", text, overwrite=True)
        return skill

    def remove(self, name: str) -> None:
        """Only the user's own ones."""
        if not _NAME.fullmatch(name) or not (self._own / name / "SKILL.md").is_file():
            raise StudioError("Only your own skills can be removed.", hint="Turn it off instead.")
        (self._own / name / "SKILL.md").unlink()
        folder = self._own / name
        if not any(folder.iterdir()):
            folder.rmdir()

    def in_words(self) -> str:
        """For the instructions of an agent."""
        skills = self.active()
        if not skills:
            return ""
        lines = "\n".join(f"- {s.name}: {s.description}" for s in skills)
        return (
            "\nSkills hold working instructions for a kind of task. When one fits, read it with "
            f"skill_read before you begin:\n{lines}\n"
        )
