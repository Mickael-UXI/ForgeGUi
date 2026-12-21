"""The audit log: one JSON line for each tool call and each refused request.

It never holds arguments, results or tokens. Text that a caller controls is cut and written as
JSON, so nobody can forge a line.
"""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from forge_studio.gateway.files import gateway_dir
from forge_studio.logging_setup import get_logger
from forge_studio.projects.store import now_iso
from forge_studio.tools.registry import ToolCallEvent

log = get_logger("gateway.audit")
MAX_TEXT = 200
KEEP_OLD_FILES = 3


class AuditLog:
    def __init__(self, home: Path, max_bytes: int = 5_000_000) -> None:
        self.path = gateway_dir(home) / "audit.jsonl"
        self._max_bytes = max_bytes
        self._lock = threading.Lock()

    def tool_call(self, event: ToolCallEvent) -> None:
        self.write(
            "tool_call",
            client=event.client,
            tool=event.tool,
            outcome=event.outcome,
            duration_ms=event.duration_ms,
            correlation_id=event.correlation_id,
        )

    def write(self, event: str, **fields: Any) -> None:
        entry: dict[str, Any] = {"time": now_iso(), "event": event}
        entry |= {k: v[:MAX_TEXT] if isinstance(v, str) else v for k, v in fields.items()}
        line = json.dumps(entry, ensure_ascii=True) + "\n"
        try:
            with self._lock:
                self._rotate_if_needed(len(line))
                fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
                with os.fdopen(fd, "a", encoding="ascii") as handle:
                    handle.write(line)
        except OSError:  # the call already happened; say loudly that it is missing here
            log.exception("could not write to the audit log %s", self.path)

    def _rotate_if_needed(self, more: int) -> None:
        if not self.path.exists() or self.path.stat().st_size + more <= self._max_bytes:
            return
        for number in range(KEEP_OLD_FILES, 0, -1):
            newer = self._old(number - 1) if number > 1 else self.path
            if newer.exists():
                os.replace(newer, self._old(number))

    def _old(self, number: int) -> Path:
        return self.path.with_name(f"{self.path.name}.{number}")

    def newest_first(self) -> Iterator[dict[str, Any]]:
        for path in (self.path, *(self._old(n) for n in range(1, KEEP_OLD_FILES + 1))):
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except FileNotFoundError:
                continue
            for line in reversed(lines):
                try:
                    entry = json.loads(line)
                except ValueError:  # a line cut off by a crash
                    continue
                if isinstance(entry, dict):
                    yield entry

    def last_calls(self) -> dict[str, dict[str, Any]]:
        """Client -> its newest tool call."""
        found: dict[str, dict[str, Any]] = {}
        for entry in self.newest_first():
            if entry.get("event") == "tool_call":
                found.setdefault(str(entry.get("client")), entry)
        return found
