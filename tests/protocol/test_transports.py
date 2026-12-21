"""Real subprocess transports: stdio framing, HTTP authentication and signal shutdown."""

from __future__ import annotations

import asyncio
import json
import os
import signal
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any

import httpx2
import pytest
from mcp.client import Client
from mcp.client.streamable_http import streamable_http_client

TOKEN = "s3cret-token-for-test"
INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "pytest", "version": "0"},
    },
}


def server_env(home: Path, launcher: str = "auto", **extra: str) -> dict[str, str]:
    """A subprocess environment that cannot inherit the developer's own FORGE_* settings."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("FORGE_")}
    env["FORGE_HOME"] = str(home)
    env["FORGE_LOGGING__TO_FILE"] = "false"
    if launcher != "auto":
        env["FORGE_BLENDER_MODE"] = {"binary": "binary", "bpy": "bpy"}[launcher]
    if launcher == "bpy":
        env["FORGE_BPY_PYTHON"] = sys.executable
    env.update(extra)
    return env


def serve_cmd(*args: str) -> list[str]:
    return [sys.executable, "-m", "forge_studio", "serve", *args]


def start_stdio_server(home: Path, launcher: str) -> subprocess.Popen[bytes]:
    # A test run started in the background ignores Ctrl-C; the server must not inherit that.
    reset = (
        None if sys.platform == "win32" else lambda: signal.signal(signal.SIGINT, signal.SIG_DFL)
    )
    return subprocess.Popen(  # fixed argv, no shell
        serve_cmd(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=server_env(home, launcher),
        preexec_fn=reset,  # noqa: PLW1509
    )


def worker_pids(server: int | None = None) -> set[int]:
    """Running Blender workers: of one server, or on the whole machine (other runs included)."""
    parent = [] if server is None else ["-P", str(server)]
    out = subprocess.run(
        ["pgrep", *parent, "-f", "forge_worker.py"], capture_output=True, text=True, check=False
    )
    return {int(x) for x in out.stdout.split()}


def free_port() -> int:
    with closing(socket.socket()) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


# ---- stdio -----------------------------------------------------------------------------


def test_stdio_stdout_carries_only_protocol_messages(forge_home: Path) -> None:
    """Anything but JSON-RPC on stdout would corrupt the protocol; logs must go to stderr."""
    messages: list[dict[str, Any]] = [
        INIT,
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "forge_server_info", "arguments": {}},
        },
    ]
    proc = start_stdio_server(forge_home, "auto")
    assert proc.stdin is not None and proc.stdout is not None
    lines: list[str] = []
    seen: set[int] = set()
    try:
        proc.stdin.write(("\n".join(json.dumps(m) for m in messages) + "\n").encode())
        proc.stdin.flush()
        # Like a real client, keep stdin open until every reply has arrived.
        deadline = time.monotonic() + 90
        while seen != {1, 2, 3} and time.monotonic() < deadline:
            raw = proc.stdout.readline()
            if not raw:
                break
            line = raw.decode().strip()
            if line:
                lines.append(line)
                msg = json.loads(line)  # raises on any non-JSON line
                if "id" in msg:
                    seen.add(msg["id"])
    finally:
        try:  # communicate() closes stdin itself, which ends the session
            _, stderr = proc.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
            _, stderr = proc.communicate()
    assert seen == {1, 2, 3}, f"missing replies; stdout lines: {lines}"
    assert all(json.loads(ln).get("jsonrpc") == "2.0" for ln in lines)
    assert stderr.strip(), "diagnostics are written to stderr"
    assert proc.returncode == 0, "closing stdin ends the session cleanly"


async def test_stdio_server_speaks_to_the_official_sdk_client(forge_home: Path) -> None:
    from mcp.client.stdio import StdioServerParameters

    params = StdioServerParameters(
        command=sys.executable, args=["-m", "forge_studio", "serve"], env=server_env(forge_home)
    )
    async with Client(params) as client:
        tools = (await client.list_tools()).tools
        assert len(tools) >= 18
        info = await client.call_tool("forge_server_info", {})
        assert not info.is_error and info.structured_content["data"]["active_project"] is None


# ---- HTTP ------------------------------------------------------------------------------


@contextmanager
def http_server(
    home: Path, *, token: str | None, extra_args: tuple[str, ...] = ()
) -> Iterator[str]:
    port = free_port()
    extra = {"FORGE_HTTP_TOKEN": token} if token else {}
    proc = subprocess.Popen(
        serve_cmd("--transport", "http", "--port", str(port), *extra_args),
        env=server_env(home, **extra),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
                break
            except OSError:
                if proc.poll() is not None:
                    pytest.fail(f"server exited early: {proc.stderr.read() if proc.stderr else ''}")
                time.sleep(0.2)
        else:
            pytest.fail("HTTP server did not start in 30 s")
        yield f"http://127.0.0.1:{port}/mcp"
    finally:
        proc.terminate()
        try:
            out, err = proc.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate()
        if token:
            assert token not in out + err, "the bearer token must never be logged"


HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


async def test_http_requires_the_bearer_token(forge_home: Path) -> None:
    with http_server(forge_home, token=TOKEN) as url:
        async with httpx2.AsyncClient() as http:
            anonymous = await http.post(url, json=INIT, headers=HEADERS)
            wrong = await http.post(
                url, json=INIT, headers={**HEADERS, "Authorization": "Bearer nope"}
            )
            right = await http.post(
                url, json=INIT, headers={**HEADERS, "Authorization": f"Bearer {TOKEN}"}
            )
            foreign = await http.post(
                url,
                json=INIT,
                headers={**HEADERS, "Authorization": f"Bearer {TOKEN}", "Host": "evil.example.com"},
            )
    assert anonymous.status_code == 401
    assert wrong.status_code == 401 and "www-authenticate" in wrong.headers
    assert right.status_code == 200
    assert foreign.status_code in {400, 421}, "DNS-rebinding protection must reject foreign Host"


async def test_http_full_session_with_the_sdk_client(forge_home: Path) -> None:
    with http_server(forge_home, token=TOKEN) as url:
        async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {TOKEN}"}) as http:
            transport = streamable_http_client(url, http_client=http)
            async with Client(transport) as client:
                assert len((await client.list_tools()).tools) >= 18
                info = await client.call_tool("forge_server_info", {})
                assert not info.is_error


def test_http_refuses_to_listen_on_all_interfaces(forge_home: Path) -> None:
    for token in (None, TOKEN):
        env = server_env(forge_home, **({"FORGE_HTTP_TOKEN": token} if token else {}))
        proc = subprocess.run(
            serve_cmd("--transport", "http", "--host", "0.0.0.0", "--port", str(free_port())),
            capture_output=True,
            text=True,
            env=env,
            timeout=60,
            check=False,
        )
        if token is None:
            assert proc.returncode != 0
            assert "0.0.0.0" in proc.stderr or "CONFIG_INVALID" in proc.stderr
        # with a token set, the operator must still opt in with FORGE_HTTP_ALLOW_REMOTE


# ---- shutdown --------------------------------------------------------------------------


@pytest.mark.blender
@pytest.mark.parametrize("sig", [signal.SIGTERM, signal.SIGINT], ids=["SIGTERM", "SIGINT"])
async def test_signals_shut_down_cleanly_without_orphan_workers(
    forge_home: Path, launcher: str, sig: signal.Signals
) -> None:
    workers: set[int] = set()
    proc = start_stdio_server(forge_home, launcher)
    assert proc.stdin is not None

    def send(message: dict[str, Any]) -> None:
        assert proc.stdin is not None
        proc.stdin.write((json.dumps(message) + "\n").encode())
        proc.stdin.flush()

    try:
        send(INIT)
        await asyncio.sleep(1.5)
        send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        send(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "forge_create_3d_object", "arguments": {"primitive": "cube"}},
            }
        )
        for _ in range(120):  # wait until a worker exists, so there is something to clean up
            if workers := worker_pids(proc.pid):
                break
            await asyncio.sleep(0.5)
        assert workers, "the Blender worker never started"
        proc.send_signal(sig)
        assert await asyncio.to_thread(proc.wait, 20) == 0, "graceful exit code expected"
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    for _ in range(40):
        leftover = worker_pids() & workers
        if not leftover:
            break
        await asyncio.sleep(0.25)
    for pid in leftover:
        os.kill(pid, signal.SIGKILL)
    assert not leftover, f"orphan Blender workers after {sig.name}: {sorted(leftover)}"
