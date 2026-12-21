"""``forge connect``, ``forge disconnect`` and ``forge clients``."""

from __future__ import annotations

import asyncio
import json
import os
from difflib import get_close_matches
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any

import typer

from forge_studio.cli.commands.common import (
    DryRunOption,
    JsonOption,
    ToolProfile,
    YesOption,
    require_consent,
)
from forge_studio.cli.exitcodes import Exit
from forge_studio.cli.runner import CliError, Outcome, command
from forge_studio.cli.runtime import CliState

if TYPE_CHECKING:
    from forge_studio.clients.base import ClientAdapter, Host, Plan, Scope, ServerSpec
    from forge_studio.clients.handshake import Handshake

GENERIC = "generic"
DEFAULT_PROFILE = ToolProfile.core.value
ProjectOption = Annotated[
    bool, typer.Option("--project", help="Use this folder's configuration, not your user one.")
]


def find_adapter(name: str) -> ClientAdapter:
    from forge_studio.clients import all_adapters

    adapters = all_adapters()
    if name in adapters:
        return adapters[name]
    close = get_close_matches(name, [*adapters, GENERIC], n=2, cutoff=0.4)
    raise CliError(
        "CLIENT_NOT_FOUND",
        f"There is no client called {name!r}.",
        hint=(f"Did you mean {' or '.join(close)}? " if close else "")
        + "All of them: forge clients",
        exit_code=Exit.NOT_FOUND,
    )


def server_for(state: CliState, profile: str | None = DEFAULT_PROFILE) -> ServerSpec:
    """The server command, carrying the settings a client could not find out by itself.

    A client starts the server without this shell's variables, options and folder. Whatever makes
    this run differ from that bare start is written into the client's entry.
    """
    from forge_studio.clients import server_spec
    from forge_studio.config import load_config

    env = dict(os.environ)
    here = state.load_config().settings
    bare = load_config(project_dir=Path.home(), env={}).settings
    if here.resolved_home != bare.resolved_home:
        env["FORGE_HOME"] = str(here.resolved_home)
    if here.blender.path and here.blender.path != bare.blender.path:
        env["FORGE_BLENDER_PATH"] = str(here.blender.path)
    return server_spec(env, profile)


def _profile_for(
    adapter: ClientAdapter, host: Host, scope: Scope, wanted: str | None
) -> str | None:
    """The profile to write: the one asked for, else what the entry already has, else core.

    An entry from before profiles existed has none; it keeps showing every tool.
    """
    from forge_studio.profiles import PROFILES

    if wanted is not None:
        return wanted
    entry = adapter.detect(host, scope).entry
    if entry is None:
        return DEFAULT_PROFILE
    args = [str(a) for a in entry.get("args") or []]
    following = args[args.index("--profile") + 1 :] if "--profile" in args else []
    return following[0] if following and following[0] in PROFILES else None


def _handshakes(entries: list[dict[str, Any]]) -> list[Handshake]:
    """One result per entry. Entries that start the same command are tried once."""
    from forge_studio.clients.handshake import handshake

    results: dict[str, Handshake] = {}
    keys = [
        json.dumps([e.get("command"), e.get("args"), e.get("env") or {}], sort_keys=True)
        for e in entries
    ]
    for key, entry in zip(keys, entries, strict=True):
        if key not in results:
            results[key] = asyncio.run(handshake(entry))
    return [results[key] for key in keys]


def _print_plan(state: CliState, adapter: ClientAdapter, plan: Plan) -> None:
    from rich.text import Text

    styles = {"+": "forge.ok", "-": "forge.error", "@": "forge.muted"}
    verb = {"add": "Connect", "update": "Update", "remove": "Disconnect"}[plan.action]
    state.console.print(Text(f"{verb} {adapter.display_name}", style="forge.heading"))
    for line in plan.diff().splitlines():
        style = "forge.muted" if line[:3] in ("+++", "---") else styles.get(line[:1], "default")
        state.console.print(Text(line, style=style), soft_wrap=True)


def _plan_data(adapter: ClientAdapter, plan: Plan) -> dict[str, Any]:
    return {
        "client": adapter.id,
        "scope": plan.scope,
        "path": str(plan.path),
        "action": plan.action,
        "verified_format": adapter.verified,
        "diff": plan.diff(),
    }


