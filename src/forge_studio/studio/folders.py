"""Folders of the user that the app may change: a folder of code, and the base of the vault.

Only text files, only inside the folder, never a hidden one. A file that changed on the disk since
it was read is not written over, and nothing is deleted for good: it moves to a bin.
"""

from __future__ import annotations

import os
import re
import shutil
import string
import sys
from collections.abc import Callable, Iterator
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from forge_studio.errors import NotFound, PathNotAllowed, StudioError
from forge_studio.ids import new_ulid
from forge_studio.logging_setup import get_logger
from forge_studio.patience import patiently
from forge_studio.security.paths import PathPolicy, atomic_write_bytes

log = get_logger("studio.folders")
MAX_FILE_BYTES = 2_000_000
MAX_ENTRIES = 5_000
MAX_FOUND = 200
SKIPPED = frozenset(
    ["node_modules", "__pycache__", "venv", "target", "dist", "build", "bin", "obj", "Library",
     "Temp", "DerivedDataCache", "Intermediate", "Binaries"]
)  # fmt: skip
TO_UTF_8 = "Open it in Notepad, choose Save as and the encoding UTF-8. Then it opens here."
AS_IN = "Write it as the list shows it, for example src/Main.luau."
_BAD_NAME = re.compile(r'[<>:"|?*\\\x00-\x1f]')


@dataclass(frozen=True)
class TextFile:
    path: str
    text: str
    changed: float

    def shown(self) -> dict[str, Any]:
        return {"path": self.path, "text": self.text, "changed": self.changed}


# Set while an agent uses one of the Studio's own tools; the user's changes are their own.
by_agent: ContextVar[bool] = ContextVar("by_agent", default=False)


