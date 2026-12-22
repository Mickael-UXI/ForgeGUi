"""How other ``forge`` commands find and stop the running gateway.

Files instead of a control endpoint: nothing extra listens, and the file permissions already say
who may stop it. The running gateway touches its state file; when it stops doing that, it is gone.
"""

from __future__ import annotations

import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from forge_studio.errors import GatewayError
from forge_studio.gateway.files import gateway_dir, read_private_json, write_private_json
from forge_studio.patience import patiently

STALE_AFTER_S = 10.0


@dataclass(frozen=True)
class RunInfo:
    run_id: str
    pid: int
    started_at: str
    url: str
    public_url: str | None
    tunnel: str | None
    exposed: bool
    profile: str
    oauth: bool = False


class RunState:
    def __init__(self, home: Path) -> None:
        self._state = gateway_dir(home) / "running.json"
        self._stop = self._state.with_name("stop.json")

    def current(self) -> RunInfo | None:
        """The gateway that runs right now for this FORGE_HOME."""
        try:
            alive = time.time() - self._state.stat().st_mtime < STALE_AFTER_S
        except FileNotFoundError:
            return None
        data = read_private_json(self._state) if alive else None
        return RunInfo(**data) if data else None

    def publish(self, info: RunInfo) -> None:
        patiently(lambda: self._stop.unlink(missing_ok=True))
        write_private_json(self._state, asdict(info))

    def beat(self) -> None:
        os.utime(self._state)

    def clear(self) -> None:
        patiently(lambda: self._state.unlink(missing_ok=True))
        patiently(lambda: self._stop.unlink(missing_ok=True))

    def stop_requested(self, run_id: str) -> bool:
        if not self._stop.exists():
            return False
        request: dict[str, Any] = read_private_json(self._stop) or {}
        return request.get("run_id") == run_id

    def request_stop(self, info: RunInfo, timeout_s: float = 30.0) -> None:
        """Ask it to stop and wait until it has cleaned up."""
        write_private_json(self._stop, {"run_id": info.run_id})
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            running = self.current()
            if running is None or running.run_id != info.run_id:
                patiently(lambda: self._stop.unlink(missing_ok=True))
                return
            time.sleep(0.1)
        raise GatewayError(
            "The gateway did not stop in time.",
            hint=f"It runs as process {info.pid}; stop that process.",
        )
