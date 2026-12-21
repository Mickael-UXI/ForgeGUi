"""The check behind `forge connect`: a real server, and every way it can fail."""

from __future__ import annotations

import sys
from pathlib import Path

from forge_studio.clients import server_spec
from forge_studio.clients.handshake import handshake


async def test_our_own_server_answers(tmp_path: Path) -> None:
    result = await handshake(server_spec({"FORGE_HOME": str(tmp_path / "home")}).entry())
    assert result.ok, result.error
    assert result.tools >= 52
    assert result.server.startswith("forge-studio")


async def test_failures_are_explained() -> None:
    missing = await handshake({"command": "/no/such/program"})
    assert not missing.ok
    assert str(missing.error).startswith("cannot start /no/such/program: ")
    crash = await handshake({"command": sys.executable, "args": ["-c", "raise SystemExit('boom')"]})
    assert "boom" in str(crash.error)
    leak = await handshake(
        {"command": sys.executable, "args": ["-c", "raise SystemExit('token=abcdef123456')"]}
    )
    assert "abcdef123456" not in str(leak.error)
    silent = await handshake(
        {"command": sys.executable, "args": ["-c", "import time; time.sleep(30)"]}, timeout_s=0.5
    )
    assert silent.error == "no answer in time"
    assert (await handshake({"url": "http://x"})).error == "the entry has no command to start"
