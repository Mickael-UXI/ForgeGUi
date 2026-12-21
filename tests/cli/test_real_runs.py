"""``forge`` as a real process: with Blender, in a real pseudo-terminal, and as an MCP server."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ENTRY = [sys.executable, "-c", "from forge_studio.cli.entry import main; main()"]


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    # An explicit copy: importing bpy changes the C-level environment behind Python's back.
    clean = {k: v for k, v in os.environ.items() if not k.startswith("FORGE_")}
    for name in ("CI", "GITHUB_ACTIONS", "NO_COLOR", "FORCE_COLOR"):
        clean.pop(name, None)
    user = tmp_path / "user"
    user.mkdir()
    return clean | {
        "FORGE_HOME": str(tmp_path / "home"),
        "XDG_CONFIG_HOME": str(tmp_path / "cfg"),
        "HOME": str(user),
        "USERPROFILE": str(user),
    }


def forge(env: dict[str, str], cwd: Path, *args: str) -> dict[str, object]:
    done = subprocess.run(
        [*ENTRY, "--json", *args], env=env, cwd=cwd, capture_output=True, text=True, timeout=180,
        check=False, stdin=subprocess.DEVNULL,
    )  # fmt: skip
    document: dict[str, object] = json.loads(done.stdout)
    assert document["ok"] is (done.returncode == 0), done.stderr
    return document


@pytest.mark.blender
def test_calls_build_one_scene_across_processes(
    env: dict[str, str], tmp_path: Path, launcher: str
) -> None:
    env["FORGE_BLENDER_MODE"] = launcher
    assert forge(env, tmp_path, "call", "create_project", "-a", "name=Demo")["ok"]
    for name in ("Crate", "Lid"):
        made = forge(
            env, tmp_path, "call", "create_3d_object", "-p", "Demo", "-a", "primitive=cube",
            "-a", f"name={name}", "-a", "dimensions=[1, 2, 0.5]",
        )  # fmt: skip
        assert made["ok"], made["error"]
    seen = forge(env, tmp_path, "call", "inspect_scene", "-p", "Demo")
    assert {"Crate", "Lid"} <= {o["name"] for o in seen["data"]["data"]["objects"]}  # type: ignore[index]
    # Without --project the scene is empty, as documented.
    alone = forge(env, tmp_path, "call", "inspect_scene")
    assert "Crate" not in json.dumps(alone["data"])


@pytest.mark.blender
def test_doctor_starts_a_real_worker(env: dict[str, str], tmp_path: Path, launcher: str) -> None:
    env["FORGE_BLENDER_MODE"] = launcher
    data = forge(env, tmp_path, "doctor")["data"]
    statuses = {c["name"]: c["status"] for c in data["checks"]}  # type: ignore[index]
    assert statuses["worker"] == "ok"


@pytest.mark.skipif(sys.platform == "win32", reason="needs a POSIX pseudo-terminal")
def test_a_real_terminal_gets_the_banner_colour_and_prompts(
    env: dict[str, str], tmp_path: Path
) -> None:
    import pty

    def session(*args: str, answers: bytes = b"") -> tuple[int, str]:
        leader, follower = pty.openpty()
        full = env | {"TERM": "xterm-256color", "COLORTERM": "truecolor", "COLUMNS": "100",
                      "PYTHONUTF8": "1"}  # fmt: skip
        process = subprocess.Popen(
            [*ENTRY, *args], env=full, cwd=tmp_path, stdin=follower, stdout=follower,
            stderr=follower, close_fds=True,
        )  # fmt: skip
        os.close(follower)
        if answers:
            os.write(leader, answers)
        chunks: list[bytes] = []
        while True:
            try:
                chunk = os.read(leader, 65536)
            except OSError:  # EIO: the child closed the terminal
                break
            if not chunk:
                break
            chunks.append(chunk)
        os.close(leader)
        return process.wait(timeout=60), b"".join(chunks).decode("utf-8", "replace")

    code, text = session()
    assert code == 0
    assert "█" in text and "\x1b[38;2;" in text, "true-colour gradient banner"
    assert "█" not in session("--plain")[1]

    code, text = session("init", answers=b"mono\nn\n")
    assert code == 4 and "Aborted" in text
    assert not (tmp_path / "cfg").exists(), "declining must not write anything"
    code, text = session("init", answers=b"mono\ny\n")
    assert code == 0, text
    assert "mono" in next((tmp_path / "cfg").rglob("forge.toml")).read_text()


@pytest.mark.parametrize("profile", ["full", "core"])
async def test_forge_serve_speaks_mcp_on_stdio(
    env: dict[str, str], tmp_path: Path, profile: str
) -> None:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    from forge_studio.profiles import tools_in

    params = StdioServerParameters(
        command=ENTRY[0], args=[*ENTRY[1:], "serve", "--profile", profile], env=env, cwd=tmp_path
    )
    # errlog is explicit: its default is whatever sys.stderr was when `mcp` was first imported.
    with (tmp_path / "server.log").open("w") as errlog:
        async with (
            stdio_client(params, errlog=errlog) as (read, write),
            ClientSession(read, write) as session,
        ):
            await session.initialize()
            shown = {t.name for t in (await session.list_tools()).tools}
            assert shown == {t.name for t in tools_in(profile)}
            if profile == "core":
                assert "forge_material_library_list" not in shown
                hidden = {"name": "forge_material_library_list", "arguments": {}}
                result = await session.call_tool("forge_call_tool", hidden)
                assert not result.is_error, result.content


@pytest.mark.skipif(
    sys.platform == "win32" or shutil.which("bash") is None,
    reason="needs bash (on Windows `bash` is the WSL launcher)",
)
@pytest.mark.parametrize(
    ("typed", "expected"),
    [("forge do", {"doctor"}), ("forge theme ", {"list", "preview", "set"})],
)
def test_completion_answers_in_a_real_bash(
    env: dict[str, str], tmp_path: Path, typed: str, expected: set[str]
) -> None:
    wrapper = tmp_path / "bin" / "forge"
    wrapper.parent.mkdir()
    wrapper.write_text(f'#!/bin/sh\nexec {shlex.join(ENTRY)} "$@"\n')
    wrapper.chmod(0o755)
    env = env | {"PATH": f"{wrapper.parent}{os.pathsep}{env['PATH']}"}
    installed = forge(env, tmp_path, "completion", "install", "bash")["data"]
    words = typed.split(" ")
    script = f"""
        {installed["activation_line"]}
        COMP_WORDS=({" ".join(w or "''" for w in words)}); COMP_CWORD={len(words) - 1}
        $(complete -p forge | sed 's/.*-F \\([^ ]*\\).*/\\1/') forge
        printf '%s\\n' "${{COMPREPLY[@]}}"
    """  # type: ignore[index]
    done = subprocess.run(
        ["bash", "--norc", "-c", script], env=env, cwd=tmp_path, capture_output=True, text=True,
        timeout=60, check=False,
    )  # fmt: skip
    assert set(done.stdout.split()) == expected, done.stderr