class Folder:
    skipped: frozenset[str] = SKIPPED

    def __init__(self, root: Path, bin_: Path) -> None:
        root = root.expanduser()
        if not root.is_absolute() or not root.is_dir():
            raise NotFound("This folder does not exist.", hint=str(root))
        self.root = root.resolve()
        if self.root == Path(self.root.anchor) or self.root == Path.home().resolve():
            raise StudioError("This folder is too big.", hint="Choose a folder inside it.")
        self._bin = bin_
        self._policy = PathPolicy([self.root])
        self.before_change: Callable[[list[str]], None] = lambda _: None  # by an agent

    # --- names -----------------------------------------------------------------------------

    def at(self, name: str) -> Path:
        """The place of ``name``, which is relative, with ``/`` between its parts."""
        parts = name.split("/")
        if not parts[-1].strip():
            raise PathNotAllowed("The file needs a name.", hint=AS_IN)
        if Path(name).is_absolute() or any(not p.strip() or p.startswith(".") for p in parts):
            raise PathNotAllowed("This path is not inside the open folder.", hint=AS_IN)
        if _BAD_NAME.search(name) or any(p.endswith((" ", ".")) for p in parts):
            raise PathNotAllowed(
                'A name cannot hold < > : " | ? * or end with a dot or a space.', hint=AS_IN
            )
        return self._policy.resolve(name, base=self.root)

    def name_of(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()

    def _walk(self) -> Iterator[tuple[Path, os.stat_result, bool]]:
        """Folders first, by name. Links are not followed."""
        count = 0
        waiting = [self.root]
        while waiting:
            try:
                entries = sorted(
                    (e for e in os.scandir(waiting.pop()) if not e.is_symlink()),
                    key=lambda e: (e.is_file(), e.name.casefold()),
                )
            except OSError:
                continue
            for entry in entries:
                if entry.name.startswith("."):
                    continue
                is_folder = entry.is_dir()
                if is_folder and entry.name in self.skipped:
                    continue
                count += 1
                if count > MAX_ENTRIES:
                    return
                try:
                    info = entry.stat()
                except OSError:  # gone since a moment ago
                    continue
                yield Path(entry.path), info, is_folder
                if is_folder:
                    waiting.append(Path(entry.path))

    def tree(self) -> list[dict[str, Any]]:
        return [
            {"path": self.name_of(path), "folder": is_folder, "size": 0 if is_folder else s.st_size}
            for path, s, is_folder in self._walk()
        ]

    def _tell(self, *names: str) -> None:
        """Say which files will change. A folder stands for everything in it."""
        if not by_agent.get():
            return
        inside = [
            self.name_of(p) for n in names if self.at(n).is_dir()
            for p in self.at(n).rglob("*") if p.is_file()
        ]  # fmt: skip
        self.before_change([*(n for n in names if not self.at(n).is_dir()), *inside])

    # --- files -----------------------------------------------------------------------------

    def read(self, name: str) -> TextFile:
        path = self.at(name)
        if not path.is_file():
            raise NotFound(f"There is no file {name}.")
        info = path.stat()
        if info.st_size > MAX_FILE_BYTES:
            raise StudioError("This file is too big to open here.")
        data = path.read_bytes()
        wide = data.startswith((b"\xff\xfe", b"\xfe\xff"))  # UTF-16, where every letter has a zero
        if b"\0" in data and not wide:
            raise StudioError("This is not a text file.")
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            # Guessing would change letters when the file is saved again.
            raise StudioError("This text is not stored as UTF-8.", hint=TO_UTF_8) from exc
        return TextFile(name, text, info.st_mtime)

    def write(self, name: str, text: str, seen: float | None) -> TextFile:
        """``seen`` is ``changed`` of the version that was edited, or None for a new file."""
        path = self.at(name)
        mode = 0o644
        if len(text.encode("utf-8")) > MAX_FILE_BYTES:
            raise StudioError("This text is too long for one file.")
        if path.exists():
            if not path.is_file():
                raise StudioError(f"{name} is a folder.")
            if seen is None:
                raise StudioError(f"{name} exists already.", code="FILE_EXISTS")
            if abs(path.stat().st_mtime - seen) > 1e-4:
                raise StudioError(f"{name} was changed by another program.", code="FILE_CHANGED",
                                  hint="Open it again to see the new version.")  # fmt: skip
            mode = path.stat().st_mode & 0o777
            if b"\r\n" in path.read_bytes()[:65536]:  # editors in a page only know \n
                text = text.replace("\r\n", "\n").replace("\n", "\r\n")
        elif seen is not None:
            raise NotFound(f"{name} is gone.", hint="Save it as a new file.")
        self._tell(name)
        atomic_write_bytes(path, text.encode("utf-8"), overwrite=True)
        path.chmod(mode)
        return self.read(name)

    def add_bytes(self, name: str, data: bytes) -> bool:
        """A picture, font or model beside the texts. False when exactly this file is there."""
        path = self.at(name)
        if path.exists():
            if path.is_file() and path.stat().st_size == len(data) and path.read_bytes() == data:
                return False
            raise StudioError(f"{name} exists already.", code="FILE_EXISTS")
        self._tell(name)
        atomic_write_bytes(path, data)
        return True

    def make_folder(self, name: str) -> None:
        self.at(name).mkdir(parents=True, exist_ok=True)

    def move(self, old: str, new: str) -> None:
        source, target = self.at(old), self.at(new)
        if not source.exists():
            raise NotFound(f"There is no file {old}.")
        # The same file under another spelling: only the case changes.
        if target.exists() and not target.samefile(source):
            raise StudioError(f"{new} exists already.", code="FILE_EXISTS")
        gone = (
            [self.name_of(p) for p in source.rglob("*") if p.is_file()] if source.is_dir() else []
        )
        self._tell(old, new, *(new + n[len(old) :] for n in gone))
        target.parent.mkdir(parents=True, exist_ok=True)
        source.rename(target)

    def _in_bin(self, name: str) -> Path:
        return self._bin / new_ulid() / name

    def throw_away(self, name: str) -> str:
        """Move a file or folder to the bin and say where it is now."""
        path = self.at(name)
        if not path.exists():
            raise NotFound(f"There is no file {name}.")
        self._tell(name)
        target = self._in_bin(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(path, target)
        return str(target)

    def search(self, words: str) -> list[dict[str, Any]]:
        wanted = words.casefold().strip()
        found: list[dict[str, Any]] = []
        if not wanted:
            return found
        for path, info, is_folder in self._walk():
            if is_folder:
                continue
            name = self.name_of(path)
            if wanted in name.casefold():
                found.append({"path": name, "line": 0, "text": ""})
            if info.st_size <= MAX_FILE_BYTES:
                found += self._lines(path, name, wanted)
            if len(found) >= MAX_FOUND:
                break
        return found[:MAX_FOUND]

    @staticmethod
    def _lines(path: Path, name: str, wanted: str) -> list[dict[str, Any]]:
        try:
            data = path.read_bytes()
        except OSError:
            return []
        if b"\0" in data[:4096]:
            return []
        return [
            {"path": name, "line": number, "text": line.strip()[:200]}
            for number, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1)
            if wanted in line.casefold()
        ][:20]


def places(path: Path | None) -> dict[str, Any]:
    """The folders inside ``path``, for a window that chooses one. None: where to begin."""
    if path is None:
        starts = [Path.home() / n for n in ("", "Documents", "Documentos", "Desktop", "Projects")]
        if sys.platform == "win32":
            starts += [Path(f"{letter}:\\") for letter in string.ascii_uppercase]
        return {"path": None, "parent": None,
                "folders": [{"name": str(p), "path": str(p)} for p in starts if os.path.isdir(p)]}  # fmt: skip
    path = path.expanduser()
    if not path.is_absolute() or not path.is_dir():
        raise NotFound("This folder does not exist.", hint=str(path))
    try:
        inside = sorted(
            (e for e in os.scandir(path) if not e.name.startswith(".") and os.path.isdir(e.path)),
            key=lambda e: e.name.casefold(),
        )
    except OSError as exc:
        raise StudioError("This folder cannot be opened.", hint=str(path)) from exc
    return {
        "path": str(path), "parent": None if path == path.parent else str(path.parent),
        "folders": [{"name": e.name, "path": e.path} for e in inside[:1000]],
    }  # fmt: skip


def remove_folder(folder: Path) -> None:
    """Remove a folder of the app itself, never one of the user. This can wait, so call it in a
    thread: the program that has a file open may be this one, which closes it on the event loop.
    What cannot go is logged."""
    try:
        patiently(lambda: shutil.rmtree(folder))
    except FileNotFoundError:
        pass
    except OSError as exc:
        log.warning("%s could not be removed: %s", folder, exc)
