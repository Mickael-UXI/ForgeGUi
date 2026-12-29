"""An Obsidian vault: its notes, their links, and changes that Obsidian shows at once.

A vault is a folder of Markdown files, and Obsidian watches it, so nothing has to be installed and
Obsidian may be open or closed. Deleted notes go to ``.trash`` in the vault, where Obsidian itself
puts them when it is set that way.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote

from forge_studio.errors import ForgeError, StudioError
from forge_studio.logging_setup import get_logger
from forge_studio.studio.folders import MAX_FILE_BYTES, Folder

log = get_logger("studio.vault")
NOTE = ".md"
MAX_NODES = 1_500
_FRONT = re.compile(r"\A---\r?\n(.*?)\r?\n---\s*(?:\r?\n|\Z)", re.S)
_CODE = re.compile(r"```.*?(?:```|\Z)|`[^`\n]*`", re.S)
_WIKI = re.compile(r"!?\[\[([^\]\[|#^]*)(?:[#^][^\]|]*)?(?:\|[^\]]*)?\]\]")
_LINK = re.compile(r"\]\(<?([^)>\s]+?\.md)(?:#[^)>\s]*)?>?\)")
_TAG = re.compile(r"(?<![\w/#&])#([\w/-]*[^\W\d][\w/-]*)")
_MOMENT = re.compile(r"\[([^\]]*)\]|YYYY|YY|MMMM|MMM|MM|M|DDDD|DD|D|dddd|ddd|HH|mm|ss|.", re.S)


def obsidian_file() -> Path:
    """Where Obsidian keeps the list of the vaults it knows."""
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home())) / "obsidian" / "obsidian.json"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/obsidian/obsidian.json"
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return config / "obsidian" / "obsidian.json"


def known_vaults() -> list[dict[str, str]]:
    """The vaults of this computer's Obsidian, last used first."""
    try:
        listed = json.loads(obsidian_file().read_text(encoding="utf-8")).get("vaults", {})
        vaults = sorted(listed.values(), key=lambda v: v.get("ts", 0), reverse=True)
        paths = [Path(v["path"]) for v in vaults]
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return []
    return [{"name": p.name, "path": str(p)} for p in paths if p.is_dir()]


def _words(text: str) -> str:
    """The text with its code left blank, because # and [[ mean something else there."""
    return _CODE.sub(lambda m: " " * len(m[0]), text)


def tags_of(text: str) -> list[str]:
    tags = []
    front = _FRONT.match(text)
    if front:
        found = re.search(r"^tags?:[ \t]*(.*(?:\r?\n[ \t]*-[^\n]*)*)", front[1], re.M)
        if found:
            tags = re.findall(r"[\w/-]+", re.sub(r"(?m)^[ \t]*-", " ", found[1]))
        text = text[front.end() :]
    tags += _TAG.findall(_words(text))
    return list(dict.fromkeys(tags))


def _links_in(text: str) -> list[re.Match[str]]:
    words = _words(text)
    return sorted([*_WIKI.finditer(words), *_LINK.finditer(words)], key=lambda m: m.start())


def _targets(text: str) -> list[str]:
    return [m[1].strip() if m.re is _WIKI else unquote(m[1]) for m in _links_in(text)]


def _date(format_: str, now: datetime) -> str:
    """The parts of Moment's format that name a daily note."""
    known = {"YYYY": "%Y", "YY": "%y", "MMMM": "%B", "MMM": "%b", "MM": "%m", "DD": "%d",
             "DDDD": "%j", "dddd": "%A", "ddd": "%a", "HH": "%H", "mm": "%M", "ss": "%S"}  # fmt: skip

    def put(match: re.Match[str]) -> str:
        part = match[0]
        if match[1] is not None:
            return match[1]
        if part in ("M", "D"):
            return str(now.month if part == "M" else now.day)
        return now.strftime(known[part]) if part in known else part

    return _MOMENT.sub(put, format_)


