"""Safe edits of files that belong to the user (configs of other programs, ``forge.toml``).

One rule for everything that rewrites such a file: the old bytes are copied to a timestamped
backup first, the new content is written atomically, and the caller learns the backup path so it
can print it and ``disconnect``/restore can use it.
"""

from __future__ import annotations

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


def write_text_with_backup(path: Path, text: str, now: datetime | None = None) -> Path | None:
    """Back up ``path`` if it exists, then replace it atomically. Returns the backup (or None)."""
    backup: Path | None = None
    if path.exists():
        backup = backup_path(path, now)
        backup.write_bytes(path.read_bytes())
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, text, overwrite=True)  # the caller confirmed; the backup exists
    return backup


def list_backups(path: Path) -> list[Path]:
    """Backups of ``path`` made by this module, oldest first."""
    return sorted(path.parent.glob(f"{path.name}.bak-*"), key=lambda p: p.name)
