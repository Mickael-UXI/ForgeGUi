"""Safe edits of files that belong to the user (configs of other programs, ``forge.toml``).

One rule for everything that rewrites such a file: the old bytes are copied to a timestamped
backup first, the new content is written atomically, and the caller learns the backup path so it
can print it and ``disconnect``/restore can use it.
"""

from __future__ import annotations

import os
import shutil
import stat
from datetime import UTC, datetime
from pathlib import Path

from forge_studio.security.paths import atomic_write_text


def backup_path(path: Path, now: datetime | None = None) -> Path:
    """A fresh ``<name>.bak-<UTC timestamp>`` path next to ``path`` (never an existing file)."""
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    candidate = path.with_name(f"{path.name}.bak-{stamp}")
    counter = 1
    while candidate.exists():
        counter += 1
        candidate = path.with_name(f"{path.name}.bak-{stamp}-{counter}")
    return candidate


def make_backup(path: Path, now: datetime | None = None) -> Path:
    """Copy ``path`` next to itself. The copy is never more readable than the original."""
    backup = backup_path(path, now)
    fd = os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(path.read_bytes())
    shutil.copymode(path, backup)
    return backup


def write_text_with_backup(path: Path, text: str, now: datetime | None = None) -> Path | None:
    """Back up ``path`` if it exists, then replace it atomically. Returns the backup (or None).

    A symlink (dotfile managers use them) stays a symlink: the file behind it is replaced. The
    permissions of the old file are kept, because these files can hold other programs' tokens.
    """
    path = path.resolve()
    backup: Path | None = None
    mode: int | None = None
    if path.exists():
        backup = make_backup(path, now)
        mode = stat.S_IMODE(path.stat().st_mode)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, text, overwrite=True)  # the caller confirmed; the backup exists
    if mode is not None:
        path.chmod(mode)
    return backup


def list_backups(path: Path) -> list[Path]:
    """Backups of ``path`` made by this module, oldest first."""
    path = path.resolve()
    return sorted(path.parent.glob(f"{path.name}.bak-*"), key=lambda p: p.name)
