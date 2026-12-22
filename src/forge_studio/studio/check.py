"""The check of a goal: one program that the user names, such as ``npm test``.

Only the user can type it. Agents see what it printed, and have no way to choose or change it. It
runs without a shell, in the code folder that is open, and without the keys of this app's accounts.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import shlex
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from forge_studio.errors import StudioError
from forge_studio.outside import outside_program
from forge_studio.studio.accounts.claude_code import child_environment, no_window
from forge_studio.studio.providers import PROVIDERS

MAX_SECONDS = 600
KEPT_CHARS = 6000
_SHELL = {"&&", "||", "|", ";", "&", ">", ">>", "<", "2>", "2>&1"}
_SECRETS = {"ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY"} | {
    p.variable for p in PROVIDERS.values() if p.variable
}


@dataclass(frozen=True)
class Checked:
    ok: bool
    summary: str
    output: str = ""


def take_apart(command: str) -> list[str]:
    """The program and its arguments. Says what is wrong with the command, if something is."""
    try:
        words = shlex.split(command, posix=os.name != "nt")
    except ValueError as exc:
        raise StudioError("The check command has a quote that is not closed.") from exc
    if os.name == "nt":
        words = [w[1:-1] if len(w) > 1 and w[0] == w[-1] and w[0] in "\"'" else w for w in words]
    if not words:
        raise StudioError("The check command is empty.")
    if _SHELL & set(words):
        raise StudioError(
            "The check is one program with its arguments.",
            hint="Without && | ; or >. Put several steps into a script of your project.",
        )
    return words


async def run_check(command: str, folder: Path, seconds: float = MAX_SECONDS) -> Checked:
    words = take_apart(command)
    environment = {k: v for k, v in child_environment().items() if k not in _SECRETS}
    program = shutil.which(words[0], path=environment.get("PATH"))
    if program is None:
        inside = (folder / words[0]).resolve()
        if not inside.is_file() or not inside.is_relative_to(folder):
            return Checked(False, f"There is no program {words[0]}.")
        program = str(inside)
    started = time.monotonic()
    try:
        with outside_program():
            process = await asyncio.create_subprocess_exec(
                program, *words[1:], cwd=folder, env=environment,
                stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                start_new_session=True, **no_window(),  # Windows has none, and ignores it
            )  # fmt: skip
    except OSError as exc:
        return Checked(False, f"{words[0]} could not be started: {exc.strerror or exc}.")
    assert process.stdout is not None
    kept = bytearray()

    async def read(stream: asyncio.StreamReader) -> None:
        while piece := await stream.read(65536):
            kept.extend(piece)
            del kept[: -KEPT_CHARS * 4]

    ended = False
    try:
        async with asyncio.timeout(seconds):
            await read(process.stdout)
            await process.wait()
        ended = True
    except TimeoutError:
        pass
    finally:
        if not ended:
            await _end(process)
    output = kept.decode("utf-8", "replace")[-KEPT_CHARS:].strip()
    if not ended:
        return Checked(False, f"{command} was stopped after {seconds:g} seconds.", output)
    took = time.monotonic() - started
    if process.returncode == 0:
        return Checked(True, f"{command} passed in {took:.1f} s.", output)
    return Checked(False, f"{command} failed with code {process.returncode}.", output)


async def _end(process: asyncio.subprocess.Process) -> None:
    """The program and everything that it started."""
    if process.returncode is not None:
        return
    with contextlib.suppress(ProcessLookupError, PermissionError, OSError):
        if sys.platform == "win32":
            tool = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "taskkill.exe"
            subprocess.run(  # noqa: ASYNC221, S603 - it takes a moment, and only here
                [str(tool), "/T", "/F", "/PID", str(process.pid)],
                capture_output=True, check=False, **no_window(),
            )  # fmt: skip
        else:
            os.killpg(process.pid, signal.SIGKILL)
    with contextlib.suppress(ProcessLookupError):
        process.kill()
    await process.wait()
