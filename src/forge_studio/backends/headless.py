"""Headless Blender worker supervised by the server (Backend A, the default).

Lifecycle: ``start`` opens a loopback listener on an ephemeral port, spawns the worker with a
fixed argv and a one-time token, and waits for the worker to connect back and authenticate.
``execute`` serialises commands (one worker == one command at a time), enforces timeouts and
cancellation (cooperative first, then kill) and, if the worker died, transparently starts a new
one and runs the registered restart hooks so state can be restored from the last autosave.
"""

from __future__ import annotations

import asyncio
import atexit
import collections
import contextlib
import hmac
import json
import os
import secrets
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from typing import Any

import anyio

from forge_studio import errors
from forge_studio.backends.base import (
    BackendInfo,
    BlenderBackend,
    CommandResult,
    ProgressCallback,
    RestartHook,
)
from forge_studio.backends.discovery import LaunchSpec, resolve_launch
from forge_studio.backends.rpc import FrameError, read_frame, write_frame
from forge_studio.config import ForgeSettings
from forge_studio.logging_setup import get_logger
from forge_studio.outside import outside_program

log = get_logger("backends.headless")

_SECRET_ENV = ("TOKEN", "SECRET", "PASSWORD", "API_KEY", "APIKEY", "CREDENTIAL")
_FORGE_CODE_TO_ERROR: dict[str, type[errors.ForgeError]] = {
    "VALIDATION_ERROR": errors.ValidationFailed,
    "UNKNOWN_COMMAND": errors.UnknownCommand,
    "OBJECT_NOT_FOUND": errors.ObjectNotFound,
    "MATERIAL_NOT_FOUND": errors.MaterialNotFound,
    "MATERIAL_EXISTS": errors.MaterialExists,
    "TEXTURE_NOT_FOUND": errors.TextureNotFound,
    "UV_MISSING": errors.UvMissing,
    "PATH_NOT_ALLOWED": errors.PathNotAllowed,
    "JOB_CANCELLED": errors.JobCancelled,
    "UNSUPPORTED_FORMAT": errors.UnsupportedFormat,
    "UNSUPPORTED_FEATURE": errors.UnsupportedFeature,
    "LIMIT_EXCEEDED": errors.LimitExceeded,
}


class _Pending:
    __slots__ = ("future", "on_progress")

    def __init__(
        self, future: asyncio.Future[dict[str, Any]], on_progress: ProgressCallback | None
    ):
        self.future = future
        self.on_progress = on_progress
        # An abandoned request (cancelled/timed out) may fail later; never log that as a leak.
        future.add_done_callback(lambda f: f.cancelled() or f.exception())


def _child_env(extra: dict[str, str]) -> dict[str, str]:
    """Pass the parent environment to the worker minus anything that looks like a secret."""
    env = {k: v for k, v in os.environ.items() if not any(m in k.upper() for m in _SECRET_ENV)}
    env.update(extra)
    env.setdefault("PYTHONUNBUFFERED", "1")
    return env


