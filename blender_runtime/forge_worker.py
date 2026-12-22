"""Headless worker entrypoint.

Launched by the server in one of two ways (both run this same file):

* ``blender --background --factory-startup --disable-autoexec --python forge_worker.py``
* ``<python with the bpy module> forge_worker.py``

The worker *connects back* to the server (``FORGE_WORKER_PORT`` on 127.0.0.1), authenticates
with ``FORGE_WORKER_TOKEN`` and then serves JSON-RPC requests. Design rules:

* every ``bpy`` call happens on the **main thread**; a second thread only reads the socket so
  that ``rpc.ping`` and ``rpc.cancel`` can be answered while a long command is running;
* the worker exits as soon as the server connection closes (no orphan Blender processes);
* tracebacks are attached to error responses for the server's log and are never forwarded
  to MCP clients.
"""

from __future__ import annotations

import importlib.util
import os
import queue
import socket
import sys
import threading
import time
import traceback
from typing import Any


def _load_runtime() -> None:
    """Make ``import blender_runtime`` work without touching ``sys.path``.

    The folder above this package can hold modules for another Python: a site-packages folder, or
    the files of the packaged executable. On ``sys.path`` they would hide Blender's own ones, such
    as ``unicodedata`` or ``numpy``, and those could then not be loaded.
    """
    if "blender_runtime" in sys.modules:
        return
    here = os.path.dirname(os.path.abspath(__file__))
    spec = importlib.util.spec_from_file_location(
        "blender_runtime", os.path.join(here, "__init__.py"), submodule_search_locations=[here]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["blender_runtime"] = module
    spec.loader.exec_module(module)


_load_runtime()

from blender_runtime import PROTOCOL_VERSION, RUNTIME_VERSION, fsguard  # noqa: E402
from blender_runtime.protocol import (  # noqa: E402
    ERR_INTERNAL,
    ERR_INVALID_REQUEST,
    FrameError,
    encode_frame,
    make_error,
    make_notification,
    make_result,
    read_frame,
)
from blender_runtime.registry import (  # noqa: E402
    CommandContext,
    CommandError,
    dispatch,
    list_commands,
)

_send_lock = threading.Lock()
_cancel = threading.Event()
_state: dict[str, Any] = {"busy": False, "command": None, "request_id": None}
_started = time.time()


def log(message: str) -> None:
    sys.stderr.write("forge-worker: %s\n" % message)
    sys.stderr.flush()


def send(sock: socket.socket, message: dict[str, Any], max_frame: int) -> None:
    data = encode_frame(message, max_frame)
    with _send_lock:
        sock.sendall(data)


def _runtime_info() -> dict[str, Any]:
    import bpy

    return {
        "runtime_version": RUNTIME_VERSION,
        "protocol": PROTOCOL_VERSION,
        "blender_version": list(bpy.app.version),
        "blender_version_string": bpy.app.version_string,
        "python": sys.version.split()[0],
        "mode": "blender_binary" if bpy.app.binary_path else "bpy_module",
        "background": bool(bpy.app.background),
        "pid": os.getpid(),
    }


def _reader(
    sock: socket.socket, work: "queue.Queue[dict[str, Any] | None]", max_frame: int
) -> None:
    """Read frames; answer control messages immediately, queue commands for the main thread."""
    try:
        while True:
            message = read_frame(sock, max_frame)
            if message is None:
                break
            method = message.get("method")
            msg_id = message.get("id")
            if method == "rpc.ping":
                send(
                    sock,
                    make_result(
                        msg_id,
                        {
                            "pong": True,
                            "busy": _state["busy"],
                            "command": _state["command"],
                            "uptime_s": round(time.time() - _started, 2),
                        },
                    ),
                    max_frame,
                )
            elif method == "rpc.cancel":
                target = (message.get("params") or {}).get("id")
                if _state["busy"] and (target is None or target == _state["request_id"]):
                    _cancel.set()
                send(sock, make_result(msg_id, {"cancelled": _cancel.is_set()}), max_frame)
            elif method == "rpc.shutdown":
                work.put(None)
                send(sock, make_result(msg_id, {"bye": True}), max_frame)
            else:
                work.put(message)
    except (FrameError, OSError) as exc:
        log("reader stopped: %s" % exc)
    # Connection gone: the server (or its supervisor) no longer wants this process.
    os._exit(0)


def _execute(sock: socket.socket, message: dict[str, Any], max_frame: int) -> None:
    msg_id = message.get("id")
    method = message.get("method")
    if not isinstance(method, str) or msg_id is None:
        send(
            sock,
            make_error(msg_id, ERR_INVALID_REQUEST, "invalid request", "VALIDATION_ERROR"),
            max_frame,
        )
        return
    meta = message.get("meta") or {}
    _cancel.clear()
    _state.update(busy=True, command=method, request_id=msg_id)

    def progress(fraction: float, stage: str) -> None:
        send(
            sock,
            make_notification(
                "forge.progress", {"id": msg_id, "fraction": fraction, "stage": stage}
            ),
            max_frame,
        )

    ctx = CommandContext(progress_cb=progress, cancel_check=_cancel.is_set)
    try:
        result = dispatch(method, message.get("params") or {}, ctx, meta.get("command_version"))
        response = make_result(msg_id, result)
    except CommandError as exc:
        response = make_error(msg_id, exc.rpc_code, exc.message, exc.forge_code, exc.data)
    except Exception as exc:
        log("unexpected error in %s: %s" % (method, exc))
        response = make_error(
            msg_id,
            ERR_INTERNAL,
            "%s: %s" % (type(exc).__name__, exc),
            "COMMAND_FAILED",
            {"traceback": traceback.format_exc(limit=12)},
        )
    finally:
        _state.update(busy=False, command=None, request_id=None)
    try:
        send(sock, response, max_frame)
    except FrameError as exc:
        send(sock, make_error(msg_id, ERR_INTERNAL, str(exc), "COMMAND_FAILED"), max_frame)


def main() -> int:
    port = int(os.environ["FORGE_WORKER_PORT"])
    token = os.environ["FORGE_WORKER_TOKEN"]
    max_frame = int(os.environ.get("FORGE_WORKER_MAX_FRAME", str(64 * 1024 * 1024)))

    import bpy

    # A .blend from an untrusted source must never run embedded scripts or drivers.
    bpy.context.preferences.filepaths.use_scripts_auto_execute = False
    fsguard.configure_from_env()

    import blender_runtime.commands  # noqa: F401  (registers every command)

    sock = socket.create_connection(("127.0.0.1", port), timeout=15)
    sock.settimeout(None)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    hello = make_notification(
        "rpc.hello",
        {"token": token, "info": _runtime_info(), "commands": list_commands()},
    )
    send(sock, hello, max_frame)

    work: "queue.Queue[dict[str, Any] | None]" = queue.Queue()
    threading.Thread(target=_reader, args=(sock, work, max_frame), daemon=True).start()
    log("ready (pid %d)" % os.getpid())

    while True:
        message = work.get()
        if message is None:
            break
        _execute(sock, message, max_frame)
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        traceback.print_exc()
        code = 3
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
