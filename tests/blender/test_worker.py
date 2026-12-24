"""The real worker process: lifecycle, protocol authentication, sandboxing, crash recovery."""

from __future__ import annotations

import asyncio
import json
import os
import socket
from pathlib import Path

import pytest

from forge_studio import errors
from forge_studio.backends.headless import HeadlessBackend
from forge_studio.context import AppContext
from tests.conftest import make_settings
from tests.helpers import call

pytestmark = pytest.mark.blender


@pytest.fixture
async def backend(forge_home: Path, launcher: str):  # type: ignore[no-untyped-def]
    settings = make_settings(forge_home, launcher)
    be = HeadlessBackend(settings, allowed_roots=lambda: [str(forge_home)])
    yield be
    await be.stop()


async def test_start_ping_info_and_empty_scene(backend: HeadlessBackend) -> None:
    assert not backend.info().running
    await backend.start()
    info = backend.info()
    assert info.running and info.pid and info.blender_version
    assert info.kind in {"headless-blender-binary", "headless-bpy-module"}
    pong = await backend.ping()
    assert pong["responsive"] is True and pong["rtt_ms"] < 2000
    # A bare backend has no project hooks, so it starts with Blender's factory scene...
    assert (await backend.execute("scene.info", {})).data["objects"] == 3
    # ...and scene.reset gives the clean slate that ProjectService applies on every fresh worker.
    await backend.execute("scene.reset", {})
    assert (await backend.execute("scene.info", {})).data["objects"] == 0


async def test_app_level_scene_starts_empty(app: AppContext) -> None:
    result = await call(app, "forge_inspect_scene")
    assert result.ok and result.data.totals.objects == 0


async def test_start_is_idempotent_and_stop_releases_the_process(backend: HeadlessBackend) -> None:
    await backend.start()
    pid = backend.info().pid
    await backend.start()
    assert backend.info().pid == pid
    await backend.stop()
    assert not backend.info().running
    await backend.stop()  # idempotent
    await backend.start()  # and restartable
    assert backend.info().pid != pid


# Every command the worker may run. Each one takes validated data and does a fixed job; none takes
# code, an expression or a command line. Adding one means reading it for that property first.
REVIEWED_COMMANDS = {
    "animation.character", "animation.keyframes", "animation.list", "animation.manage", "animation.motion", "animation.read",
    "animation.object", "character.add_rig", "character.create", "props.create",
    "creature.build", "creature.ready", "props.blocks",
    "world.map", "world.parts", "world.scatter", "world.terrain",
    "bake.run",
    "export.asset", "export.verify_roundtrip",
    "parts.build",
    "inspect.mesh", "inspect.objects", "inspect.scene",
    "materials.apply", "materials.assign_texture", "materials.create_pbr",
    "materials.create_procedural", "materials.export_graph", "materials.import_graph",
    "materials.inspect", "materials.preview", "materials.set_resolution",
    "modeling.apply_transforms", "modeling.boolean", "modeling.cleanup",
    "modeling.create_primitive", "modeling.delete_objects", "modeling.duplicate",
    "modeling.edit_mesh", "modeling.join", "modeling.modifier", "modeling.object_counts",
    "modeling.separate", "modeling.set_pivot", "modeling.shading",
    "modeling.transform_objects",
    "qc.collect",
    "import.model", "render.preview", "video.edit", "video.look", "video.shot",
    "scene.info", "scene.open_blend", "scene.reset", "scene.save_blend",
    "uv.generate", "uv.inspect", "uv.manage",
}  # fmt: skip


async def test_command_surface_has_no_code_execution(backend: HeadlessBackend) -> None:
    await backend.start()
    commands = set(backend.info().commands)
    assert commands == REVIEWED_COMMANDS, (
        "adding a worker command must be a conscious, reviewed change: "
        f"unreviewed={sorted(commands - REVIEWED_COMMANDS)} "
        f"missing={sorted(REVIEWED_COMMANDS - commands)}"
    )
    for name in commands:
        assert not any(
            bad in name for bad in ("exec", "eval", "script", "shell", "python", "run_code")
        ), name


async def test_unknown_command_is_a_structured_error(backend: HeadlessBackend) -> None:
    await backend.start()
    with pytest.raises(errors.UnknownCommand):
        await backend.execute("os.system", {"cmd": "id"})
    assert (await backend.ping())["responsive"] is True, "worker survives bad requests"


