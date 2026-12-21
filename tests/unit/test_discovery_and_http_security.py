from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Any

import pytest

from forge_studio.backends.discovery import (
    find_blender_executable,
    parse_version,
    resolve_launch,
    standard_locations,
)
from forge_studio.config import HttpSettings
from forge_studio.errors import BlenderNotFound, ConfigError
from forge_studio.mcp_adapter.http_security import BearerAuthMiddleware, is_loopback, validate_bind
from tests.conftest import make_settings


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Blender 4.2.3 LTS\n\tbuild date: x", (4, 2, 3)),
        ("Blender 5.0\n", (5, 0, 0)),
        ("Blender 4.0.2\nBlender 4.0.2\n", (4, 0, 2)),
        ("garbage", None),
        ("", None),
    ],
)
def test_parse_version(text: str, expected: tuple[int, int, int] | None) -> None:
    assert parse_version(text) == expected


def test_standard_locations_per_platform() -> None:
    win = standard_locations("win32", {"ProgramFiles": r"D:\PF", "USERPROFILE": r"C:\Users\a"})
    assert any(p.startswith(r"D:\PF\Blender Foundation\Blender*") for p in win)
    assert all(p.endswith("blender.exe") for p in win)
    mac = standard_locations("darwin", {"HOME": "/Users/a"})
    assert "/Applications/Blender.app/Contents/MacOS/Blender" in mac
    linux = standard_locations("linux", {"HOME": "/home/a"})
    assert "/usr/bin/blender" in linux and "/snap/bin/blender" in linux
    assert any(p.startswith("/home/a/") for p in linux)


def _fake_blender(directory: Path, version: str = "4.2.0") -> Path:
    exe = directory / "blender"
    exe.write_text(f"#!/bin/sh\necho 'Blender {version}'\n")
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    return exe


@pytest.mark.skipif(os.name == "nt", reason="uses a shell script as a fake executable")
def test_launch_spec_for_a_binary_is_a_fixed_argv_with_safe_flags(tmp_path: Path) -> None:
    exe = _fake_blender(tmp_path)
    settings = make_settings(tmp_path, "binary", blender={"mode": "binary", "path": str(exe)})
    spec = resolve_launch(settings)
    assert spec.mode == "blender_binary" and spec.version == (4, 2, 0)
    assert spec.argv[0] == str(exe.resolve())
    for flag in ("--background", "--factory-startup", "--disable-autoexec", "-noaudio"):
        assert flag in spec.argv, flag
    assert spec.argv[spec.argv.index("--python") + 1].endswith("forge_worker.py")
    assert all(isinstance(a, str) for a in spec.argv)  # a list, never a shell string
    assert spec.notes == []


@pytest.mark.skipif(os.name == "nt", reason="uses a shell script as a fake executable")
def test_old_blender_gets_a_warning_note(tmp_path: Path) -> None:
    exe = _fake_blender(tmp_path, "4.0.2")
    spec = resolve_launch(
        make_settings(tmp_path, "binary", blender={"mode": "binary", "path": str(exe)})
    )
    assert spec.notes and "older than the tested range" in spec.notes[0]


@pytest.mark.skipif(os.name == "nt", reason="uses a shell script as a fake executable")
def test_launch_prefix_is_prepended_for_operators(tmp_path: Path) -> None:
    exe = _fake_blender(tmp_path)
    settings = make_settings(
        tmp_path, "binary", blender={"mode": "binary", "path": str(exe)},
        worker={"launch_prefix": ["xvfb-run", "-a"]},
    )  # fmt: skip
    assert resolve_launch(settings).argv[:3] == ["xvfb-run", "-a", str(exe.resolve())]


def test_configured_path_must_exist(tmp_path: Path) -> None:
    settings = make_settings(
        tmp_path, "binary", blender={"mode": "binary", "path": str(tmp_path / "nope")}
    )
    with pytest.raises(ConfigError, match="does not point to a file"):
        find_blender_executable(settings)


