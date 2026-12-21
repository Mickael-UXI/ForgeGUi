"""Adapters: right file per system, merge, backup, refusal, removal. No vendor program is run here."""

from __future__ import annotations

import json
import stat
import sys
import tomllib
from datetime import date
from pathlib import Path
from typing import Any

import pytest

import forge_studio.clients as clients
from forge_studio.clients import all_adapters
from forge_studio.clients.base import SERVER_NAME, FileClient, Host, ServerSpec
from forge_studio.errors import ClientConfigError

SERVER = ServerSpec("/opt/forge/python", ("-m", "forge_studio", "serve"), {"FORGE_HOME": "/data"})
FILE_EDITED = ["claude-desktop", "gemini-cli", "codex-cli", "vscode", "cursor", "windsurf"]


def make_host(tmp_path: Path, platform: str = "linux", **env: str) -> Host:
    return Host(platform, tmp_path / "me", env, tmp_path / "project", lambda _: None)


@pytest.mark.parametrize(
    ("client", "platform", "expected"),
    [
        ("claude-desktop", "linux", "me/.config/Claude/claude_desktop_config.json"),
        (
            "claude-desktop",
            "darwin",
            "me/Library/Application Support/Claude/claude_desktop_config.json",
        ),
        ("claude-desktop", "win32", "me/AppData/Roaming/Claude/claude_desktop_config.json"),
        ("claude-code", "win32", "me/.claude.json"),
        ("gemini-cli", "linux", "me/.gemini/settings.json"),
        ("codex-cli", "darwin", "me/.codex/config.toml"),
        ("vscode", "linux", "me/.config/Code/User/mcp.json"),
        ("vscode", "darwin", "me/Library/Application Support/Code/User/mcp.json"),
        ("vscode", "win32", "me/AppData/Roaming/Code/User/mcp.json"),
        ("cursor", "win32", "me/.cursor/mcp.json"),
        ("windsurf", "linux", "me/.codeium/windsurf/mcp_config.json"),
    ],
)
def test_user_paths_per_system(tmp_path: Path, client: str, platform: str, expected: str) -> None:
    seen = all_adapters()[client].detect(make_host(tmp_path, platform))
    assert seen.path == tmp_path / expected
    assert (seen.installed, seen.connected, seen.config_exists) == (False, False, False)


@pytest.mark.parametrize(
    ("client", "variable", "suffix"),
    [
        ("claude-code", "CLAUDE_CONFIG_DIR", ".claude.json"),
        ("gemini-cli", "GEMINI_CLI_HOME", ".gemini/settings.json"),
        ("codex-cli", "CODEX_HOME", "config.toml"),
    ],
)
def test_vendor_variables_move_the_file(
    tmp_path: Path, client: str, variable: str, suffix: str
) -> None:
    host = make_host(tmp_path, **{variable: str(tmp_path / "moved")})
    assert all_adapters()[client].detect(host).path == tmp_path / "moved" / suffix


@pytest.mark.parametrize(
    ("client", "expected"),
    [
        ("claude-code", ".mcp.json"),
        ("gemini-cli", ".gemini/settings.json"),
        ("vscode", ".vscode/mcp.json"),
        ("cursor", ".cursor/mcp.json"),
    ],
)
def test_project_scope_writes_into_the_project(tmp_path: Path, client: str, expected: str) -> None:
    host = make_host(tmp_path)
    adapter = all_adapters()[client]
    adapter.apply(host, adapter.plan(host, SERVER, "project"))
    assert SERVER_NAME in (host.project_dir / expected).read_text()
    assert not host.home.exists()


def test_a_client_without_project_scope_says_so(tmp_path: Path) -> None:
    with pytest.raises(ClientConfigError, match="no project configuration"):
        all_adapters()["claude-desktop"].plan(make_host(tmp_path), SERVER, "project")


