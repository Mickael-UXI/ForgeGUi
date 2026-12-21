"""What Forge connected and when it last answered: ``<FORGE_HOME>/clients.json``.

Only a notebook for `forge clients` and `forge doctor`. The truth is always in the client's own file.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from forge_studio.clients.base import Plan
from forge_studio.clients.handshake import Handshake
from forge_studio.security.paths import atomic_write_json

FILENAME = "clients.json"


def load(home: Path) -> dict[str, dict[str, Any]]:
    try:
        data = json.loads((home / FILENAME).read_text(encoding="utf-8"))
        records = data["clients"]
        return {str(k): v for k, v in records.items() if isinstance(v, dict)}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def _save(home: Path, records: dict[str, dict[str, Any]]) -> None:
    home.mkdir(parents=True, exist_ok=True)
    atomic_write_json(home / FILENAME, {"schema": 1, "clients": records}, overwrite=True)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def connected(home: Path, plan: Plan, backup: Path | None) -> None:
    records = load(home)
    old = records.get(str(plan.path), {})
    records[str(plan.path)] = {
        **old,
        "client": plan.client,
        "scope": plan.scope,
        "connected_at": old.get("connected_at") or _now(),
        "backup": str(backup) if backup else old.get("backup"),
    }
    _save(home, records)


def verified(home: Path, path: Path, result: Handshake) -> None:
    """Note a check of a connection that Forge knows about; others are not recorded."""
    records = load(home)
    if str(path) in records:
        records[str(path)]["last_check"] = {"at": _now(), "ok": result.ok, "tools": result.tools}
        _save(home, records)


def forget(home: Path, path: Path) -> None:
    records = load(home)
    if records.pop(str(path), None) is not None:
        _save(home, records)
