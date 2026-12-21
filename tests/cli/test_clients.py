"""``forge connect``, ``disconnect`` and ``clients``: consent, JSON, exit codes, records."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from forge_studio.cli.commands import clients as command
from forge_studio.cli.exitcodes import Exit
from forge_studio.clients.base import Host
from forge_studio.clients.handshake import Handshake
from tests.cli.conftest import Forge

GOOD = Handshake(True, 52, "forge-studio 0.0", 5)


@pytest.fixture
def answers(monkeypatch: pytest.MonkeyPatch) -> list[Handshake]:
    """What the server answers; the real handshake has its own tests."""
    queue = [GOOD]
    monkeypatch.setattr(command, "_handshakes", lambda entries: [queue[0] for _ in entries])
    return queue


@pytest.fixture
def desktop(cli_env: Path) -> Path:
    path = Host.current().app_config_dir() / "Claude" / "claude_desktop_config.json"
    assert path.is_relative_to(cli_env), "never the real configuration of whoever runs this"
    path.parent.mkdir(parents=True)
    path.write_text('{"mcpServers": {"other": {"command": "x"}}}')
    return path


def test_connect_verify_and_disconnect(
    forge: Forge, desktop: Path, answers: list[Handshake]
) -> None:
    before = desktop.read_text()
    dry = forge("connect", "claude-desktop", "--dry-run", "--json")
    assert dry.code == Exit.OK
    assert dry.json["data"]["applied"] is False
    assert "+" in dry.json["data"]["clients"][0]["diff"]
    refused = forge("connect", "claude-desktop", "--json")
    assert (refused.code, refused.json["error"]["code"]) == (Exit.REFUSED, "CONFIRMATION_REQUIRED")
    assert desktop.read_text() == before
    assert [p.name for p in desktop.parent.iterdir()] == [desktop.name], "nothing was written"

    done = forge("connect", "claude-desktop", "--yes", "--json").json
    assert done["data"]["check"]["tools"] == 52
    assert Path(done["data"]["clients"][0]["backup"]).read_text() == before
    entry = json.loads(desktop.read_text())["mcpServers"]["forge-studio"]
    assert Path(entry["command"]).is_absolute()
    again = forge("connect", "claude-desktop", "--yes", "--json").json["data"]["clients"][0]
    assert (again["action"], again["backup"]) == ("none", None)

    rows = {c["client"]: c for c in forge("clients", "--json").json["data"]["clients"]}
    assert rows["claude-desktop"]["connected"] is True
    assert rows["claude-desktop"]["last_check"]["ok"] is True
    assert rows["cursor"]["verified_format"] is False

    assert forge("disconnect", "claude-desktop", "--yes").code == Exit.OK
    assert json.loads(desktop.read_text()) == json.loads(before)
    assert "not connected" in forge("disconnect", "claude-desktop").out
    restored = forge("connect", "claude-desktop", "--restore-backup", "--yes", "--json").json
    assert restored["ok"]
    assert "forge-studio" in desktop.read_text(), "the newest backup is the one before disconnect"


def test_settings_of_this_run_reach_the_client(
    forge: Forge, desktop: Path, answers: list[Handshake], cli_env: Path
) -> None:
    forge("--home", str(cli_env / "elsewhere"), "connect", "claude-desktop", "--yes")
    entry = json.loads(desktop.read_text())["mcpServers"]["forge-studio"]
    assert entry["env"]["FORGE_HOME"] == str(cli_env / "elsewhere")


def test_the_profile_of_a_connection_is_kept_until_changed(
    forge: Forge, desktop: Path, answers: list[Handshake]
) -> None:
    def args() -> list[str]:
        found: list[str] = json.loads(desktop.read_text())["mcpServers"]["forge-studio"]["args"]
        return found

    forge("connect", "claude-desktop", "--yes")
    assert args()[-2:] == ["--profile", "core"], "a new connection starts short"
    forge("connect", "claude-desktop", "--yes", "--profile", "game")
    assert args()[-2:] == ["--profile", "game"]
    again = forge("connect", "claude-desktop", "--yes", "--json").json["data"]["clients"][0]
    assert again["action"] == "none", "an update does not take tools away"

    data = json.loads(desktop.read_text())
    entry = data["mcpServers"]["forge-studio"]
    entry["args"] = entry["args"][:-2]  # as written before profiles existed: every tool
    desktop.write_text(json.dumps(data))
    forge("connect", "claude-desktop", "--yes")
    assert "--profile" not in args()
    assert forge("connect", "claude-desktop", "--profile", "huge").code == Exit.USAGE


def test_nothing_is_written_when_the_server_does_not_answer(
    forge: Forge, desktop: Path, answers: list[Handshake]
) -> None:
    before = desktop.read_text()
    answers[0] = Handshake(False, error="boom")
    result = forge("connect", "claude-desktop", "--yes", "--json")
    assert (result.code, result.json["error"]["code"]) == (Exit.FAILED, "HANDSHAKE_FAILED")
    assert desktop.read_text() == before
    assert forge("connect", "claude-desktop", "--yes", "--no-verify").code == Exit.OK
    checked = forge("clients", "--verify", "--json")
    assert checked.code == Exit.FAILED
    assert "claude-desktop" in checked.json["error"]["message"]


def test_unverified_formats_need_an_explicit_yes(
    forge: Forge, cli_env: Path, answers: list[Handshake]
) -> None:
    refused = forge("connect", "cursor", "claude-desktop", "--yes", "--json")
    assert (refused.code, refused.json["error"]["code"]) == (Exit.REFUSED, "UNVERIFIED_CLIENT")
    assert not list((cli_env / "user").iterdir()), "all or nothing"
    accepted = forge("connect", "cursor", "--yes", "--allow-unverified", "--json").json
    assert accepted["ok"]
    assert "UNVERIFIED" in accepted["warnings"][0]
    assert (cli_env / "user" / ".cursor" / "mcp.json").is_file()


def test_project_scope(forge: Forge, cli_env: Path, answers: list[Handshake]) -> None:
    assert forge("connect", "claude-code", "vscode", "--project", "--yes").code == Exit.OK
    assert (cli_env / ".mcp.json").is_file()
    assert (cli_env / ".vscode" / "mcp.json").is_file()
    rows = forge("clients", "--project", "--json").json["data"]["clients"]
    assert {c["client"] for c in rows if c["connected"]} == {"claude-code", "vscode"}


def test_wrong_names_and_missing_names(forge: Forge) -> None:
    wrong = forge("connect", "cursr", "--json")
    assert (wrong.code, wrong.json["error"]["code"]) == (Exit.NOT_FOUND, "CLIENT_NOT_FOUND")
    assert "cursor" in wrong.json["error"]["hint"]
    assert forge("connect", "--json").json["error"]["code"] == "CLIENT_REQUIRED"
    assert forge("connect", "generic", "cursor").code == Exit.USAGE


def test_snippets_for_any_other_client(forge: Forge) -> None:
    data = forge("connect", "generic", "--json").json["data"]
    assert "forge-studio" in json.loads(data["stdio_json"])["mcpServers"]
    assert data["stdio_toml"].startswith("[mcp_servers.forge-studio]")
    assert json.loads(data["http_json"])["mcpServers"]["forge-studio"]["url"].endswith("/mcp")
    pasted = forge("connect", "vscode", "--print").out
    assert "forge-studio" in json.loads(pasted)["servers"]


def test_a_broken_client_file_is_reported_not_touched(forge: Forge, desktop: Path) -> None:
    desktop.write_text("{ broken")
    result = forge("connect", "claude-desktop", "--yes", "--json")
    assert (result.code, result.json["error"]["code"]) == (Exit.FAILED, "CLIENT_CONFIG_ERROR")
    assert desktop.read_text() == "{ broken"
    row = next(
        c for c in forge("clients", "--json").json["data"]["clients"]
        if c["client"] == "claude-desktop"
    )  # fmt: skip
    assert "cannot be edited safely" in row["problem"]


def test_doctor_notices_an_entry_that_cannot_start(forge: Forge, desktop: Path) -> None:
    desktop.write_text('{"mcpServers": {"forge-studio": {"command": "/gone/python"}}}')
    checks = forge("doctor", "--no-worker", "--json").json["data"]["checks"]
    found = [c for c in checks if c["name"] == "client"]
    assert "/gone/python" in found[0]["detail"]
    assert found[0]["hint"] == "Run `forge connect claude-desktop`."
