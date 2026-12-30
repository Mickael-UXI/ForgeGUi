"""Bringing Blender to a computer that has none.

It comes from blender.org, is compared with the checksum that is published there, and is unpacked
into Forge's own folder. No installer runs and no administrator rights are needed.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import platform
import shutil
import sys
import tarfile
import time
import zipfile
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import httpx2

from forge_studio.backends.discovery import probe_version
from forge_studio.errors import ForgeError, StudioError
from forge_studio.logging_setup import get_logger

log = get_logger("studio.blender_setup")
VERSION = "4.5.0"  # the one that the automatic tests use
SOURCE = "https://download.blender.org/release"
CHUNK = 1 << 20
TELL_EVERY_S = 0.4
ROOM = 5  # the unpacked program and the archive together, in sizes of the archive
WAIT = httpx2.Timeout(30, read=60)


def archive_name(system: str = sys.platform, machine: str = "") -> str | None:
    """The file for this computer, or None where the user has to install Blender."""
    usual = (machine or platform.machine()).lower() in {"amd64", "x86_64"}
    ending = {"win32": "windows-x64.zip", "linux": "linux-x64.tar.xz"}.get(system)
    return f"blender-{VERSION}-{ending}" if usual and ending else None


def _unpack(archive: Path, into: Path) -> None:
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as pack:
            pack.extractall(into)  # noqa: S202 - zipfile keeps every name inside the folder
    else:
        with tarfile.open(archive) as tar:
            tar.extractall(into, filter="data")


def move_folder(source: Path, target: Path) -> None:
    """A virus scanner may hold a new folder for a moment."""
    for wait in (0.5, 1, 2, 4):
        with contextlib.suppress(PermissionError):
            source.rename(target)
            return
        time.sleep(wait)
    source.rename(target)


class BlenderSetup:
    """One at a time. `tell` hears of every step, `use` gets the finished program."""

    def __init__(
        self,
        home: Path,
        tell: Callable[[dict[str, Any]], None],
        use: Callable[[Path], Awaitable[None]],
        source: str = SOURCE,
    ) -> None:
        self._folder = home / "blender"
        self._tell = tell
        self._use = use
        self._source = source
        self._name = archive_name()
        self._task: asyncio.Task[None] | None = None
        self._now: dict[str, Any] = {"phase": "idle"}

    def state(self) -> dict[str, Any]:
        """phase: idle, downloading, unpacking or failed."""
        return {"possible": self._name is not None, "version": VERSION, **self._now}

    def _say(self, phase: str, **more: Any) -> None:
        self._now = {"phase": phase, **more}
        self._tell(self.state())

    def start(self) -> None:
        if self._name is None:
            raise StudioError(
                "Forge Studio cannot install Blender on this computer.",
                hint="Install it from blender.org, then choose “Look again”.",
            )
        if self._task is None or self._task.done():
            self._say("downloading", done=0, total=0)
            self._task = asyncio.create_task(self._run(self._name))

    async def wait(self) -> None:
        if self._task is not None:
            await asyncio.wait([self._task])

    async def cancel(self) -> None:
        if self._task is not None and not self._task.done():
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)

    async def _run(self, name: str) -> None:
        work = self._folder / "new"
        try:
            await asyncio.to_thread(shutil.rmtree, work, ignore_errors=True)
            work.mkdir(parents=True)
            await self._download(name, work / name)
            self._say("unpacking")
            program = await asyncio.to_thread(self._install, name, work)
            await self._use(program)
            self._say("idle")
        except asyncio.CancelledError:
            self._say("idle")
            raise
        except ForgeError as exc:
            self._fail(exc.message, exc.hint)
        except httpx2.HTTPError as exc:
            log.warning("Blender could not be downloaded: %s", type(exc).__name__)
            self._fail("Blender could not be downloaded.",
                       "Look at your connection and try again, or install it from blender.org.")  # fmt: skip
        except (OSError, zipfile.BadZipFile, tarfile.TarError) as exc:
            log.warning("Blender could not be unpacked: %s", exc)
            self._fail("Blender could not be unpacked.",
                       "Look at the free space on the disk and try again.")  # fmt: skip
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def _fail(self, message: str, hint: str | None) -> None:
        self._say("failed", problem={"message": message, "hint": hint})

    async def _download(self, name: str, target: Path) -> None:
        series = "Blender" + VERSION.rpartition(".")[0]
        async with httpx2.AsyncClient(
            timeout=WAIT, follow_redirects=True, headers={"User-Agent": "forge-studio"}
        ) as http:
            sums = await http.get(f"{self._source}/{series}/blender-{VERSION}.sha256")
            sums.raise_for_status()
            lines = (line.split() for line in sums.text.splitlines())
            wanted = next((line[0].lower() for line in lines if line[1:] == [name]), None)
            if wanted is None:
                raise StudioError("Blender could not be downloaded.",
                                  hint="Install it from blender.org, then choose “Look again”.")  # fmt: skip
            found = hashlib.sha256()
            async with http.stream("GET", f"{self._source}/{series}/{name}") as answer:
                answer.raise_for_status()
                total = int(answer.headers.get("content-length") or 0)
                if shutil.disk_usage(target.parent).free < total * ROOM:
                    raise StudioError("There is not enough free space for Blender.",
                                      hint="It needs about 2 GB. Free some space and try again.")  # fmt: skip
                done, told = 0, 0.0
                with target.open("wb") as file:
                    async for part in answer.aiter_bytes(CHUNK):
                        await asyncio.to_thread(file.write, part)
                        found.update(part)
                        done += len(part)
                        if time.monotonic() - told > TELL_EVERY_S:
                            told = time.monotonic()
                            self._say("downloading", done=done, total=total)
        if found.hexdigest() != wanted:
            raise StudioError("The downloaded file is damaged.",
                              hint="It was deleted. Try again in a moment.")  # fmt: skip

    def _install(self, name: str, work: Path) -> Path:
        _unpack(work / name, work / "files")
        top = next((work / "files").iterdir())
        program = "blender.exe" if name.endswith(".zip") else "blender"
        if probe_version(top / program) is None:
            raise StudioError("Blender does not start on this computer.",
                              hint="It needs a 64-bit system and a graphics driver of the last "
                              "years. Its own page says more.")  # fmt: skip
        target = self._folder / VERSION
        shutil.rmtree(target, ignore_errors=True)
        move_folder(top, target)
        return target / program