class HeadlessBackend(BlenderBackend):
    def __init__(
        self,
        settings: ForgeSettings,
        allowed_roots: Callable[[], list[str]],
        launch: LaunchSpec | None = None,
    ) -> None:
        self._settings = settings
        self._allowed_roots = allowed_roots
        self._launch = launch
        self._proc: asyncio.subprocess.Process | None = None
        self._server: asyncio.Server | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._tasks: list[asyncio.Task[None]] = []
        self._hello: asyncio.Future[dict[str, Any]] | None = None
        self._token = ""
        self._pending: dict[int, _Pending] = {}
        self._next_id = 0
        self._start_lock = asyncio.Lock()
        self._exec_lock = asyncio.Lock()
        self._hooks: list[RestartHook] = []
        self._stderr_tail: collections.deque[str] = collections.deque(maxlen=60)
        self._worker_info: dict[str, Any] = {}
        self._commands: list[str] = []
        self._started_at: float | None = None
        self._generation = 0  # number of workers started so far
        self._max_frame = settings.worker.max_frame_mb * 1024 * 1024
        self._stopping = False
        atexit.register(self._atexit_kill)

    # ---- BlenderBackend interface -------------------------------------------------------

    def add_restart_hook(self, hook: RestartHook) -> None:
        self._hooks.append(hook)

    def info(self) -> BackendInfo:
        version = self._worker_info.get("blender_version")
        return BackendInfo(
            kind=f"headless-{self._worker_info.get('mode', 'unstarted').replace('_', '-')}",
            running=self._alive(),
            pid=self._proc.pid if self._proc and self._alive() else None,
            blender_version=tuple(version) if version else None,
            blender_version_string=self._worker_info.get("blender_version_string"),
            python=self._worker_info.get("python"),
            commands=list(self._commands),
            restarts=max(0, self._generation - 1),
            uptime_s=round(time.time() - self._started_at, 1)
            if self._started_at and self._alive()
            else None,
        )

    def launch_spec(self) -> LaunchSpec:
        if self._launch is None:
            self._launch = resolve_launch(self._settings)
        return self._launch

    def look_again(self) -> None:
        self._launch = None

    async def start(self) -> None:
        # Lock order is always exec_lock -> start_lock (see execute_locked/_ensure_running).
        async with self._exec_lock, self._start_lock:
            await self._start_locked()

    async def stop(self) -> None:
        self._stopping = True
        try:
            if self._writer is not None and self._alive():
                with contextlib.suppress(Exception):
                    _, bye = await self._send_request("rpc.shutdown", {}, None)
                    await asyncio.wait_for(bye, timeout=1.0)
            await self._terminate(grace=self._settings.worker.shutdown_grace_s)
        finally:
            self._stopping = False

    async def ping(self) -> dict[str, Any]:
        if not self._alive() or self._writer is None:
            return {"running": False}
        loop = asyncio.get_running_loop()
        _, future = await self._send_request("rpc.ping", {}, None)
        started = loop.time()
        try:
            result = await asyncio.wait_for(future, timeout=5.0)
        except (TimeoutError, errors.WorkerCrashed):
            return {"running": True, "responsive": False}
        body = result.get("result", {})
        return {
            "running": True,
            "responsive": True,
            "rtt_ms": round((loop.time() - started) * 1000, 2),
            **body,
        }

    async def execute(
        self,
        command: str,
        params: dict[str, Any] | None = None,
        *,
        timeout_s: float | None = None,
        on_progress: ProgressCallback | None = None,
    ) -> CommandResult:
        async with self._exec_lock:
            return await self.execute_locked(
                command, params, timeout_s=timeout_s, on_progress=on_progress
            )

    # ---- command execution ----------------------------------------------------------------

    async def execute_locked(
        self,
        command: str,
        params: dict[str, Any] | None = None,
        *,
        timeout_s: float | None = None,
        on_progress: ProgressCallback | None = None,
        during_start: bool = False,
    ) -> CommandResult:
        """Execute assuming the caller holds ``_exec_lock``.

        Restart hooks call this with ``during_start=True``: the worker is already connected and
        asking for a (re)start again would recurse.
        """
        if not during_start:
            await self._ensure_running()
        timeout = timeout_s if timeout_s is not None else self._settings.worker.command_timeout_s
        request_id, future = await self._send_request(command, params or {}, on_progress)
        try:
            payload = await asyncio.wait_for(asyncio.shield(future), timeout=timeout)
        except TimeoutError:
            log.warning("command %s timed out after %.0fs; stopping worker", command, timeout)
            await self._abort_inflight(request_id, future)
            raise errors.WorkerTimeout(
                f"Blender command '{command}' did not finish within {timeout:.0f}s.",
                details={"command": command, "timeout_s": timeout},
            ) from None
        except asyncio.CancelledError:
            await self._abort_inflight(request_id, future)
            raise
        return self._parse_payload(command, payload)

    def _parse_payload(self, command: str, payload: dict[str, Any]) -> CommandResult:
        if "error" in payload:
            err = payload["error"]
            data = dict(err.get("data") or {})
            forge_code = data.pop("forge_code", "COMMAND_FAILED")
            trace = data.pop("traceback", None)
            if trace:
                log.error("blender command %s failed:\n%s", command, trace)
            cls = _FORGE_CODE_TO_ERROR.get(forge_code, errors.CommandFailed)
            raise cls(
                str(err.get("message", "command failed")), details={"command": command, **data}
            )
        result = payload["result"]
        return CommandResult(
            command=command,
            data=result.get("data", {}),
            warnings=list(result.get("warnings", [])),
            metrics=dict(result.get("metrics", {})),
            artifacts=list(result.get("artifacts", [])),
            command_version=int(result.get("command_version", 1)),
        )

    async def _abort_inflight(
        self, request_id: int, future: asyncio.Future[dict[str, Any]]
    ) -> None:
        """Stop a command in the worker, however often the caller is cancelled meanwhile.

        A worker left running would hold up every later command. A caller is often cancelled more
        than once: a server that stops cancels a job that a closed request cancelled already, and
        anyio repeats its cancellation at every await.
        """
        stop = asyncio.ensure_future(self._stop_command(request_id, future))
        cancelled: asyncio.CancelledError | None = None
        with anyio.CancelScope(shield=True):
            while not stop.done():
                try:
                    await asyncio.shield(stop)
                except asyncio.CancelledError as exc:
                    cancelled = exc
        if cancelled is not None:
            raise cancelled
        stop.result()

    async def _stop_command(self, request_id: int, future: asyncio.Future[dict[str, Any]]) -> None:
        """Ask nicely (cooperative cancel); kill the worker if it does not stop in time."""
        grace = self._settings.worker.cancel_grace_s
        if self._alive() and self._writer is not None:
            with contextlib.suppress(Exception):
                await self._send_request("rpc.cancel", {"id": request_id}, None)
            done, _ = await asyncio.wait({future}, timeout=grace)
            if done:
                return
        log.warning("worker did not stop within %.1fs of cancellation; killing it", grace)
        await self._terminate(grace=0.0)

    # ---- worker lifecycle -------------------------------------------------------------------

    def _alive(self) -> bool:
        return (
            self._proc is not None
            and self._proc.returncode is None
            and self._writer is not None
            and not self._writer.is_closing()
        )

    async def _ensure_running(self) -> None:
        if self._alive():
            return
        async with self._start_lock:
            if not self._alive():
                await self._start_locked()

    async def _start_locked(self) -> None:
        if self._alive():
            return
        await self._terminate(grace=0.0)  # clean up any half-dead predecessor
        spec = self.launch_spec()
        self._token = secrets.token_urlsafe(32)
        hello_future: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self._hello = hello_future
        self._stderr_tail.clear()
        self._server = await asyncio.start_server(self._on_connect, "127.0.0.1", 0)
        port = self._server.sockets[0].getsockname()[1]
        env = _child_env(
            {
                "FORGE_WORKER_PORT": str(port),
                "FORGE_WORKER_TOKEN": self._token,
                "FORGE_WORKER_MAX_FRAME": str(self._max_frame),
                "FORGE_ALLOWED_ROOTS": json.dumps(self._allowed_roots()),
            }
        )
        popen_kwargs: dict[str, Any] = {}
        if sys.platform == "win32":
            popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            popen_kwargs["start_new_session"] = True  # own process group => clean tree kill
        log.info("starting Blender worker (%s) via %s", spec.mode, spec.executable)
        try:
            with outside_program():
                self._proc = await asyncio.create_subprocess_exec(
                    *spec.argv,
                    stdin=asyncio.subprocess.DEVNULL,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    env=env,
                    **popen_kwargs,
                )
        except OSError as exc:
            await self._close_listener()
            raise errors.WorkerStartFailed(
                f"Could not launch Blender: {exc}", details={"executable": str(spec.executable)}
            ) from exc
        self._tasks = [
            asyncio.create_task(self._drain(self._proc.stdout, "stdout")),
            asyncio.create_task(self._drain(self._proc.stderr, "stderr")),
        ]
        proc = self._proc
        exit_task = asyncio.create_task(proc.wait())
        waiting: set[asyncio.Future[Any]] = {hello_future, exit_task}
        try:
            await asyncio.wait(
                waiting,
                timeout=self._settings.worker.startup_timeout_s,
                return_when=asyncio.FIRST_COMPLETED,
            )
        finally:
            exit_task.cancel()
        if not hello_future.done():
            tail = "\n".join(self._stderr_tail)
            exited = proc.returncode is not None
            await self._terminate(grace=0.0)
            raise errors.WorkerStartFailed(
                "Blender exited before the worker became ready."
                if exited
                else f"Blender worker did not become ready within {self._settings.worker.startup_timeout_s:.0f}s.",
                details={"exit_code": proc.returncode, "stderr_tail": tail[-2000:]},
            )
        hello = hello_future.result()
        self._worker_info = dict(hello.get("info", {}))
        self._commands = [c["name"] for c in hello.get("commands", [])]
        self._started_at = time.time()
        self._generation += 1
        restarted = self._generation > 1
        log.info(
            "worker ready: Blender %s (%s), pid %s, %d commands",
            self._worker_info.get("blender_version_string"),
            self._worker_info.get("mode"),
            self._worker_info.get("pid"),
            len(self._commands),
        )
        for hook in self._hooks:
            try:
                await hook(restarted)
            except errors.ForgeError as exc:
                log.warning("restart hook failed: %s", exc.message)
            except Exception:
                log.exception("restart hook crashed")

    async def _on_connect(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """Accept exactly one authenticated worker connection."""
        try:
            first = await asyncio.wait_for(read_frame(reader, self._max_frame), timeout=10.0)
        except (TimeoutError, FrameError, OSError):
            writer.close()
            return
        params = (first or {}).get("params") or {}
        presented = str(params.get("token", ""))
        authentic = (
            first is not None
            and first.get("method") == "rpc.hello"
            and hmac.compare_digest(presented.encode(), self._token.encode())
        )
        if not authentic or self._writer is not None or self._hello is None or self._hello.done():
            log.warning("rejected an unauthenticated or duplicate worker connection")
            writer.close()
            return
        self._writer = writer
        self._reader_task = asyncio.create_task(self._read_loop(reader))
        self._hello.set_result(params)

    async def _read_loop(self, reader: asyncio.StreamReader) -> None:
        try:
            while True:
                message = await read_frame(reader, self._max_frame)
                if message is None:
                    break
                if "method" in message and "id" not in message:
                    self._on_notification(message)
                    continue
                pending = self._pending.pop(message.get("id", -1), None)
                if pending is not None and not pending.future.done():
                    pending.future.set_result(message)
        except (FrameError, OSError, asyncio.CancelledError) as exc:
            if not isinstance(exc, asyncio.CancelledError):
                log.warning("worker connection error: %s", exc)
        finally:
            await self._on_connection_lost()

    def _on_notification(self, message: dict[str, Any]) -> None:
        if message.get("method") != "forge.progress":
            return
        params = message.get("params") or {}
        pending = self._pending.get(params.get("id", -1))
        if pending is not None and pending.on_progress is not None:
            try:
                pending.on_progress(
                    float(params.get("fraction", 0.0)), str(params.get("stage", ""))
                )
            except Exception:
                log.exception("progress callback failed")

    async def _on_connection_lost(self) -> None:
        crashed = bool(self._pending) and not self._stopping
        tail = "\n".join(self._stderr_tail)[-1500:]
        for pending in list(self._pending.values()):
            if not pending.future.done():
                pending.future.set_exception(
                    errors.WorkerCrashed(
                        "The Blender worker exited while running a command.",
                        details={"stderr_tail": tail},
                    )
                )
        self._pending.clear()
        if crashed:
            log.error("worker connection lost while commands were pending")
        if self._writer is not None:
            self._writer.close()
        self._writer = None

    async def _send_request(
        self, method: str, params: dict[str, Any], on_progress: ProgressCallback | None
    ) -> tuple[int, asyncio.Future[dict[str, Any]]]:
        if self._writer is None:
            raise errors.WorkerCrashed("No Blender worker connection.")
        self._next_id += 1
        request_id = self._next_id
        future: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self._pending[request_id] = _Pending(future, on_progress)
        message = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
        try:
            await write_frame(self._writer, message, self._max_frame)
        except (OSError, FrameError) as exc:
            self._pending.pop(request_id, None)
            raise errors.WorkerCrashed(f"Could not talk to the Blender worker: {exc}") from exc
        return request_id, future

    async def _drain(self, stream: asyncio.StreamReader | None, name: str) -> None:
        """Consume worker output so the pipe never fills; keep a tail for diagnostics."""
        if stream is None:
            return
        try:
            async for raw in stream:
                line = raw.decode("utf-8", "replace").rstrip()
                if line:
                    self._stderr_tail.append(line)
                    log.debug("worker %s: %s", name, line)
        except (asyncio.CancelledError, OSError):
            return

    async def _close_listener(self) -> None:
        if self._server is not None:
            self._server.close()
            with contextlib.suppress(Exception):
                await self._server.wait_closed()
            self._server = None

    async def _terminate(self, grace: float) -> None:
        """Stop the worker process tree and release every connection and task.

        ``grace <= 0`` kills immediately (used after timeouts/cancellation, where politeness has
        already failed); otherwise SIGTERM first, SIGKILL after ``grace`` seconds.
        """
        proc = self._proc
        if proc is not None and proc.returncode is None:
            self._kill_tree(force=grace <= 0)
            try:
                await asyncio.wait_for(proc.wait(), timeout=max(grace, 0.5))
            except TimeoutError:
                self._kill_tree(force=True)
                with contextlib.suppress(Exception):
                    await asyncio.wait_for(proc.wait(), timeout=5.0)
        if self._writer is not None:
            self._writer.close()
        if self._reader_task is not None:
            self._reader_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._reader_task
        for task in self._tasks:
            task.cancel()
        self._tasks = []
        self._reader_task = None
        self._writer = None
        self._proc = None
        await self._close_listener()
        for pending in list(self._pending.values()):
            if not pending.future.done():
                pending.future.set_exception(
                    errors.WorkerCrashed("The Blender worker was stopped.")
                )
        self._pending.clear()

    def _kill_tree(self, *, force: bool) -> None:
        proc = self._proc
        if proc is None or proc.returncode is not None:
            return
        try:
            if os.name == "nt":
                proc.kill() if force else proc.terminate()
            else:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL if force else signal.SIGTERM)
        except (ProcessLookupError, PermissionError, OSError):
            pass

    def _atexit_kill(self) -> None:
        """Last line of defence: never leave a Blender process behind when we exit."""
        self._kill_tree(force=True)

    def kill_for_test(self) -> None:
        """Hard-kill the worker to simulate a crash (used by integration tests)."""
        self._kill_tree(force=True)
