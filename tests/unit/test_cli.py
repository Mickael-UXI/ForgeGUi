from __future__ import annotations

import json
from pathlib import Path

import pytest

from forge_studio import __version__
from forge_studio.cli import EXIT_FAILED, EXIT_OK, build_parser, main


def test_version_command(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["version"]) == EXIT_OK
    assert capsys.readouterr().out.strip() == __version__


def test_parser_requires_a_command() -> None:
    with pytest.raises(SystemExit) as info:
        build_parser().parse_args([])
    assert info.value.code == 2


def test_serve_defaults_to_stdio_and_accepts_http_options() -> None:
    parser = build_parser()
    assert parser.parse_args(["serve"]).transport == "stdio"
    args = parser.parse_args(
        ["serve", "--transport", "http", "--host", "127.0.0.1", "--port", "9000"]
    )
    assert (args.transport, args.host, args.port) == ("http", "127.0.0.1", 9000)


def test_export_config_prints_a_valid_snippet(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["export-config"]) == EXIT_OK
    snippet = json.loads(capsys.readouterr().out)
    entry = snippet["mcpServers"]["forge-studio"]
    assert entry["args"] == ["-m", "forge_studio", "serve"]
    assert Path(entry["command"]).is_absolute()


def test_install_config_is_a_dry_run_by_default(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "claude_desktop_config.json"
    target.write_text('{"mcpServers": {"other": {"command": "node"}}}')
    before = target.read_text()
    assert main(["install-config", "--config-path", str(target)]) == EXIT_OK
    out = capsys.readouterr().out
    assert "Dry run" in out and "other" in out
    assert target.read_text() == before, "a dry run must not touch the file"
    assert list(tmp_path.glob("*.bak-*")) == []


def test_install_config_write_merges_and_backs_up(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "claude_desktop_config.json"
    target.write_text('{"mcpServers": {"other": {"command": "node"}}, "theme": "dark"}')
    assert main(["install-config", "--config-path", str(target), "--write", "--yes"]) == EXIT_OK
    written = json.loads(target.read_text())
    assert written["theme"] == "dark"
    assert written["mcpServers"]["other"] == {"command": "node"}
    assert "forge-studio" in written["mcpServers"]
    assert len(list(tmp_path.glob("claude_desktop_config.json.bak-*"))) == 1
    capsys.readouterr()
    assert main(["install-config", "--config-path", str(target), "--write", "--yes"]) == EXIT_OK
    assert "Already configured" in capsys.readouterr().out
    assert len(list(tmp_path.glob("claude_desktop_config.json.bak-*"))) == 1, (
        "no-op must not back up"
    )


def test_install_config_refuses_invalid_json_and_exits_nonzero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "claude_desktop_config.json"
    target.write_text("{not json")
    assert main(["install-config", "--config-path", str(target), "--write", "--yes"]) == EXIT_FAILED
    assert target.read_text() == "{not json"
    assert "CONFIG_INVALID" in capsys.readouterr().err


def test_install_config_needs_yes_when_not_interactive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    target = tmp_path / "c.json"
    assert main(["install-config", "--config-path", str(target), "--write"]) == 2
    assert not target.exists()
    assert "--yes" in capsys.readouterr().err


def test_doctor_json_without_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FORGE_HOME", str(tmp_path / "home"))
    code = main(["doctor", "--json", "--no-worker"])
    checks = json.loads(capsys.readouterr().out)
    names = {c["name"] for c in checks}
    assert {"python", "mcp-sdk", "forge-home", "sqlite", "config", "blender", "opengl"} <= names
    assert "worker" not in names
    assert all(c["status"] in {"ok", "warn", "fail"} for c in checks)
    assert code == (EXIT_FAILED if any(c["status"] == "fail" for c in checks) else EXIT_OK)
    assert (tmp_path / "home").is_dir()


def test_doctor_reports_failure_when_blender_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from forge_studio.backends import discovery

    monkeypatch.setenv("FORGE_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(discovery, "find_blender_executable", lambda _s, env=None: None)
    monkeypatch.setattr(discovery, "bpy_interpreter", lambda _s: None)
    assert main(["doctor", "--no-worker"]) == EXIT_FAILED
    out = capsys.readouterr().out
    assert "[FAIL] blender" in out and "FORGE_BLENDER_PATH" in out