def _print_generic(state: CliState, server: ServerSpec) -> Outcome:
    """Snippets for a client that has no adapter."""
    from forge_studio.clients import tomldoc
    from forge_studio.clients.base import SERVER_NAME

    http = state.load_config().settings.http
    url = f"http://{http.host}:{http.port}/mcp"
    stdio_json = json.dumps({"mcpServers": {SERVER_NAME: server.entry()}}, indent=2)
    stdio_toml = tomldoc.set_entry("", "mcp_servers", SERVER_NAME, server.entry()).rstrip()
    http_json = json.dumps(
        {"mcpServers": {SERVER_NAME: {"type": "http", "url": url,
         "headers": {"Authorization": "Bearer YOUR_TOKEN"}}}}, indent=2,
    )  # fmt: skip
    data = {"stdio_json": stdio_json, "stdio_toml": stdio_toml, "http_json": http_json}

    def human(st: CliState) -> None:
        for title, text in (
            ("JSON, the client starts the server (most common)", stdio_json),
            ("TOML, the client starts the server", stdio_toml),
            ("JSON, for a running `forge serve --transport http`", http_json),
        ):
            st.console.print(f"{title}:", style="forge.heading", markup=False)
            st.console.print(f"{text}\n", markup=False, soft_wrap=True)
        st.console.print("The names of the sections differ per client: check its documentation.")

    return Outcome(data=data, human=human)


def _choose(state: CliState, host: Host) -> list[str]:
    """The clients to connect when none was named."""
    from forge_studio.clients import all_adapters

    found = [a.id for a in all_adapters().values() if a.verified and a.detect(host).installed]
    if not state.can_prompt:
        raise CliError(
            "CLIENT_REQUIRED",
            "Name the client to connect.",
            hint=f"Found here: {', '.join(found) or 'none'}. All of them: forge clients",
            exit_code=Exit.USAGE,
        )
    if not found:
        raise CliError(
            "CLIENT_NOT_FOUND",
            "No AI client was found on this computer.",
            hint="Name one anyway (see `forge clients`), or run `forge connect generic`.",
            exit_code=Exit.NOT_FOUND,
        )
    answer = typer.prompt("Connect which clients?", default=" ".join(found), err=True)
    return str(answer).replace(",", " ").split()


def _verify_entries(plans: list[Plan]) -> Handshake:
    """Try what is about to be written, before it is written."""
    results = _handshakes([plan.entry or {} for plan in plans])
    for result in results:
        if not result.ok:
            raise CliError(
                "HANDSHAKE_FAILED",
                f"The server did not answer: {result.error}. Nothing was changed.",
                hint="Run `forge doctor`.",
            )
    return results[0]


def _apply(
    state: CliState, host: Host, work: list[tuple[ClientAdapter, Plan]], check: Handshake | None
) -> list[dict[str, Any]]:
    from forge_studio.clients import record
    from forge_studio.errors import ClientConfigError

    home = state.load_config().settings.resolved_home
    done: list[dict[str, Any]] = []
    for adapter, plan in work:
        try:
            applied = adapter.apply(host, plan)
        except ClientConfigError as exc:
            if done:
                exc.message += f" Already done: {', '.join(d['client'] for d in done)}."
            raise
        if plan.entry is None:
            record.forget(home, plan.path)
        else:
            record.connected(home, plan, applied.backup)
            if check is not None:
                record.verified(home, plan.path, check)
        backup = str(applied.backup) if applied.backup else None
        done.append({**_plan_data(adapter, plan), "backup": backup, "next": adapter.after})
    return done


def _report(state: CliState, done: list[dict[str, Any]]) -> None:
    words = {"add": "connected", "update": "updated", "remove": "disconnected"}
    for item in done:
        same = "nothing to change"
        text = f"{state.icon('ok')} {item['client']}: {words.get(item['action'], same)}"
        state.console.print(f"{text} ({item['path']})", markup=False, soft_wrap=True)
        if item["backup"]:
            state.console.print(f"  backup: {item['backup']}", markup=False, soft_wrap=True)
        if item["action"] != "none" and item["next"]:
            state.console.print(f"  next: {item['next']}", markup=False, soft_wrap=True)