class Vault(Folder):
    skipped = frozenset[str]()

    def __init__(self, root: Path) -> None:
        super().__init__(root, root / ".trash")

    @property
    def name(self) -> str:
        return self.root.name

    def _in_bin(self, name: str) -> Path:
        target = self._bin / name
        number = 1
        while target.exists():
            number += 1
            target = (self._bin / name).with_stem(f"{Path(name).stem} {number}")
        return target

    def notes(self) -> dict[str, str]:
        """Every note and its text."""
        found = {}
        for path, info, is_folder in self._walk():
            if is_folder or path.suffix.lower() != NOTE or info.st_size > MAX_FILE_BYTES:
                continue
            try:
                found[self.name_of(path)] = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
        return found

    # --- links -----------------------------------------------------------------------------

    @staticmethod
    def _finder(names: list[str]) -> Any:
        """How Obsidian finds a link: the whole path, or the last part when that is enough."""
        whole = {name.casefold().removesuffix(NOTE): name for name in names}
        by_end: dict[str, list[str]] = defaultdict(list)
        for name in names:
            by_end[Path(name).stem.casefold()].append(name)

        def find(target: str, source: str) -> str | None:
            key = target.casefold().removesuffix(NOTE).strip("/")
            if not key:
                return source
            beside = Path(source).parent.as_posix().casefold()
            for guess in (os.path.normpath(f"{beside}/{key}").replace("\\", "/"), key):
                if guess in whole:
                    return whole[guess]
            same = [n for n in by_end.get(key.rsplit("/", 1)[-1], [])
                    if n.casefold().removesuffix(NOTE).endswith(key)]  # fmt: skip
            return min(same, key=len) if same else None

        return find

    def graph(self) -> dict[str, Any]:
        notes = self.notes()
        shown = list(notes)[:MAX_NODES]
        find = self._finder(shown)
        links = set()
        for name in shown:
            for target in _targets(notes[name]):
                other = find(target, name)
                if other is not None and other != name:
                    links.add((name, other))
        return {
            "notes": [
                {"path": name, "title": Path(name).stem, "folder": name.split("/")[0] if "/" in name
                 else "", "tags": tags_of(notes[name])[:12]}
                for name in shown
            ],
            "links": sorted(links),
            "all": len(notes),
        }  # fmt: skip

    def note(self, name: str) -> dict[str, Any]:
        """One note with what links to it."""
        file = self.read(name)
        notes = self.notes()
        find = self._finder(list(notes))
        back = sorted(
            other for other, text in notes.items()
            if other != name and any(find(t, other) == name for t in _targets(text))
        )  # fmt: skip
        out = {find(t, name) for t in _targets(file.text)} - {None, name}
        return {**file.shown(), "tags": tags_of(file.text), "back": back, "out": sorted(out),
                "open": self.address(name)}  # fmt: skip

    def address(self, name: str) -> str:
        """Opens the note in Obsidian."""
        return f"obsidian://open?path={quote(str(self.at(name)), safe='')}"

    # --- changes ---------------------------------------------------------------------------

    def add(self, name: str, text: str) -> str:
        """A new note. A name that is taken gets a number."""
        name = name.removesuffix(NOTE)
        free, number = name, 1
        while self.at(free + NOTE).exists():
            number += 1
            free = f"{name} {number}"
        self.write(free + NOTE, text, None)
        return free + NOTE

    def append(self, name: str, text: str) -> None:
        old = self.read(name)
        joined = old.text + ("" if old.text.endswith("\n") or not old.text else "\n") + text
        self.write(name, joined.rstrip("\n") + "\n", old.changed)

    def rename(self, old: str, new: str) -> int:
        """Move a note and mend the links to it. Says how many notes were mended."""
        if not new.endswith(NOTE):
            raise StudioError("The name of a note ends with .md.")
        notes = self.notes()
        find = self._finder(list(notes))
        self.move(old, new)
        stems = [Path(n).stem.casefold() for n in notes if n != old]
        short = Path(new).stem
        target = short if short.casefold() not in stems else new.removesuffix(NOTE)
        mended = 0
        for name, text in notes.items():
            at = new if name == old else name
            beside = Path(at).parent.as_posix()
            pieces, end = [], 0
            for match in _links_in(text):
                wiki = match.re is _WIKI
                said = match[1] if wiki else unquote(match[1])
                if not said.strip() or find(said, name) != old:
                    continue
                fresh = target if wiki else quote(os.path.relpath(new, beside).replace("\\", "/"))
                pieces += [text[end : match.start(1)], fresh]
                end = match.end(1)
            if not pieces:
                continue
            try:
                self.write(at, "".join(pieces) + text[end:], self.read(at).changed)
                mended += 1
            except (ForgeError, OSError) as exc:  # one strange note must not keep the others back
                log.warning("the links in %s stay as they are: %s", at, exc)
        return mended

    def today(self) -> str:
        """The daily note, made when it does not exist yet, as Obsidian's own setting says."""
        folder, format_ = "", "YYYY-MM-DD"
        try:
            said = json.loads((self.root / ".obsidian/daily-notes.json").read_text("utf-8"))
            folder, format_ = said.get("folder") or "", said.get("format") or format_
        except (OSError, ValueError, AttributeError):
            pass
        name = "/".join(p for p in (folder.strip("/"), _date(format_, datetime.now())) if p) + NOTE
        if not self.at(name).exists():
            self.write(name, "", None)
        return name
