"""Private files of the gateway (``FORGE_HOME/gateway``), readable by the owner only."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from forge_studio.errors import GatewayError


def gateway_dir(home: Path) -> Path:
    path = home / "gateway"
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name == "posix":
        path.chmod(0o700)
    return path


def write_private_json(path: Path, data: dict[str, Any]) -> None:
    """Replace ``path`` atomically. The new file is private from the moment it exists."""
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")  # created with 0600
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def read_private_json(path: Path) -> dict[str, Any] | None:
    """The content, or None when the file does not exist. A damaged file is an error, not empty."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        raise GatewayError(
            f"Cannot read {path}: {exc}", hint="Repair the file, or move it away to start fresh."
        ) from exc
    if not isinstance(data, dict):
        raise GatewayError(f"{path} does not hold a JSON object.")
    return data
