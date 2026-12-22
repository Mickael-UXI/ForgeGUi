"""Central path security: every file path from a client passes through :class:`PathPolicy`.

Threats handled: ``..`` traversal, symlink escapes, UNC / Windows device paths, NTFS alternate
data streams, NUL bytes, absurd lengths, Windows reserved names, and accidental overwrite.

Residual risk (documented in docs/security.md): a check-then-use race (TOCTOU) if another
local process swaps a directory for a symlink between validation and use. Forge only writes
inside directories it owns, so this needs an attacker who already has local write access.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import unicodedata
from collections.abc import Iterable
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

from forge_studio.errors import FileExists, PathNotAllowed
from forge_studio.patience import patiently

MAX_PATH_CHARS = 4096
_RESERVED_WINDOWS = {
    "con", "prn", "aux", "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}  # fmt: skip
_SAFE_CHARS = re.compile(r"[^A-Za-z0-9._-]+")
_VERSION_SUFFIX = re.compile(r"^(?P<base>.*)_v(?P<num>\d{3,})$")


def _plain_letters(name: str) -> str:
    """'Órbita' becomes 'Orbita', so that a name keeps its letters when only its accents go."""
    parts = unicodedata.normalize("NFKD", name)
    return "".join(c for c in parts if not unicodedata.combining(c))


def sanitize_filename(name: str, *, max_len: int = 100, fallback: str = "unnamed") -> str:
    """Return a filesystem-safe file name (no separators, no reserved names, no leading dots)."""
    cleaned = _SAFE_CHARS.sub("_", _plain_letters(name).strip()).strip("._-")
    cleaned = re.sub(r"_{2,}", "_", cleaned)[:max_len].strip("._-")
    if not cleaned:
        return fallback
    if cleaned.split(".")[0].lower() in _RESERVED_WINDOWS:
        cleaned = f"_{cleaned}"
    return cleaned


def slugify(name: str, *, max_len: int = 60) -> str:
    """Lowercase ``a-z0-9-`` slug used for project directory names."""
    slug = re.sub(r"[^a-z0-9]+", "-", _plain_letters(name).lower()).strip("-")[:max_len].strip("-")
    return slug or "project"


def _reject_dangerous_syntax(raw: str) -> None:
    if not raw or not raw.strip():
        raise PathNotAllowed("Empty path.")
    if len(raw) > MAX_PATH_CHARS:
        raise PathNotAllowed(f"Path longer than {MAX_PATH_CHARS} characters.")
    if "\x00" in raw:
        raise PathNotAllowed("Path contains a NUL byte.")
    if raw.startswith(("\\\\", "//")):
        raise PathNotAllowed(
            "UNC and device paths are not allowed.", details={"reason": "unc_or_device"}
        )
    parts = re.split(r"[\\/]", raw)
    if ".." in parts:
        raise PathNotAllowed(
            "Parent-directory references ('..') are not allowed.",
            details={"reason": "traversal"},
        )
    if raw.startswith("~"):
        raise PathNotAllowed("Home-relative paths ('~') are not allowed; use an absolute path.")
    # Alternate data streams / drive-relative syntax: a colon is only legal as 'C:' at index 1.
    if ":" in raw[2:] or (len(raw) > 1 and raw[1] == ":" and not raw[0].isalpha()):
        raise PathNotAllowed(
            "Colons are only allowed in a drive prefix.", details={"reason": "colon"}
        )
    if (
        len(raw) > 1
        and raw[1] == ":"
        and os.name != "nt"
        and PureWindowsPath(raw).drive
        and not PurePosixPath(raw).is_absolute()
    ):
        raise PathNotAllowed("Windows drive paths are not valid on this platform.")


class PathPolicy:
    """Allow-list of root directories; resolves and validates every path against them."""

    def __init__(self, roots: Iterable[Path]) -> None:
        self._roots: list[Path] = []
        for root in roots:
            self.add_root(root)

    @property
    def roots(self) -> tuple[Path, ...]:
        return tuple(self._roots)

    def add_root(self, root: Path) -> None:
        resolved = root.expanduser().resolve()
        if resolved not in self._roots:
            self._roots.append(resolved)

    def is_inside(self, resolved: Path, root: Path | None = None) -> bool:
        candidates = [root.resolve()] if root is not None else self._roots
        return any(resolved == r or resolved.is_relative_to(r) for r in candidates)

    def resolve(
        self,
        path: str | Path,
        *,
        base: Path | None = None,
        must_exist: bool = False,
        within: Path | None = None,
    ) -> Path:
        """Validate ``path`` and return its fully resolved absolute form.

        ``base`` anchors relative paths. ``within`` narrows the check to one root (for example
        the active project directory) on top of the global allow-list.
        """
        raw = str(path)
        _reject_dangerous_syntax(raw)
        candidate = Path(raw)
        if not candidate.is_absolute():
            if base is None:
                raise PathNotAllowed(
                    "Relative paths are not accepted here; pass an absolute path.",
                    details={"path": raw},
                )
            candidate = base / candidate
        resolved = candidate.resolve()  # follows symlinks of existing prefixes
        if not self.is_inside(resolved):
            raise PathNotAllowed(
                "Path is outside the allowed directories.",
                details={"path": raw, "allowed_roots": [str(r) for r in self._roots]},
            )
        if within is not None and not self.is_inside(resolved, within):
            raise PathNotAllowed(
                "Path is outside the active project directory.",
                details={"path": raw, "project_root": str(within)},
            )
        if must_exist and not resolved.exists():
            raise PathNotAllowed("Path does not exist.", details={"path": str(resolved)})
        return resolved


def versioned_path(path: Path) -> Path:
    """Return ``path`` if free, else the first free ``name_v002.ext``, ``name_v003.ext`` ..."""
    if not path.exists():
        return path
    match = _VERSION_SUFFIX.match(path.stem)
    base = match.group("base") if match else path.stem
    start = int(match.group("num")) + 1 if match else 2
    n = start
    while True:
        candidate = path.with_name(f"{base}_v{n:03d}{path.suffix}")
        if not candidate.exists():
            return candidate
        n += 1


def _atomic_write(path: Path, data: bytes, *, overwrite: bool) -> None:
    if path.exists() and not overwrite:
        raise FileExists(f"File already exists: {path.name}", details={"path": str(path)})
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        patiently(lambda: os.replace(tmp_name, path))
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def atomic_write_bytes(path: Path, data: bytes, *, overwrite: bool = False) -> None:
    """Write via temp file + rename so readers never see a half-written file."""
    _atomic_write(path, data, overwrite=overwrite)


def atomic_write_text(path: Path, text: str, *, overwrite: bool = False) -> None:
    _atomic_write(path, text.encode("utf-8"), overwrite=overwrite)


def atomic_write_json(path: Path, payload: Any, *, overwrite: bool = False) -> None:
    _atomic_write(
        path, (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode(), overwrite=overwrite
    )


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(chunk):
            digest.update(block)
    return digest.hexdigest()
