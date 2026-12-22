"""The adapters that ship with Forge.

A format counts as verified only when the vendor's own documentation or program showed it on the
given date. The details of each check are in ``docs/clients/README.md``.
"""

from __future__ import annotations

import subprocess
from datetime import date
from pathlib import Path
from typing import Any

from forge_studio.clients.base import (
    SERVER_NAME,
    ClientAdapter,
    FileClient,
    Host,
    Plan,
    Scope,
    ServerSpec,
)
from forge_studio.errors import ClientConfigError
from forge_studio.fileops import make_backup
from forge_studio.outside import outside_program
from forge_studio.security.secrets import redact_text

PROGRAM_TIMEOUT_S = 60


class ClaudeDesktop(FileClient):
    id = "claude-desktop"
    display_name = "Claude Desktop"
    docs_url = "https://code.claude.com/docs/en/desktop"
    docs_verified_on = date(2026, 12, 21)
    evidence = (
        "The vendor's documentation names the file and its macOS folder appears in the vendor's own "
        "program; the Windows folder comes from another vendor's reader (VS Code). Not tried with "
        "the real application."
    )
    after = "Quit Claude Desktop completely and open it again."

    def config_path(self, host: Host, scope: Scope) -> Path:
        return host.app_config_dir() / "Claude" / "claude_desktop_config.json"


class ClaudeCode(FileClient):
    """User scope goes through ``claude mcp``: a running session rewrites ``~/.claude.json`` itself."""

    id = "claude-code"
    display_name = "Claude Code"
    docs_url = "https://code.claude.com/docs/en/mcp"
    docs_verified_on = date(2026, 12, 21)
    evidence = "Documentation read, and Claude Code 2.1.354 connected to the entry on Linux."
    after = "Start a new session; a project entry also asks for your approval there."
    program = "claude"
    scopes = ("user", "project")

    def config_path(self, host: Host, scope: Scope) -> Path:
        if scope == "project":
            return host.project_dir / ".mcp.json"
        return Path(host.env.get("CLAUDE_CONFIG_DIR") or host.home) / ".claude.json"

    def installed(self, host: Host) -> bool:
        return bool(host.which("claude")) or self.config_path(host, "user").is_file()

    def make_entry(self, server: ServerSpec) -> dict[str, Any]:
        return {"type": "stdio", **server.entry(), "env": dict(server.env)}

    def _merged(self, previous: dict[str, Any] | None, wanted: dict[str, Any]) -> dict[str, Any]:
        merged = super()._merged(previous, wanted)
        # `claude mcp add` writes exactly these fields, so nothing else can be promised.
        return {key: merged[key] for key in wanted}

    def _write(self, host: Host, plan: Plan) -> Path | None:
        if plan.scope == "project":
            return super()._write(host, plan)
        backup = make_backup(plan.path) if plan.path.exists() else None
        try:
            self._change(host, plan)
        except ClientConfigError as exc:
            if backup:
                exc.hint = f"The version from before is at {backup}. {exc.hint or ''}".rstrip()
            raise
        return backup

    def _change(self, host: Host, plan: Plan) -> None:
        if plan.action in ("update", "remove"):
            self._run(host, "mcp", "remove", SERVER_NAME, "--scope", "user")
        if plan.entry is not None:
            variables = [f"--env={key}={value}" for key, value in plan.entry["env"].items()]
            self._run(
                host, "mcp", "add", "--scope", "user", *variables, SERVER_NAME, "--",
                plan.entry["command"], *plan.entry["args"],
            )  # fmt: skip

    def plan_restore(self, host: Host, scope: Scope = "user") -> Plan:
        if scope == "user":  # the file also holds sessions and logins; an old copy would lose them
            raise ClientConfigError(
                "Claude Code's user file changes all the time, so an old copy is not put back.",
                hint="Use `forge disconnect claude-code` to undo the connection.",
            )
        return super().plan_restore(host, scope)

    def _run(self, host: Host, *args: str) -> None:
        program = host.which("claude")
        if program is None:
            raise ClientConfigError(
                "The `claude` program is not on PATH, and only it may edit its user settings.",
                hint="Use `forge connect claude-code --project` inside a project instead.",
            )
        try:
            with outside_program():
                done = subprocess.run(  # noqa: S603 - fixed subcommands, no shell
                    [program, *args], env=dict(host.env), capture_output=True, text=True, check=False,
                    timeout=PROGRAM_TIMEOUT_S, stdin=subprocess.DEVNULL,
                )  # fmt: skip
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ClientConfigError(f"`claude {' '.join(args[:2])}` did not finish: {exc}") from exc
        if done.returncode != 0:
            tail = redact_text((done.stderr or done.stdout).strip()[-400:])
            raise ClientConfigError(f"`claude {' '.join(args[:2])}` failed: {tail}")


