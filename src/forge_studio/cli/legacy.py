"""Original argparse entry point: ``forge-studio-mcp`` / ``python -m forge_studio``.

Output discipline: for ``serve --transport stdio`` stdout is the MCP protocol channel, so this
module prints nothing to stdout in that mode; all human text goes to stderr via logging.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import signal
import sys
import threading
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from forge_studio import __version__
from forge_studio.config import LoadedConfig, load_config
from forge_studio.errors import ForgeError
from forge_studio.logging_setup import setup_logging

EXIT_OK, EXIT_FAILED, EXIT_USAGE = 0, 1, 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="forge-studio-mcp",
        description="Forge Studio MCP: 3D creation tools for AI assistants, backed by headless Blender.",
    )
    parser.add_argument("--version", action="version", version=f"forge-studio-mcp {__version__}")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--home", type=Path, help="FORGE_HOME: projects, database and logs.")
    common.add_argument("--blender-path", type=Path, help="Path to the Blender executable.")
    common.add_argument("--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])

    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", parents=[common], help="Run the MCP server.")
    serve.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    serve.add_argument("--host", help="HTTP bind address (default 127.0.0.1).")
    serve.add_argument("--port", type=int, help="HTTP port (default 8765).")
    serve.add_argument(
        "--profile", choices=["core", "modeling", "game", "scene", "full"],
        help="Which tools clients are shown (default full).",
    )  # fmt: skip

    doctor = sub.add_parser("doctor", parents=[common], help="Diagnose the installation.")
    doctor.add_argument("--json", action="store_true", help="Machine-readable output.")
    doctor.add_argument("--no-worker", action="store_true", help="Skip starting a Blender worker.")

    install = sub.add_parser(
        "install-config", parents=[common],
        help="Add this server to Claude Desktop's config (dry run unless --write).",
    )  # fmt: skip
    install.add_argument(
        "--config-path", type=Path, help="Config file to edit (default: Claude Desktop's)."
    )
    install.add_argument("--name", default="forge-studio", help="Server name in the client config.")
    install.add_argument(
        "--write", action="store_true", help="Apply the change (a backup is made first)."
    )
    install.add_argument("--yes", action="store_true", help="Do not ask for confirmation.")

    sub.add_parser("export-config", parents=[common], help="Print the mcpServers JSON snippet.")
    sub.add_parser("version", help="Print the version.")
    return parser


def _cli_overrides(args: argparse.Namespace) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    if getattr(args, "home", None):
        overrides["home"] = args.home
    if getattr(args, "blender_path", None):
        overrides["blender"] = {"path": args.blender_path}
    if getattr(args, "log_level", None):
        overrides["logging"] = {"level": args.log_level}
    http: dict[str, Any] = {}
    if getattr(args, "host", None):
        http["host"] = args.host
    if getattr(args, "port", None):
        http["port"] = args.port
    if http:
        overrides["http"] = http
    if getattr(args, "profile", None):
        overrides["tools"] = {"profile": args.profile}
    return overrides


def _load(args: argparse.Namespace) -> LoadedConfig:
    return load_config(cli=_cli_overrides(args))


_stop_requested = threading.Event()
_server_tasks: list[asyncio.Task[None]] = []  # the stdio server, once it is serving


def _stop_serving() -> None:
    """End the server and nothing else: its cleanup still needs the connection to Blender.

    A second signal cancels the server again, which cuts that cleanup short.
    """
    if not _server_tasks:
        raise KeyboardInterrupt
    _server_tasks[-1].cancel()


def _on_stop_signal(_signum: int, _frame: Any) -> None:
    """Stop between two steps of the event loop.

    A signal can arrive in the middle of anything. With the interrupt raised right there, a server
    that was starting Blender sometimes never came to its end.
    """
    _stop_requested.set()
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:  # not serving yet, or not any more
        raise KeyboardInterrupt from None
    loop.call_soon_threadsafe(_stop_serving)


def _exit_after_cleanup() -> None:
    """Leave right after a signal-triggered shutdown finished its cleanup.

    The SDK's stdio reader thread blocks in ``read()`` and would otherwise keep the process
    alive (until the client closes stdin) even though jobs, worker and database are closed.
    Cancelling does not free it: anyio waits for a thread to finish. So the process is left from
    inside the server's cleanup.
    """
    if _stop_requested.is_set():
        logging.shutdown()
        sys.stdout.flush()
        os._exit(EXIT_OK)


def cmd_serve(args: argparse.Namespace) -> int:
    from forge_studio.mcp_adapter import run_http, run_stdio

    loaded = _load(args)
    settings = loaded.settings
    setup_logging(settings.logging, settings.resolved_home / "logs")
    if args.transport == "http":
        run_http(settings)  # uvicorn installs its own graceful SIGINT/SIGTERM handling
        return EXIT_OK
    # SIGTERM/SIGINT both run the server lifespan: jobs stop, the Blender worker is shut down
    # and the database is closed, then the process exits.
    signal.signal(signal.SIGTERM, _on_stop_signal)
    signal.signal(signal.SIGINT, _on_stop_signal)
    try:
        run_stdio(settings, on_stopped=_exit_after_cleanup, on_serving=_server_tasks.append)
    except (KeyboardInterrupt, asyncio.CancelledError):
        _exit_after_cleanup()
    return EXIT_OK


def cmd_doctor(args: argparse.Namespace) -> int:
    from forge_studio.doctor import FAIL, run_doctor, summarize, to_json

    loaded = _load(args)
    quiet = "WARNING" if not args.log_level else loaded.settings.logging.level
    setup_logging(
        loaded.settings.logging.model_copy(update={"to_file": False, "level": quiet}), None
    )
    checks = asyncio.run(run_doctor(loaded, start_worker=not args.no_worker))
    if args.json:
        print(json.dumps(to_json(checks), indent=2))
    else:
        print(summarize(checks))
    return EXIT_FAILED if any(c.status == FAIL for c in checks) else EXIT_OK


def cmd_export_config(args: argparse.Namespace) -> int:
    from forge_studio.install_config import build_server_entry

    entry = build_server_entry()
    print(json.dumps({"mcpServers": {"forge-studio": entry}}, indent=2))
    return EXIT_OK


def cmd_install_config(args: argparse.Namespace) -> int:
    from forge_studio import install_config as ic

    path = args.config_path or ic.default_config_path()
    entry = ic.build_server_entry()
    result = ic.merge_server(ic.load_existing(path), args.name, entry)
    print(f"Config file : {path}")
    print(f"Server name : {args.name} ({result.action})")
    print(f"Interpreter : {entry['command']}")
    if result.other_servers:
        print(f"Preserved   : {', '.join(result.other_servers)}")
    print("\nResulting file:\n" + ic.render(result.config))
    if not args.write:
        print(
            "Dry run: nothing was written. Re-run with --write to apply (a backup is made first)."
        )
        return EXIT_OK
    if result.action == "unchanged":
        print("Already configured; nothing to do.")
        return EXIT_OK
    if not args.yes:
        if not sys.stdin.isatty():
            print("Refusing to write without --yes when not interactive.", file=sys.stderr)
            return EXIT_USAGE
        if input(f"Write {path}? [y/N] ").strip().lower() not in {"y", "yes"}:
            print("Aborted; nothing was written.")
            return EXIT_OK
    backup = ic.write_with_backup(path, result.config)
    print(f"Wrote {path}" + (f" (backup: {backup})" if backup else " (new file)"))
    print("Restart Claude Desktop completely for the change to take effect.")
    return EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "serve":
            return cmd_serve(args)
        if args.command == "doctor":
            return cmd_doctor(args)
        if args.command == "install-config":
            return cmd_install_config(args)
        if args.command == "export-config":
            return cmd_export_config(args)
        if args.command == "version":
            print(__version__)
            return EXIT_OK
    except ForgeError as exc:
        print(f"error [{exc.code}]: {exc.message}", file=sys.stderr)
        if exc.hint:
            print(f"hint: {exc.hint}", file=sys.stderr)
        return EXIT_FAILED
    except KeyboardInterrupt:
        return EXIT_OK
    return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