def test_forced_modes_never_fall_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """With both launchers 'available', a forced mode must use only its own."""
    from forge_studio.backends import discovery

    fake_exe = tmp_path / "blender"
    fake_exe.write_text("")
    monkeypatch.setattr(discovery, "bpy_interpreter", lambda _s: (Path("/py"), "test"))
    monkeypatch.setattr(discovery, "find_blender_executable", lambda _s, env=None: None)
    with pytest.raises(BlenderNotFound) as info:  # binary forced, only bpy present
        resolve_launch(make_settings(tmp_path, "binary", blender={"mode": "binary"}))
    assert "forced to 'binary'" in info.value.message

    monkeypatch.setattr(discovery, "bpy_interpreter", lambda _s: None)
    monkeypatch.setattr(
        discovery, "find_blender_executable", lambda _s, env=None: (fake_exe, "test")
    )
    with pytest.raises(BlenderNotFound) as info:  # bpy forced, only a binary present
        resolve_launch(make_settings(tmp_path, "bpy", blender={"mode": "bpy"}), probe=False)
    assert "forced to 'bpy'" in info.value.message


def test_auto_mode_prefers_the_binary_and_falls_back_to_bpy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from forge_studio.backends import discovery

    exe = tmp_path / "blender"
    exe.write_text("")
    monkeypatch.setattr(discovery, "bpy_interpreter", lambda _s: (Path("/py"), "test"))
    monkeypatch.setattr(discovery, "find_blender_executable", lambda _s, env=None: (exe, "PATH"))
    assert resolve_launch(make_settings(tmp_path), probe=False).mode == "blender_binary"
    monkeypatch.setattr(discovery, "find_blender_executable", lambda _s, env=None: None)
    spec = resolve_launch(make_settings(tmp_path))
    assert (
        spec.mode == "bpy_module"
        and Path(spec.argv[0]) == Path("/py")
        and spec.argv[-1].endswith("forge_worker.py")
    )


# ---- HTTP bind policy and bearer auth ---------------------------------------------------


@pytest.mark.parametrize(
    ("host", "expected"),
    [("127.0.0.1", True), ("localhost", True), ("::1", True), ("[::1]", True), ("127.5.5.5", True),
     ("0.0.0.0", False), ("::", False), ("192.168.1.10", False), ("example.com", False), ("", False)],
)  # fmt: skip
def test_is_loopback(host: str, expected: bool) -> None:
    assert is_loopback(host) is expected


def test_bind_policy() -> None:
    validate_bind(HttpSettings(host="127.0.0.1"))
    validate_bind(HttpSettings(host="127.0.0.1", token="t"))
    with pytest.raises(ConfigError, match="non-loopback"):
        validate_bind(HttpSettings(host="0.0.0.0"))
    with pytest.raises(ConfigError, match="without an auth token"):
        validate_bind(HttpSettings(host="0.0.0.0", allow_remote=True))
    validate_bind(HttpSettings(host="0.0.0.0", allow_remote=True, token="long-random-token"))


async def _call(
    middleware: BearerAuthMiddleware, headers: list[tuple[bytes, bytes]]
) -> tuple[int, bool]:
    sent: list[dict[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    await middleware({"type": "http", "headers": headers}, receive, send)
    start = next(m for m in sent if m["type"] == "http.response.start")
    return start["status"], any(m.get("body") == b"reached-app" for m in sent)


async def test_bearer_auth_middleware() -> None:
    async def app(scope: Any, receive: Any, send: Any) -> None:
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"reached-app"})

    mw = BearerAuthMiddleware(app, "s3cret")
    assert await _call(mw, []) == (401, False)
    assert await _call(mw, [(b"authorization", b"Bearer wrong")]) == (401, False)
    assert await _call(mw, [(b"authorization", b"s3cret")]) == (401, False)  # no scheme
    assert await _call(mw, [(b"authorization", b"Basic s3cret")]) == (401, False)
    assert await _call(mw, [(b"authorization", b"Bearer s3cret")]) == (200, True)
    assert await _call(mw, [(b"authorization", b"bearer s3cret")]) == (200, True)


async def test_lifespan_scope_passes_through_without_auth() -> None:
    seen: list[str] = []

    async def app(scope: Any, receive: Any, send: Any) -> None:
        seen.append(scope["type"])

    await BearerAuthMiddleware(app, "t")({"type": "lifespan"}, None, None)  # type: ignore[arg-type]
    assert seen == ["lifespan"]


def test_middleware_refuses_an_empty_token() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        BearerAuthMiddleware(lambda *_a: None, "")
