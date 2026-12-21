"""The parts of the gateway on their own: tokens, limits, audit log, state, addresses."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import pytest

from forge_studio.errors import (
    GatewayClientExists,
    GatewayClientNotFound,
    GatewayError,
    ValidationFailed,
)
from forge_studio.gateway.audit import MAX_TEXT, AuditLog
from forge_studio.gateway.ratelimit import RateLimiter
from forge_studio.gateway.server import Exposure, check_public_url
from forge_studio.gateway.state import STALE_AFTER_S, RunInfo, RunState
from forge_studio.gateway.tokens import TokenStore
from forge_studio.gateway.tunnels import TUNNELS

posix = pytest.mark.skipif(sys.platform == "win32", reason="POSIX file permissions")


def test_a_token_is_random_and_only_its_digest_is_stored(forge_home: Path) -> None:
    store = TokenStore(forge_home)
    first, second = store.add("one"), store.add("two")
    assert first != second and len(first) >= 43  # 256 bits in base64
    stored = store.path.read_text(encoding="utf-8")
    assert first not in stored and first.removeprefix("fgw_") not in stored
    found = store.verify(first)
    assert found is not None and found.label == "one"
    for wrong in ("", "fgw_", first[:-1], first + "x", first.upper(), "\udcff"):
        assert store.verify(wrong) is None


@posix
def test_the_files_are_readable_by_the_owner_only(forge_home: Path) -> None:
    store, audit = TokenStore(forge_home), AuditLog(forge_home)
    store.add("one")
    audit.write("started")
    assert store.path.stat().st_mode & 0o777 == 0o600
    assert audit.path.stat().st_mode & 0o777 == 0o600
    assert store.path.parent.stat().st_mode & 0o777 == 0o700


def test_changes_by_another_process_count_at_once(forge_home: Path) -> None:
    serving, command = TokenStore(forge_home), TokenStore(forge_home)
    old = command.add("one")
    assert serving.verify(old) is not None
    new = command.rotate("one")
    assert serving.verify(old) is None and serving.verify(new) is not None
    command.remove("one")
    assert serving.verify(new) is None


def test_client_names_are_checked(forge_home: Path) -> None:
    store = TokenStore(forge_home)
    store.add("one")
    with pytest.raises(GatewayClientExists):
        store.add("one")
    for bad in ("", "Two", "a b", "../x", "x" * 41, "a\n"):
        with pytest.raises(ValidationFailed):
            store.add(bad)
    for change in (store.rotate, store.remove):
        with pytest.raises(GatewayClientNotFound):
            change("nobody")


def test_a_damaged_token_file_lets_nobody_in(forge_home: Path) -> None:
    store = TokenStore(forge_home)
    store.path.write_text("{", encoding="utf-8")
    with pytest.raises(GatewayError):
        store.verify("anything")


def test_the_rate_limiter_refills_and_keeps_callers_apart() -> None:
    now = [0.0]
    limiter = RateLimiter(60, 2, clock=lambda: now[0])
    assert [limiter.take("a") for _ in range(3)] == [0, 0, 1]
    assert limiter.take("b") == 0
    now[0] = 1.0
    assert [limiter.take("a") for _ in range(2)] == [0, 1]


def test_the_rate_limiter_has_bounded_memory() -> None:
    limiter = RateLimiter(60, 2, max_keys=10)
    for number in range(1000):
        limiter.take(str(number))
    assert len(limiter._buckets) == 10


def test_the_audit_log_cannot_be_forged_and_rotates(forge_home: Path) -> None:
    audit = AuditLog(forge_home, max_bytes=2000)
    audit.write("refused", address='x"\n{"event": "tool_call"}', reason="y" * 5000)
    (line,) = audit.path.read_text(encoding="utf-8").splitlines()
    entry = json.loads(line)
    assert entry["event"] == "refused" and len(entry["reason"]) == MAX_TEXT
    for number in range(100):
        audit.write("tool_call", client="one", tool=f"tool{number}")
    files = sorted(p.name for p in audit.path.parent.glob("audit.jsonl*"))
    assert files == ["audit.jsonl", "audit.jsonl.1", "audit.jsonl.2", "audit.jsonl.3"]
    assert all((audit.path.parent / name).stat().st_size <= 2000 for name in files)
    assert audit.last_calls()["one"]["tool"] == "tool99"


def test_a_gateway_that_crashed_does_not_count_as_running(forge_home: Path) -> None:
    state = RunState(forge_home)
    info = RunInfo("r1", 1, "now", "http://127.0.0.1:1", None, None, False, "core")
    state.publish(info)
    assert state.current() == info
    past = time.time() - STALE_AFTER_S - 1
    os.utime(forge_home / "gateway" / "running.json", (past, past))
    assert state.current() is None


def test_a_stop_request_is_only_for_the_run_it_names(forge_home: Path) -> None:
    state = RunState(forge_home)
    info = RunInfo("r1", 1, "now", "http://127.0.0.1:1", None, None, False, "core")
    state.publish(info)
    with pytest.raises(GatewayError):  # nothing answers
        state.request_stop(info, timeout_s=0.2)
    assert state.stop_requested("r1") and not state.stop_requested("r2")


@pytest.mark.parametrize(
    ("exposure", "exposed"),
    [
        (Exposure(), False),
        (Exposure("::1"), False),
        (Exposure("0.0.0.0"), True),
        (Exposure("192.168.1.5"), True),
        (Exposure(tunnel="ngrok"), True),
        (Exposure(public_url="https://forge.example.com"), True),
    ],
)
def test_every_way_out_counts_as_exposed(exposure: Exposure, exposed: bool) -> None:
    assert exposure.is_exposed is exposed


def test_public_addresses_are_checked() -> None:
    assert check_public_url("https://Forge.Example.com/") == "https://forge.example.com"
    bad = (
        "forge.example.com",
        "ftp://x",
        "https://",
        "https://a/b",
        "https://u:p@a",
        "https://a?b",
    )
    for url in bad:
        with pytest.raises(ValidationFailed):
            check_public_url(url)


# What the programs print, copied from their source code (see gateway/tunnels.py).
OUTPUTS = {
    "cloudflared": (
        "INF Requesting new quick Tunnel on trycloudflare.com...\n"
        "INF |  Your quick Tunnel has been created! Visit it at (it may take some time to be "
        "reachable):  |\nINF |  https://blue-sky.trycloudflare.com                    |\n",
        "https://blue-sky.trycloudflare.com",
    ),
    "tailscale": (
        "Available on the internet:\n\nhttps://box.tail1234.ts.net/\n"
        "|-- proxy http://127.0.0.1:8766\n\nPress Ctrl+C to exit.\n",
        "https://box.tail1234.ts.net",
    ),
    "ngrok": (
        't=2026-12-21T10:00:00+0000 lvl=info msg="starting web service" obj=web addr=127.0.0.1:4040\n'
        't=2026-12-21T10:00:01+0000 lvl=info msg="started tunnel" obj=tunnels name=command_line '
        "addr=http://localhost:8766 url=https://ab12.ngrok-free.app\n",
        "https://ab12.ngrok-free.app",
    ),
}


@pytest.mark.parametrize("name", sorted(TUNNELS))
def test_the_public_address_is_found_in_the_output(name: str) -> None:
    text, address = OUTPUTS[name]
    found = TUNNELS[name].address.search(text)
    assert found is not None and found[1] == address


@pytest.mark.parametrize("name", sorted(TUNNELS))
def test_a_tunnel_leads_to_the_gateway_only(name: str) -> None:
    arguments = TUNNELS[name].arguments(8766)
    assert any("8766" in argument for argument in arguments)
    assert not any("0.0.0.0" in argument for argument in arguments)
