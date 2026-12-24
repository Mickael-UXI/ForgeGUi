"""Skills: working instructions that an agent reads when a task fits them.

A skill is a folder with a ``SKILL.md`` in the open Agent Skills format. Some come with Forge; the
user can add their own in ``FORGE_HOME/skills``. Agents see the names and descriptions, and read
the rest only when they need it. Nothing in a skill is ever run: scripts are text to an agent.
"""

from __future__ import annotations

import io
import re
import shutil
import zipfile
from collections.abc import Callable, Collection
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

from forge_studio.errors import StudioError
from forge_studio.logging_setup import get_logger
from forge_studio.security.paths import atomic_write_bytes, atomic_write_text

log = get_logger("studio.skills")
SHIPPED = Path(__file__).parents[1] / "skillpack"
MAX_CHARS = 60_000
MAX_DESCRIPTION = 1024
MAX_FILES = 300
MAX_PACK_BYTES = 8 * 1024 * 1024
READABLE = frozenset(
    [
        ".md",
        ".txt",
        ".json",
        ".yaml",
        ".yml",
        ".toml",
        ".csv",
        ".lua",
        ".luau",
        ".py",
        ".js",
        ".mjs",
        ".cjs",
        ".ts",
        ".cs",
        ".cpp",
        ".h",
        ".glsl",
        ".hlsl",
        ".html",
        ".css",
        ".svg",
        ".xml",
        ".sh",
    ]
)
ASKS_FIRST = "forge-ask-first"
_SAFE_PATH = re.compile(r"[\w][\w .()\-]*(?:/[\w][\w .()\-]*)*")
_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_PARTS = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*\r?\n(.*)\Z", re.S)


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    area: str
    body: str
    own: bool  # the user's, not one that came with Forge
    files: dict[str, Path] = field(default_factory=dict)  # beside SKILL.md, by their path in it

    def path(self, name: str) -> Path:
        path = self.files.get(name)
        if path is None:
            listed = ", ".join(list(self.files)[:40]) or "none"
            raise StudioError(f"The skill has no file {name!r}.", hint=f"Its files: {listed}.")
        return path

    def is_text(self, name: str) -> bool:
        return self.path(name).suffix.lower() in READABLE

    def read(self, name: str) -> str:
        path = self.path(name)
        if path.suffix.lower() not in READABLE or path.stat().st_size > MAX_CHARS:
            raise StudioError(f"{name} is not a text that can be read here.")
        return path.read_text(encoding="utf-8", errors="replace")


def _files_of(folder: Path) -> dict[str, Path]:
    found = (p for p in sorted(folder.rglob("*")) if p.is_file() and not p.is_symlink())
    inside = {p.relative_to(folder).as_posix(): p for p in found}
    inside.pop("SKILL.md", None)
    return dict(list(inside.items())[:MAX_FILES])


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
            found[skill.name] = replace(skill, files=_files_of(path.parent))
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
             "files": list(s.files), "own": s.own, "shipped": s.name in self._shipped,
             "on": s.name not in off}
            for s in self.all()
        ]  # fmt: skip

    def save(self, text: str) -> Skill:
        skill = parse(text)
        atomic_write_text(self._own / skill.name / "SKILL.md", text, overwrite=True)
        return skill

    def install(self, data: bytes) -> Skill:
        """Add a skill from a ``.skill`` or ``.zip`` file. It is only unpacked, never run."""
        if len(data) > MAX_PACK_BYTES:
            raise StudioError("This file is too large for a skill.", hint="At most 8 MB.")
        try:
            pack = zipfile.ZipFile(io.BytesIO(data))
            entries = [i for i in pack.infolist() if not i.is_dir()]
        except zipfile.BadZipFile:
            raise StudioError("This is not a skill.",
                              hint="Choose a .skill or .zip file with a SKILL.md.") from None  # fmt: skip
        main = min((i.filename for i in entries if PurePosixPath(i.filename).name == "SKILL.md"),
                   key=len, default=None)  # fmt: skip
        if main is None:
            raise StudioError("There is no SKILL.md in this file.")
        if len(entries) > MAX_FILES + 1 or sum(i.file_size for i in entries) > 2 * MAX_PACK_BYTES:
            raise StudioError("This skill has too many files, or they are too large.")
        top = main.removesuffix("SKILL.md")
        text = pack.read(main).decode("utf-8", "replace")
        skill = parse(text)
        folder = self._own / skill.name
        parts: dict[str, bytes] = {}
        for entry in entries:
            inside = PurePosixPath(entry.filename.removeprefix(top))
            if not entry.filename.startswith(top) or entry.filename == main:
                continue
            if not _SAFE_PATH.fullmatch(str(inside)) or ".." in inside.parts:
                raise StudioError(f"The file name {entry.filename!r} is not allowed in a skill.")
            parts[str(inside)] = pack.read(entry)
        if folder.exists():
            self.remove(skill.name)
        for name, content in parts.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            atomic_write_bytes(folder / name, content, overwrite=True)
        atomic_write_text(folder / "SKILL.md", text, overwrite=True)
        return skill

    def remove(self, name: str) -> None:
        """Only the user's own ones."""
        if not _NAME.fullmatch(name) or not (self._own / name / "SKILL.md").is_file():
            raise StudioError("Only your own skills can be removed.", hint="Turn it off instead.")
        shutil.rmtree(self._own / name)

    def interview(self) -> str:
        """How to ask before building, as an order. It counts also when the skill is turned off,
        because the user chose it for this message."""
        skill = next(s for s in self.all() if s.name == ASKS_FIRST)
        return (
            "The user chose 'Ask first' for this message. When the user only asks something or "
            "chats, answer that in a few sentences, without questions and without a plan. "
            "Otherwise follow these instructions now, before you make or change anything:\n\n"
            f"{skill.body}"
        )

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