def read(adapter: FileClient, path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    data = json.loads(text) if adapter.syntax == "json" else tomllib.loads(text)
    section: dict[str, Any] = data[adapter.section]
    return section


@pytest.mark.parametrize("eol", ["\n", "\r\n"], ids=["lf", "crlf"])
@pytest.mark.parametrize("client", FILE_EDITED)
def test_the_whole_life_of_a_connection(tmp_path: Path, client: str, eol: str) -> None:
    host, adapter = make_host(tmp_path), all_adapters()[client]
    assert isinstance(adapter, FileClient)
    path = adapter.config_path(host, "user")
    path.parent.mkdir(parents=True)
    other = (
        f'{{"{adapter.section}": {{"other": {{"command": "x"}}}}}}\n'
        if adapter.syntax == "json"
        else f'[{adapter.section}.other]\ncommand = "x"\n'
    )
    original = other.replace("\n", eol).encode()
    path.write_bytes(original)

    plan = adapter.plan(host, SERVER)
    assert path.read_bytes() == original, "planning writes nothing"
    applied = adapter.apply(host, plan)
    written = path.read_bytes()
    assert written.decode() == plan.new_text, "a dry run shows exactly what is written"
    assert written.count(b"\n") == written.count(eol.encode()), "line endings are kept"
    assert read(adapter, path) == {"other": {"command": "x"}, SERVER_NAME: SERVER.entry()}
    assert applied.backup is not None
    assert applied.backup.read_bytes() == original

    again = adapter.plan(host, SERVER)
    assert not again.changes
    assert adapter.apply(host, again).backup is None

    restored = adapter.plan_restore(host)
    adapter.apply(host, restored)
    assert path.read_bytes() == original
    adapter.apply(host, adapter.plan(host, SERVER))
    adapter.apply(host, adapter.plan_removal(host))
    assert read(adapter, path) == {"other": {"command": "x"}}
    assert not adapter.plan_removal(host).changes


def desktop(tmp_path: Path, content: bytes) -> tuple[FileClient, Host, Path]:
    host, adapter = make_host(tmp_path), all_adapters()["claude-desktop"]
    assert isinstance(adapter, FileClient)
    path = adapter.config_path(host, "user")
    path.parent.mkdir(parents=True)
    path.write_bytes(content)
    return adapter, host, path


def test_an_update_keeps_what_the_user_added_to_our_entry(tmp_path: Path) -> None:
    mine = {"command": "/old", "args": [], "timeout": 9, "env": {"MINE": "1", "FORGE_HOME": "/o"}}
    adapter, host, path = desktop(
        tmp_path, json.dumps({"mcpServers": {SERVER_NAME: mine}}).encode()
    )
    plan = adapter.plan(host, SERVER)
    assert plan.action == "update"
    adapter.apply(host, plan)
    entry = read(adapter, path)[SERVER_NAME]
    assert entry == {
        **SERVER.entry(),
        "timeout": 9,
        "env": {"MINE": "1", "FORGE_HOME": "/data"},
    }


def test_a_url_entry_is_replaced_not_mixed(tmp_path: Path) -> None:
    adapter, host, path = desktop(
        tmp_path, b'{"mcpServers": {"forge-studio": {"url": "http://x", "headers": {}}}}'
    )
    adapter.apply(host, adapter.plan(host, SERVER))
    assert read(adapter, path)[SERVER_NAME] == SERVER.entry()


@pytest.mark.parametrize(
    "content", [b"{ broken", b"[]", b'{"mcpServers": 1}', b'{"a": "\xff\xfe"}'], ids=repr
)
def test_a_file_that_cannot_be_read_is_never_touched(tmp_path: Path, content: bytes) -> None:
    adapter, host, path = desktop(tmp_path, content)
    for plan in (lambda: adapter.plan(host, SERVER), lambda: adapter.plan_removal(host)):
        with pytest.raises(ClientConfigError):
            plan()
    assert adapter.detect(host).problem
    assert path.read_bytes() == content
    assert list(path.parent.iterdir()) == [path]


def test_a_byte_order_mark_and_windows_line_ends_survive(tmp_path: Path) -> None:
    content = b'\xef\xbb\xbf{\r\n  "mcpServers": {\r\n    "x": {}\r\n  }\r\n}\r\n'
    adapter, host, path = desktop(tmp_path, content)
    adapter.apply(host, adapter.plan(host, SERVER))
    written = path.read_bytes()
    assert written.startswith(b"\xef\xbb\xbf{\r\n")
    assert b"\n" not in written.replace(b"\r\n", b"")
    adapter.apply(host, adapter.plan_removal(host))
    assert path.read_bytes() == content


def test_a_change_between_the_plan_and_the_yes_is_not_overwritten(tmp_path: Path) -> None:
    adapter, host, path = desktop(tmp_path, b"{}")
    plan = adapter.plan(host, SERVER)
    path.write_text('{"new": 1}')
    with pytest.raises(ClientConfigError, match="changed while you were deciding"):
        adapter.apply(host, plan)
    assert path.read_text() == '{"new": 1}'


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions and symlinks")
def test_permissions_and_symlinks_are_kept_and_backups_are_private(tmp_path: Path) -> None:
    adapter, host, path = desktop(tmp_path, b"{}")
    real = tmp_path / "dotfiles.json"
    path.rename(real)
    path.symlink_to(real)
    real.chmod(0o600)
    applied = adapter.apply(host, adapter.plan(host, SERVER))
    assert path.is_symlink()
    assert SERVER_NAME in real.read_text()
    assert applied.backup is not None
    assert {stat.S_IMODE(p.stat().st_mode) for p in (real, applied.backup)} == {0o600}
    adapter.apply(host, adapter.plan_restore(host))
    assert real.read_text() == "{}"


def test_the_diff_never_shows_other_programs_secrets(tmp_path: Path) -> None:
    secrets = ("ghp_abcdef123456", "hunter2pass", "sk-live-abcdefgh", "two words here")
    config = {
        "mcpServers": {
            "a": {"env": {"GITHUB_TOKEN": secrets[0], "DB_PASSWORD": secrets[1]}},
            "b": {"args": [secrets[2]], "headers": {"Authorization": secrets[3]}, "z": "seen"},
        }
    }
    for indent in (None, 2):
        folder = tmp_path / str(indent)
        adapter, host, _ = desktop(folder, json.dumps(config, indent=indent).encode())
        diff = adapter.plan(host, SERVER).diff()
        assert SERVER_NAME in diff
        assert not [s for s in secrets if s in diff], diff


def test_claude_codes_user_file_is_left_to_its_own_program(tmp_path: Path) -> None:
    host, adapter = make_host(tmp_path), all_adapters()["claude-code"]
    with pytest.raises(ClientConfigError, match="not on PATH"):
        adapter.apply(host, adapter.plan(host, SERVER))
    assert not host.home.exists()
    with pytest.raises(ClientConfigError, match="not put back"):
        adapter.plan_restore(host)


def test_every_adapter_states_its_evidence() -> None:
    for adapter in all_adapters().values():
        assert adapter.docs_url.startswith("https://")
        assert adapter.evidence
        assert adapter.verified == isinstance(adapter.docs_verified_on, date)
        assert SERVER_NAME in adapter.instructions(SERVER)
    assert [a.id for a in all_adapters().values() if not a.verified] == ["cursor", "windsurf"]


class _Point:
    def __init__(self, target: Any) -> None:
        self.value, self.target = str(target), target

    def load(self) -> Any:
        if isinstance(self.target, Exception):
            raise self.target
        return self.target


def test_plugins_can_add_clients_but_not_replace_or_break_ours(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Extra(FileClient):
        id = "extra"
        display_name = "Extra"
        docs_url = "https://example.org"
        evidence = "a test"

        def config_path(self, host: Host, scope: str) -> Path:
            return host.home / "extra.json"

    class Impostor(Extra):
        id = "claude-desktop"

    points = [_Point(ImportError("gone")), _Point(dict), _Point(Impostor), _Point(Extra)]
    monkeypatch.setattr(clients, "entry_points", lambda group: points)
    all_adapters.cache_clear()
    try:
        found = all_adapters()
        assert isinstance(found["extra"], Extra)
        assert not isinstance(found["claude-desktop"], Impostor)
        assert len(found) == 8
    finally:
        monkeypatch.undo()
        all_adapters.cache_clear()
