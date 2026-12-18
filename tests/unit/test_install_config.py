from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from forge_studio.errors import ConfigError
from forge_studio.install_config import (
    build_server_entry,
    default_config_path,
    load_existing,
    merge_server,
    render,
    write_with_backup,
)

HOME = Path("/home/alice")


def test_default_config_path_per_os() -> None:
    assert default_config_path("win32", {"APPDATA": r"C:\Users\a\AppData\Roaming"}, HOME) == (
        Path(r"C:\Users\a\AppData\Roaming") / "Claude" / "claude_desktop_config.json"
    )
    assert default_config_path("win32", {}, HOME) == (
        HOME / "AppData" / "Roaming" / "Claude" / "claude_desktop_config.json"
    )
    assert default_config_path("darwin", {}, HOME) == (
        HOME / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    )
    assert (
        default_config_path("linux", {}, HOME)
        == HOME / ".config" / "Claude" / "claude_desktop_config.json"
    )
    assert default_config_path("linux", {"XDG_CONFIG_HOME": "/x"}, HOME) == (
        Path("/x/Claude/claude_desktop_config.json")
    )


def test_entry_uses_absolute_interpreter_and_module_entrypoint() -> None:
    entry = build_server_entry(python="/venv/bin/python", env={})
    assert Path(entry["command"]).is_absolute()
    assert entry["args"] == ["-m", "forge_studio", "serve"]
    assert "env" not in entry


def test_entry_forwards_only_safe_variables() -> None:
    env = {
        "FORGE_HOME": "/data/forge", "FORGE_BLENDER_PATH": "/opt/blender/blender",
        "FORGE_HTTP_TOKEN": "super-secret", "OPENAI_API_KEY": "sk-nope", "PATH": "/bin",
    }  # fmt: skip
    entry = build_server_entry(python="/p", env=env)
    assert entry["env"] == {
        "FORGE_HOME": "/data/forge",
        "FORGE_BLENDER_PATH": "/opt/blender/blender",
    }
    assert "super-secret" not in json.dumps(entry) and "sk-nope" not in json.dumps(entry)


def test_merge_preserves_other_servers_and_unknown_keys() -> None:
    existing = {
        "globalShortcut": "Ctrl+Space",
        "mcpServers": {"github": {"command": "npx", "args": ["x"], "env": {"K": "v"}}},
    }
    result = merge_server(
        existing, "forge-studio", {"command": "/p", "args": ["-m", "forge_studio", "serve"]}
    )
    assert result.action == "added"
    assert result.other_servers == ["github"]
    assert result.config["globalShortcut"] == "Ctrl+Space"
    assert result.config["mcpServers"]["github"] == existing["mcpServers"]["github"]
    assert "forge-studio" not in existing["mcpServers"], "input must not be mutated"


def test_merge_detects_update_and_noop() -> None:
    entry = {"command": "/p", "args": ["serve"]}
    first = merge_server({}, "forge-studio", entry)
    assert first.action == "added"
    assert merge_server(first.config, "forge-studio", entry).action == "unchanged"
    assert (
        merge_server(first.config, "forge-studio", {"command": "/q", "args": []}).action
        == "updated"
    )


def test_merge_into_empty_or_missing_servers_object() -> None:
    assert merge_server({}, "f", {"command": "x"}).config == {"mcpServers": {"f": {"command": "x"}}}
    with pytest.raises(ConfigError):
        merge_server({"mcpServers": ["not", "an", "object"]}, "f", {"command": "x"})


def test_load_existing_missing_empty_valid_and_invalid(tmp_path: Path) -> None:
    assert load_existing(tmp_path / "nope.json") == {}
    empty = tmp_path / "empty.json"
    empty.write_text("  \n")
    assert load_existing(empty) == {}
    ok = tmp_path / "ok.json"
    ok.write_text('{"a": 1}')
    assert load_existing(ok) == {"a": 1}
    for bad_text in ("{oops", "[1, 2]", '"string"'):
        bad = tmp_path / "bad.json"
        bad.write_text(bad_text)
        with pytest.raises(ConfigError, match="refusing to modify"):
            load_existing(bad)
        assert bad.read_text() == bad_text, "an invalid file must never be touched"


def test_write_makes_timestamped_backup_and_atomic_replace(tmp_path: Path) -> None:
    path = tmp_path / "Claude" / "claude_desktop_config.json"
    assert write_with_backup(path, {"mcpServers": {}}) is None  # new file, nothing to back up
    original = path.read_text()
    stamp = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    backup = write_with_backup(path, {"mcpServers": {"f": {"command": "x"}}}, now=stamp)
    assert backup is not None and backup.name.endswith(".bak-20260102T030405Z")
    assert backup.read_text() == original
    assert json.loads(path.read_text())["mcpServers"]["f"] == {"command": "x"}
    again = write_with_backup(path, {"mcpServers": {}}, now=stamp)  # same second: no clobbering
    assert again is not None and again != backup and backup.exists()
    assert not list(tmp_path.rglob("*.tmp"))


def test_render_is_stable_json_with_trailing_newline() -> None:
    text = render({"b": 1, "a": "é"})
    assert text.endswith("\n") and "é" in text
    assert json.loads(text) == {"b": 1, "a": "é"}
