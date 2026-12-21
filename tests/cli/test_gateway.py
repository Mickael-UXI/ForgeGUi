"""``forge gateway`` as a user types it."""

from __future__ import annotations

import json
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

import httpx2
import pytest

from forge_studio.gateway.state import RunInfo, RunState
from tests.cli.conftest import Forge
from tests.cli.test_real_runs import ENTRY
from tests.protocol.test_transports import free_port, server_env


@pytest.mark.parametrize(
    "options",
    [
        ("--tunnel", "cloudflared"),
        ("--public-url", "https://forge.example.com"),
        ("--host", "0.0.0.0"),
    ],
)
def test_nothing_is_exposed_without_an_opt_in_and_a_yes(
    forge: Forge, cli_env: Path, options: tuple[str, ...]
) -> None:
    refused = forge("gateway", "start", *options, "--json")
    assert refused.code == 4 and refused.json["error"]["code"] == "EXPOSE_REQUIRED"
    unconfirmed = forge("gateway", "start", "--expose", *options)
    assert unconfirmed.code == 4
    assert "Anyone who has the address and a token" in " ".join(unconfirmed.err.split())
    assert not (cli_env / "home" / "gateway").exists()  # it stopped before doing anything


def test_an_exposed_host_in_the_config_file_needs_the_opt_in_too(
    forge: Forge, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FORGE_GATEWAY__HOST", "0.0.0.0")
    assert forge("gateway", "start", "--json").json["error"]["code"] == "EXPOSE_REQUIRED"


def test_expose_alone_says_what_is_missing(forge: Forge) -> None:
    result = forge("gateway", "start", "--expose", "--yes")
    assert result.code == 2 and "--tunnel" in result.err


def test_clients_come_and_go(forge: Forge) -> None:
    assert forge("gateway", "list-clients", "--json").json["data"] == {"clients": []}
    first = forge("gateway", "add-client", "phone", "--json").json["data"]
    assert first["client"] == "phone" and first["token"].startswith("fgw_")
    again = forge("gateway", "add-client", "phone")
    assert again.code == 1 and "already" in again.err
    second = forge("gateway", "rotate-token", "phone")
    assert "fgw_" in second.out and first["token"] not in second.out
    listed = forge("gateway", "list-clients", "--json")
    assert "fgw_" not in listed.out
    assert [c["client"] for c in listed.json["data"]["clients"]] == ["phone"]
    assert forge("gateway", "list-clients").code == 0
    assert forge("gateway", "remove-client", "phone").code == 0
    assert forge("gateway", "remove-client", "phone").code == 5


def test_status_and_stop_without_a_gateway(forge: Forge) -> None:
    assert forge("gateway", "status", "--json").json["data"]["running"] is False
    assert forge("gateway", "stop", "--json").json["data"] == {"stopped": False}
    assert "forge gateway start" in forge("gateway", "status").out


def test_doctor_points_out_an_exposed_gateway(forge: Forge, cli_env: Path) -> None:
    def verdict() -> tuple[str, str]:
        checks = forge("doctor", "--no-worker", "--json").json["data"]["checks"]
        return next((c["status"], c["detail"]) for c in checks if c["name"] == "gateway")

    home = cli_env / "home"
    assert verdict()[0] == "ok"
    public = "https://blue-sky.trycloudflare.com"
    RunState(home).publish(
        RunInfo("r1", 1, "now", "http://127.0.0.1:1", public, "cloudflared", True, "core")
    )
    status, detail = verdict()
    assert status == "warn" and public in detail


def start(home: Path, port: int, *options: str) -> subprocess.Popen[str]:
    env = server_env(home, NO_PROXY="127.0.0.1")
    reset = (
        None if sys.platform == "win32" else lambda: signal.signal(signal.SIGINT, signal.SIG_DFL)
    )
    argv = [*ENTRY, "gateway", "start"]
    return subprocess.Popen(  # fixed argv, no shell
        [*argv, "--port", str(port), *options],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        preexec_fn=reset,  # noqa: PLW1509
    )  # fmt: skip


def wait_until_up(process: subprocess.Popen[str], port: int) -> None:
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        try:
            httpx2.get(f"http://127.0.0.1:{port}/healthz", trust_env=False)
            return
        except httpx2.TransportError:
            assert process.poll() is None, process.communicate()[1]
            time.sleep(0.1)
    pytest.fail("the gateway did not start")


def test_a_real_run_from_start_to_stop(forge: Forge, cli_env: Path) -> None:
    home, port = cli_env / "home", free_port()
    process = start(home, port, "--json")
    try:
        wait_until_up(process, port)
        deadline = time.monotonic() + 10
        while not (status := forge("gateway", "status", "--json").json["data"])["running"]:
            assert time.monotonic() < deadline
            time.sleep(0.1)
        assert status["gateway"]["mcp_url"] == f"http://127.0.0.1:{port}/mcp"
        assert status["gateway"]["exposed"] is False
        assert forge("gateway", "stop", "--json").json["data"]["stopped"] is True
        out, err = process.communicate(timeout=20)
    finally:
        process.kill()
    assert process.returncode == 0, err
    token = json.loads(out)["data"]["new_token"]  # stdout holds exactly one document
    assert token.startswith("fgw_") and token not in err
    log = home / "logs" / "forge-studio.log"
    assert not log.exists() or token not in log.read_text(encoding="utf-8")


def test_a_login_code_needs_a_gateway_with_oauth(forge: Forge, cli_env: Path) -> None:
    refused = forge("gateway", "login-code")
    assert refused.code == 1 and "--oauth" in refused.err
    info = RunInfo("r1", 1, "now", "http://127.0.0.1:1", None, None, False, "core", oauth=True)
    RunState(cli_env / "home").publish(info)
    first = forge("gateway", "login-code", "--json").json["data"]["login_code"]
    second = forge("gateway", "login-code")
    assert re.search(r"\b[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}\b", second.out)
    assert first not in second.out


def test_oauth_without_https_is_refused_before_anything_starts(forge: Forge) -> None:
    result = forge(
        "gateway", "start", "--expose", "--yes", "--oauth", "--public-url", "http://10.0.0.5"
    )
    assert result.code == 2 and "https" in result.err


@pytest.mark.skipif(sys.platform == "win32", reason="signals")
@pytest.mark.parametrize("number", [signal.SIGINT, signal.SIGTERM])
def test_signals_stop_it_cleanly(cli_env: Path, number: signal.Signals) -> None:
    home, port = cli_env / "home", free_port()
    process = start(home, port)
    try:
        wait_until_up(process, port)
        while not RunState(home).current():
            time.sleep(0.05)
        process.send_signal(number)
        out, err = process.communicate(timeout=20)
    finally:
        process.kill()
    assert process.returncode == 0, err
    assert "The gateway has stopped." in out
    assert RunState(home).current() is None
