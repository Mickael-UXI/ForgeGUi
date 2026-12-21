"""The vendors' own programs read (and connect to) what the adapters write.

Skipped where a program is not installed. ``FORGE_TEST_VENDOR_BIN`` may name an extra folder with them,
for example the ``node_modules/.bin`` of a scratch install. Every run uses an empty home.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from forge_studio.clients import all_adapters, server_spec
from forge_studio.clients.base import SERVER_NAME, Host

SEARCH = os.pathsep.join(
    filter(None, [os.environ.get("FORGE_TEST_VENDOR_BIN"), os.environ.get("PATH", "")])
)


def needs(program: str) -> pytest.MarkDecorator:
    missing = shutil.which(program, path=SEARCH) is None
    return pytest.mark.skipif(missing, reason=f"the {program} program is not installed")


@pytest.fixture
def host(tmp_path: Path) -> Host:
    home, project = tmp_path / "home", tmp_path / "project"
    home.mkdir()
    project.mkdir()
    env = {"HOME": str(home), "PATH": SEARCH, "NO_COLOR": "1", "TERM": "dumb"}
    return Host(sys.platform, home, env, project, lambda name: shutil.which(name, path=SEARCH))


def ask(host: Host, *argv: str, **extra: str) -> str:
    program = host.which(argv[0])
    assert program
    done = subprocess.run(
        [program, *argv[1:]], env={**host.env, **extra}, cwd=host.project_dir, text=True,
        capture_output=True, timeout=120, check=False, stdin=subprocess.DEVNULL,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    return done.stdout + done.stderr


def connect(client: str, host: Host, scope: str = "user") -> None:
    adapter = all_adapters()[client]
    server = server_spec({"FORGE_HOME": str(host.home / "forge home")})
    adapter.apply(host, adapter.plan(host, server, scope))  # type: ignore[arg-type]
    assert not adapter.plan(host, server, scope).changes  # type: ignore[arg-type]


@needs("gemini")
@pytest.mark.parametrize("scope", ["user", "project"])
def test_gemini_cli_connects(host: Host, scope: str) -> None:
    connect("gemini-cli", host, scope)
    listing = ask(host, "gemini", "mcp", "list", GEMINI_CLI_TRUST_WORKSPACE="true")
    assert f"✓ {SERVER_NAME}" in listing
    assert "Connected" in listing


@needs("codex")
def test_codex_cli_reads_the_entry(host: Host) -> None:
    connect("codex-cli", host)
    shown = ask(host, "codex", "mcp", "get", SERVER_NAME, "--json")
    transport = json.loads(shown[shown.index("{") : shown.rindex("}") + 1])["transport"]
    entry = all_adapters()["codex-cli"].detect(host).entry
    assert entry == {k: transport[k] for k in ("command", "args", "env")}


@needs("claude")
@pytest.mark.parametrize("moved", [False, True], ids=["default", "CLAUDE_CONFIG_DIR"])
def test_claude_code_connects_updates_and_disconnects(host: Host, moved: bool) -> None:
    if moved:
        folder = host.home / "elsewhere"
        host = Host(
            host.platform, host.home, {**host.env, "CLAUDE_CONFIG_DIR": str(folder)},
            host.project_dir, host.which,
        )  # fmt: skip
    adapter = all_adapters()["claude-code"]
    connect("claude-code", host)
    path = adapter.detect(host).path
    assert path is not None
    # The folder is this test's own empty one; trusting it lets `mcp list` start the server.
    state = json.loads(path.read_text())
    state.setdefault("projects", {})[str(host.project_dir)] = {"hasTrustDialogAccepted": True}
    path.write_text(json.dumps(state))
    listing = ask(host, "claude", "mcp", "list")
    assert SERVER_NAME in listing
    assert "Connected" in listing

    changed = server_spec({"FORGE_HOME": str(host.home / "new")})
    plan = adapter.plan(host, changed)
    assert plan.action == "update"
    assert adapter.apply(host, plan).backup is not None
    entry = adapter.detect(host).entry
    assert entry is not None
    assert entry["env"] == {"FORGE_HOME": str(host.home / "new")}

    adapter.apply(host, adapter.plan_removal(host))
    assert not adapter.detect(host).connected
    assert "projects" in json.loads(path.read_text()), "the rest of the file is kept"