def _overview(state: CliState, *, verify: bool, scope: Scope) -> Outcome:
    from forge_studio.clients import all_adapters, record
    from forge_studio.clients.base import Host

    host = Host.current()
    home = state.load_config().settings.resolved_home
    adapters = [a for a in all_adapters().values() if scope in a.scopes]
    found = [(a, a.detect(host, scope)) for a in adapters]
    checks: dict[str, Handshake] = {}
    if verify:
        entries = [(a.id, d.path, d.entry) for a, d in found if d.entry is not None and d.path]
        results = _handshakes([entry for _, _, entry in entries])
        for (client, path, _), result in zip(entries, results, strict=True):
            checks[client] = result
            record.verified(home, path, result)
    known = record.load(home)
    clients: list[dict[str, Any]] = []
    for adapter, seen in found:
        check = checks.get(adapter.id)
        clients.append(
            {
                "client": adapter.id,
                "name": adapter.display_name,
                "transport": adapter.transport,
                "installed": seen.installed,
                "connected": seen.connected,
                "path": str(seen.path) if seen.path else None,
                "verified_format": adapter.verified,
                "verified_on": str(adapter.docs_verified_on) if adapter.verified else None,
                "evidence": adapter.evidence,
                "docs_url": adapter.docs_url,
                "last_check": known.get(str(seen.path), {}).get("last_check"),
                "check": vars(check) if check else None,
                "problem": seen.problem or (check.error if check else None),
            }
        )

    def human(st: CliState) -> None:
        from forge_studio.cli.ui.widgets import make_table

        def last(item: dict[str, Any]) -> str:
            seen = item["last_check"]
            if item["check"]:
                ok = item["check"]["ok"]
                return f"now: {item['check']['tools']} tools" if ok else "now: failed"
            return f"{seen['at'][:10]}: {'ok' if seen['ok'] else 'failed'}" if seen else "-"

        words = {True: "yes", False: "no", None: "?"}
        rows = [
            (
                c["client"],
                words[c["installed"]],
                words[c["connected"]],
                "verified" if c["verified_format"] else "UNVERIFIED",
                last(c),
            )
            for c in clients
        ]
        st.console.print(
            make_table(st, ("Client", "Found", "Connected", "Format", "Last check"), rows)
        )
        for c in clients:
            if c["problem"]:
                line = f"{st.icon('warn')} {c['client']}: {c['problem']}"
                st.console.print(line, markup=False, soft_wrap=True)
        st.console.print(
            "Connect one with `forge connect CLIENT`. Any other: `forge connect generic`."
        )

    failed = [name for name, check in checks.items() if not check.ok]
    error = None
    if failed:
        error = CliError(
            "HANDSHAKE_FAILED",
            f"The server did not answer for: {', '.join(failed)}.",
            hint=f"Run `forge connect {failed[0]}` to update its entry, or `forge doctor`.",
        )
    return Outcome(
        data={"scope": scope, "clients": clients},
        human=human,
        error=error,
        exit_code=Exit.FAILED if failed else Exit.OK,
    )


def _connect(  # one flag per documented option
    state: CliState,
    names: list[str],
    *,
    scope: Scope,
    restore: bool,
    dry_run: bool,
    yes: bool,
    check: bool,
    allow_unverified: bool,
    profile: str | None,
) -> Outcome:
    from forge_studio.clients.base import Host

    host = Host.current()
    adapters = [find_adapter(n) for n in dict.fromkeys(names or _choose(state, host))]

    def plan_for(adapter: ClientAdapter) -> Plan:
        if restore:
            return adapter.plan_restore(host, scope)
        return adapter.plan(
            host, server_for(state, _profile_for(adapter, host, scope, profile)), scope
        )

    work = [(a, plan_for(a)) for a in adapters]
    changing = [(a, p) for a, p in work if p.changes]
    unverified = [a for a, _ in changing if not a.verified]
    warnings = [f"{a.display_name}: this format is UNVERIFIED. {a.evidence}" for a in unverified]
    if dry_run:
        data = {"applied": False, "clients": [_plan_data(a, p) for a, p in work]}

        def preview(st: CliState) -> None:
            for adapter, plan in work:
                if plan.changes:
                    _print_plan(st, adapter, plan)
                else:
                    st.console.print(f"{adapter.id}: nothing to change", markup=False)

        return Outcome(data=data, human=preview, warnings=warnings)
    if unverified and not allow_unverified and not restore:
        names_text = ", ".join(a.id for a in unverified)
        raise CliError(
            "UNVERIFIED_CLIENT",
            f"The configuration format of {names_text} could not be checked against its vendor.",
            hint="Look at it with --dry-run, then add --allow-unverified. A backup is always made.",
            exit_code=Exit.REFUSED,
            data={"applied": False, "clients": [_plan_data(a, p) for a, p in work]},
        )
    result = _verify_entries([p for _, p in work]) if check and not restore else None
    if changing:
        if not state.json_mode and not state.quiet:
            for adapter, plan in changing:
                _print_plan(state, adapter, plan)
        question = "Write " + " and ".join(str(p.path) for _, p in changing) + "?"
        require_consent(state, question, yes=yes, how="Add --yes, or use --dry-run to look first.")
    done = _apply(state, host, work, result)
    data = {"applied": True, "clients": done, "check": vars(result) if result else None}

    def human(st: CliState) -> None:
        if result:
            text = f"{result.server} answered with {result.tools} tools in {result.elapsed_ms} ms"
            st.console.print(f"{st.icon('ok')} {text}", markup=False)
        _report(st, done)

    return Outcome(data=data, human=human, warnings=warnings)