class GeminiCli(FileClient):
    id = "gemini-cli"
    display_name = "Gemini CLI"
    docs_url = "https://github.com/google-gemini/gemini-cli/blob/main/docs/tools/mcp-server.md"
    docs_verified_on = date(2026, 12, 21)
    evidence = (
        "The documentation shipped in the 0.74.1 package, and that version connected on Linux."
    )
    after = (
        "Start a new session. Gemini CLI only starts servers in folders you have marked as trusted."
    )
    program = "gemini"
    scopes = ("user", "project")

    def config_path(self, host: Host, scope: Scope) -> Path:
        base = Path(host.env.get("GEMINI_CLI_HOME") or host.home)
        return (base if scope == "user" else host.project_dir) / ".gemini" / "settings.json"


class CodexCli(FileClient):
    id = "codex-cli"
    display_name = "Codex CLI"
    docs_url = "https://github.com/openai/codex"
    docs_verified_on = date(2026, 12, 21)
    evidence = "Codex 0.179.0 wrote this format itself and reads the entry back on Linux."
    after = "Start a new session."
    program = "codex"
    syntax = "toml"
    section = "mcp_servers"

    def config_path(self, host: Host, scope: Scope) -> Path:
        return Path(host.env.get("CODEX_HOME") or host.home / ".codex") / "config.toml"


class VsCode(FileClient):
    id = "vscode"
    display_name = "VS Code"
    docs_url = "https://code.visualstudio.com/docs/copilot/chat/mcp-servers"
    docs_verified_on = date(2026, 12, 21)
    evidence = (
        "VS Code 1.151.1 wrote this format itself on Linux, and its built-in schema matches. The "
        "server was not started from inside the editor."
    )
    after = "Run `MCP: List Servers` in the command palette and start forge-studio."
    program = "code"
    section = "servers"
    scopes = ("user", "project")

    def config_path(self, host: Host, scope: Scope) -> Path:
        if scope == "project":
            return host.project_dir / ".vscode" / "mcp.json"
        return host.app_config_dir() / "Code" / "User" / "mcp.json"


class Cursor(FileClient):
    id = "cursor"
    display_name = "Cursor"
    docs_url = "https://cursor.com/docs/context/mcp"
    evidence = (
        "Only seen through VS Code, which reads Cursor's file; the vendor's own source was not."
    )
    after = "Restart Cursor and enable forge-studio in its MCP settings."
    program = "cursor"
    scopes = ("user", "project")

    def config_path(self, host: Host, scope: Scope) -> Path:
        return (host.home if scope == "user" else host.project_dir) / ".cursor" / "mcp.json"


class Windsurf(FileClient):
    id = "windsurf"
    display_name = "Windsurf"
    docs_url = "https://docs.windsurf.com/windsurf/cascade/mcp"
    evidence = "Only seen through VS Code, which reads this file; the vendor's own source was not."
    after = "Restart Windsurf."
    program = "windsurf"

    def config_path(self, host: Host, scope: Scope) -> Path:
        return host.home / ".codeium" / "windsurf" / "mcp_config.json"


BUILTIN: tuple[type[ClientAdapter], ...] = (
    ClaudeDesktop,
    ClaudeCode,
    GeminiCli,
    CodexCli,
    VsCode,
    Cursor,
    Windsurf,
)
