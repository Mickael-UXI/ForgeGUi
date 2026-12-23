"""Bringing Blender to a computer without it, from a stand-in of blender.org."""

from __future__ import annotations

import asyncio
import hashlib
import io
import sys
import tarfile
import time
from collections.abc import Iterator
from pathlib import Path
from threading import Thread
from typing import Any

import pytest
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response, StreamingResponse
from starlette.routing import Route

from forge_studio.backends.discovery import parse_version
from forge_studio.errors import StudioError
from forge_studio.studio import blender_setup
from forge_studio.studio.blender_setup import VERSION, BlenderSetup, archive_name
from tests.protocol.test_transports import free_port

NAME = f"blender-{VERSION}-linux-x64.tar.xz"


def archive(script: str = f"#!/bin/sh\necho Blender {VERSION}\n") -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:xz") as tar:
        for name, text, mode in (("blender", script, 0o755), ("license/GPL.txt", "GPL", 0o644)):
            entry = tarfile.TarInfo(f"{NAME.removesuffix('.tar.xz')}/{name}")
            entry.size, entry.mode = len(text), mode
            tar.addfile(entry, io.BytesIO(text.encode()))
    return out.getvalue()


class Site:
    def __init__(self) -> None:
        self.url = ""
        self.file = archive()
        self.sum = hashlib.sha256(self.file).hexdigest()
        self.waits = False
        self.missing = False

    def app(self) -> Starlette:
        async def sums(_: Request) -> Response:
            return PlainTextResponse(f"{'0' * 64}  blender-{VERSION}-other.zip\n{self.sum}  {NAME}\n",
                                     404 if self.missing else 200)  # fmt: skip

        async def file(_: Request) -> Response:
            async def parts() -> Any:
                yield self.file[:100]
                if self.waits:
                    await asyncio.sleep(60)
                yield self.file[100:]

            return StreamingResponse(parts(), headers={"Content-Length": str(len(self.file))})

        series = "/Blender" + VERSION.rpartition(".")[0]
        return Starlette(routes=[Route(f"{series}/blender-{VERSION}.sha256", sums),
                                 Route(f"{series}/{NAME}", file)])  # fmt: skip


@pytest.fixture
def site(monkeypatch: pytest.MonkeyPatch) -> Iterator[Site]:
    monkeypatch.setattr(blender_setup, "archive_name", lambda: NAME)
    if sys.platform == "win32":  # it cannot run the stand-in, a shell script, so its text is read;
        # the `windows` workflow brings and starts the real Blender with the same code
        monkeypatch.setattr(
            blender_setup, "probe_version", lambda at: parse_version(at.read_text())
        )
    found = Site()
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(found.app(), port=port, log_level="error"))
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    found.url = f"http://127.0.0.1:{port}"
    yield found
    server.should_exit = True
    server.force_exit = True
    thread.join(5)


class Watched:
    def __init__(self, home: Path, site: Site) -> None:
        self.said: list[dict[str, Any]] = []
        self.used: list[Path] = []
        self.home = home
        self.setup = BlenderSetup(home, self.said.append, self.use, site.url)

    async def use(self, program: Path) -> None:
        self.used.append(program)

    async def run(self) -> dict[str, Any]:
        self.setup.start()
        await self.setup.wait()
        return self.setup.state()


async def test_blender_is_fetched_checked_and_unpacked(site: Site, tmp_path: Path) -> None:
    watched = Watched(tmp_path, site)
    assert (await watched.run())["phase"] == "idle"
    assert watched.used == [tmp_path / "blender" / VERSION / "blender"]
    assert watched.used[0].is_file() and not (tmp_path / "blender" / "new").exists()
    assert [s["phase"] for s in watched.said][-2:] == ["unpacking", "idle"]
    downloading = [s for s in watched.said if s["phase"] == "downloading"]
    assert downloading[-1]["total"] == len(site.file)
    assert (await watched.run())["phase"] == "idle"  # once more, over the old one


@pytest.mark.parametrize("fault", ["sum", "missing", "broken", "silent"])
async def test_a_bad_file_is_never_used(site: Site, tmp_path: Path, fault: str) -> None:
    if fault == "sum":
        site.sum = "1" * 64
    elif fault == "missing":
        site.missing = True
    else:
        site.file = b"no archive" * 50 if fault == "broken" else archive("#!/bin/sh\nexit 1\n")
        site.sum = hashlib.sha256(site.file).hexdigest()
    watched = Watched(tmp_path, site)
    state = await watched.run()
    said = {"sum": "The downloaded file is damaged.", "missing": "Blender could not be downloaded.",
            "broken": "Blender could not be unpacked.",
            "silent": "Blender does not start on this computer."}  # fmt: skip
    assert state["phase"] == "failed" and state["problem"]["message"] == said[fault]
    assert watched.used == [] and list((tmp_path / "blender").iterdir()) == []


async def test_it_can_be_cancelled(site: Site, tmp_path: Path) -> None:
    site.waits = True
    watched = Watched(tmp_path, site)
    watched.setup.start()
    for _ in range(200):
        if any(s.get("done") for s in watched.said):
            break
        await asyncio.sleep(0.02)
    await watched.setup.cancel()
    assert watched.setup.state()["phase"] == "idle"
    assert watched.used == [] and list((tmp_path / "blender").iterdir()) == []


async def test_a_full_disk_is_said_before_the_download(
    site: Site, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    room = type("Room", (), {"free": 10})()
    monkeypatch.setattr(blender_setup.shutil, "disk_usage", lambda _: room)
    state = await Watched(tmp_path, site).run()
    assert "free space" in state["problem"]["message"]


def test_other_computers_are_sent_to_blenders_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert archive_name("win32", "AMD64") == f"blender-{VERSION}-windows-x64.zip"
    assert archive_name("linux", "x86_64") == NAME
    assert archive_name("darwin", "arm64") is None and archive_name("win32", "ARM64") is None
    monkeypatch.setattr(blender_setup, "archive_name", lambda: None)
    setup = BlenderSetup(tmp_path, lambda _: None, lambda _: asyncio.sleep(0))
    assert setup.state()["possible"] is False
    with pytest.raises(StudioError):
        setup.start()