def register(app: typer.Typer) -> None:
    @app.command("clients")
    @command("clients")
    def clients(
        ctx: typer.Context,
        verify: Annotated[
            bool, typer.Option("--verify", help="Start every connected entry and count its tools.")
        ] = False,
        project: ProjectOption = False,
        json_out: JsonOption = False,
    ) -> Outcome:
        """List AI clients: found here, connected, and how well each format is known."""
        return _overview(ctx.obj, verify=verify, scope="project" if project else "user")

    @app.command("connect")
    @command("connect")
    def connect(
        ctx: typer.Context,
        names: Annotated[
            list[str] | None,
            typer.Argument(metavar="[CLIENT]...", help="From `forge clients`, or `generic`."),
        ] = None,
        list_only: Annotated[bool, typer.Option("--list", help="Same as `forge clients`.")] = False,
        dry_run: DryRunOption = False,
        yes: YesOption = False,
        project: ProjectOption = False,
        print_only: Annotated[
            bool, typer.Option("--print", help="Print the entry to paste by hand; write nothing.")
        ] = False,
        allow_unverified: Annotated[
            bool,
            typer.Option("--allow-unverified", help="Accept a format not checked with its vendor."),
        ] = False,
        verify: Annotated[
            bool, typer.Option("--verify/--no-verify", help="Test the server before writing.")
        ] = True,
        restore: Annotated[
            bool, typer.Option("--restore-backup", help="Put back the newest backup instead.")
        ] = False,
        profile: Annotated[
            ToolProfile | None,
            typer.Option(help="Tools this client is shown (core); others stay searchable."),
        ] = None,
        json_out: JsonOption = False,
    ) -> Outcome:
        """Add Forge to an AI client's configuration. Shows the difference and asks first."""
        state: CliState = ctx.obj
        scope: Scope = "project" if project else "user"
        chosen = names or []
        chosen_profile = profile.value if profile else DEFAULT_PROFILE
        if list_only:
            return _overview(state, verify=False, scope=scope)
        if GENERIC in chosen:
            if len(chosen) > 1:
                raise CliError(
                    "USAGE",
                    "`generic` cannot be combined with other clients.",
                    exit_code=Exit.USAGE,
                )
            return _print_generic(state, server_for(state, chosen_profile))
        if print_only:
            if not chosen:
                raise CliError("USAGE", "--print needs a client.", exit_code=Exit.USAGE)
            server = server_for(state, chosen_profile)
            texts = {name: find_adapter(name).instructions(server) for name in chosen}

            def paste(st: CliState) -> None:
                for text in texts.values():
                    st.console.print(text, markup=False, soft_wrap=True)

            return Outcome(data=texts, human=paste)
        return _connect(
            state,
            chosen,
            scope=scope,
            restore=restore,
            dry_run=dry_run,
            yes=yes,
            check=verify,
            allow_unverified=allow_unverified,
            profile=profile.value if profile else None,
        )

    @app.command("disconnect")
    @command("disconnect")
    def disconnect(
        ctx: typer.Context,
        name: Annotated[str, typer.Argument(metavar="CLIENT", help="From `forge clients`.")],
        dry_run: DryRunOption = False,
        yes: YesOption = False,
        project: ProjectOption = False,
        json_out: JsonOption = False,
    ) -> Outcome:
        """Remove Forge, and only Forge, from an AI client's configuration."""
        from forge_studio.clients.base import Host

        state: CliState = ctx.obj
        host = Host.current()
        adapter = find_adapter(name)
        plan = adapter.plan_removal(host, "project" if project else "user")
        if dry_run or not plan.changes:
            data = {"applied": False, "clients": [_plan_data(adapter, plan)]}

            def preview(st: CliState) -> None:
                if plan.changes:
                    _print_plan(st, adapter, plan)
                else:
                    st.console.print(f"{adapter.id} is not connected; nothing to change.")

            return Outcome(data=data, human=preview)
        if not state.json_mode and not state.quiet:
            _print_plan(state, adapter, plan)
        require_consent(
            state, f"Write {plan.path}?", yes=yes, how="Add --yes, or use --dry-run to look first."
        )
        done = _apply(state, host, [(adapter, plan)], None)
        return Outcome(data={"applied": True, "clients": done}, human=lambda st: _report(st, done))