async def test_invalid_params_are_rejected_by_the_worker(backend: HeadlessBackend) -> None:
    await backend.start()
    with pytest.raises(errors.ForgeError) as info:
        await backend.execute(
            "modeling.create_primitive", {"primitive": "cube", "dimensions": "huge"}
        )
    assert info.value.code in {"VALIDATION_ERROR", "COMMAND_FAILED"}
    assert (await backend.execute("scene.info", {})).data["objects"] == 3  # nothing was created


async def test_worker_refuses_paths_outside_allowed_roots(
    backend: HeadlessBackend, tmp_path: Path
) -> None:
    await backend.start()
    outside = tmp_path / "outside" / "evil.blend"
    outside.parent.mkdir()
    with pytest.raises(errors.ForgeError) as info:
        await backend.execute("scene.save_blend", {"path": str(outside)})
    assert info.value.code == "PATH_NOT_ALLOWED"
    assert not outside.exists()
    with pytest.raises(errors.ForgeError) as info:
        await backend.execute("scene.open_blend", {"path": "/etc/passwd"})
    assert info.value.code in {"PATH_NOT_ALLOWED", "NOT_FOUND"}


async def test_blender_autoexec_is_disabled(backend: HeadlessBackend) -> None:
    """A malicious .blend must not be able to run its embedded scripts."""
    await backend.start()
    info = await backend.execute("scene.info", {})
    assert info.data.get("autoexec") is False or info.data.get("autoexec") is None
    proc_flags = Path(f"/proc/{backend.info().pid}/cmdline")
    if proc_flags.exists() and backend.launch_spec().mode == "blender_binary":
        assert b"--disable-autoexec" in proc_flags.read_bytes()


async def test_worker_rejects_connections_without_the_token(backend: HeadlessBackend) -> None:
    """The listener is loopback-only and a wrong one-time token is dropped."""
    await backend.start()
    server = backend._server
    assert server is not None
    host, port = server.sockets[0].getsockname()[:2]
    assert host == "127.0.0.1"

    def probe() -> bytes:
        with socket.create_connection((host, port), timeout=5) as sock:
            body = json.dumps(
                {"jsonrpc": "2.0", "id": 1, "method": "rpc.hello", "params": {"token": "guess"}}
            )
            sock.sendall(len(body).to_bytes(4, "big") + body.encode())
            sock.settimeout(5)
            return sock.recv(16)  # b"" = closed without answering

    assert await asyncio.to_thread(probe) == b""
    assert (await backend.ping())["responsive"] is True


@pytest.mark.skipif(os.name == "nt", reason="uses POSIX process groups")
async def test_crash_is_reported_then_worker_restarts_cleanly(backend: HeadlessBackend) -> None:
    await backend.start()
    first_pid = backend.info().pid
    backend.kill_for_test()
    await asyncio.sleep(0.5)
    result = await backend.execute("scene.info", {})  # transparently restarts
    assert "objects" in result.data
    assert backend.info().pid != first_pid and backend.info().restarts >= 1
    assert (await backend.ping())["responsive"] is True


async def test_command_timeout_kills_and_recovers(backend: HeadlessBackend) -> None:
    await backend.start()
    # A render with absurd settings cannot finish in 0.05 s: the supervisor must give up,
    # kill the worker, raise WorkerTimeout and still serve the next command.
    with pytest.raises(errors.WorkerTimeout):
        await backend.execute("scene.info", {}, timeout_s=0.0001)
    assert "objects" in (await backend.execute("scene.info", {})).data


async def test_unsaved_work_is_restored_after_a_worker_crash(
    forge_home: Path, launcher: str
) -> None:
    """Autosave + restart hook: a killed worker comes back with the scene intact."""
    app = AppContext(make_settings(forge_home, launcher, worker={"autosave_min_interval_s": 0}))
    try:
        assert (await call(app, "forge_create_project", name="crashy")).ok
        assert (await call(app, "forge_create_3d_object", primitive="cube", name="Survivor")).ok
        await asyncio.sleep(0.3)  # let the autosave land
        app.backend.kill_for_test()  # type: ignore[attr-defined]
        await asyncio.sleep(0.5)
        result = await call(app, "forge_inspect_scene")
        assert result.ok, result.summary
        assert [o.name for o in result.data.objects] == ["Survivor"]
    finally:
        await app.aclose()
