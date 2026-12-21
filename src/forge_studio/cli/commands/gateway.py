"""``forge gateway``: the door for AI clients that need a URL."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Annotated, Any

import typer

from forge_studio.cli.commands.common import JsonOption, ToolProfile, YesOption, require_consent
from forge_studio.cli.exitcodes import Exit
from forge_studio.cli.runner import CliError, Outcome, command, json_document, write_json
from forge_studio.cli.runtime import CliState

if TYPE_CHECKING:
    from forge_studio.gateway.grants import GrantStore
    from forge_studio.gateway.state import RunInfo
    from forge_studio.gateway.tokens import TokenStore

ClientArgument = Annotated[str, typer.Argument(help="The client's name, see list-clients.")]

WARNING = (
    "Anyone who has the address and a token can run Forge's tools: change and delete your projects "
    "and read and write files in the folders Forge may use. Give the token only to the client it "
    "is for, and stop the gateway when you are done."
)
PLAIN_HTTP = (
    "This address has no encryption: anyone on the network can read the token. Prefer a tunnel, "
    "or a reverse proxy with TLS and --public-url."
)


class TunnelName(StrEnum):
    cloudflared = "cloudflared"
    tailscale = "tailscale"
    ngrok = "ngrok"


def _show_token(state: CliState, label: str, token: str) -> None:
    state.console.print(f"Token of the client {label} (shown only this once):", markup=False)
    state.console.print(f"  {token}", markup=False, soft_wrap=True)


def _show_login_code(state: CliState, code: str) -> None:
    state.console.print(
        "Login code for the page your AI client opens (works once, for 10 minutes):", markup=False
    )
    state.console.print(f"  {code}", markup=False)


def _describe(info: RunInfo) -> dict[str, Any]:
    base = info.public_url or info.url
    return {
        "url": info.url,
        "public_url": info.public_url,
        "mcp_url": f"{base}/mcp",
        "rest_url": f"{base}/v1/tools",
        "openapi_url": f"{base}/openapi.json",
        "tunnel": info.tunnel,
        "exposed": info.exposed,
        "profile": info.profile,
        "oauth": info.oauth,
        "pid": info.pid,
        "started_at": info.started_at,
    }


def _print_info(state: CliState, data: dict[str, Any]) -> None:
    rows = [("MCP", data["mcp_url"]), ("REST", data["rest_url"]), ("OpenAPI", data["openapi_url"]),
            ("Tools shown", data["profile"]), ("OAuth login", "on" if data["oauth"] else "off"),
            ("Reachable from", "OTHER MACHINES" if data["exposed"] else "this machine only")]  # fmt: skip
    for name, value in rows:
        state.console.print(f"{name + ':':<16}{value}", markup=False, soft_wrap=True)


def register(app: typer.Typer) -> None:
    group = typer.Typer(
        help="A URL for AI clients that cannot start a program themselves.", no_args_is_help=True
    )
    app.add_typer(group, name="gateway")
    _register_run(group)
    _register_clients(group)


def _register_run(group: typer.Typer) -> None:
    @group.command("start")
    @command("gateway start")
    def start(
        ctx: typer.Context,
        expose: Annotated[
            bool,
            typer.Option("--expose", help="Needed for anything that other machines can reach."),
        ] = False,
        tunnel: Annotated[
            TunnelName | None, typer.Option(help="Open a public address with this program.")
        ] = None,
        public_url: Annotated[
            str | None, typer.Option(help="The https address of your own proxy or tunnel.")
        ] = None,
        oauth: Annotated[
            bool,
            typer.Option("--oauth", help="Let clients log in with OAuth, as ChatGPT needs."),
        ] = False,
        host: Annotated[str | None, typer.Option(help="Address to listen on (127.0.0.1).")] = None,
        port: Annotated[int | None, typer.Option(min=1, max=65535, help="Port (8766).")] = None,
        profile: Annotated[
            ToolProfile | None, typer.Option(help="Which tools clients are shown (core).")
        ] = None,
        yes: YesOption = False,
        json_out: JsonOption = False,
    ) -> Outcome:
        """Start the gateway and keep it running until Ctrl-C or `forge gateway stop`."""
        from forge_studio.gateway.server import (
            FIRST_CLIENT,
            Exposure,
            Started,
            check_public_url,
            run_gateway,
        )
        from forge_studio.logging_setup import setup_logging
        from forge_studio.mcp_adapter.http_security import is_loopback

        state: CliState = ctx.obj
        changes = {"host": host, "port": port, "profile": profile.value if profile else None}
        state.overrides["gateway"] = {k: v for k, v in changes.items() if v is not None}
        settings = state.load_config().settings
        exposure = Exposure(
            settings.gateway.host,
            tunnel.value if tunnel else None,
            check_public_url(public_url) if public_url else None,
            oauth,
        )
        _check_exposure(state, exposure.is_exposed, expose, yes)
        if exposure.is_exposed and not is_loopback(exposure.host):
            _warn(state, PLAIN_HTTP)
        # The terminal shows the address and token; details go to the log file.
        quiet = settings.logging.model_copy(update={"level": "WARNING"})
        chosen = settings.logging if "logging" in state.overrides else quiet
        setup_logging(chosen, settings.resolved_home / "logs")

        def announce(started: Started) -> None:
            token, code = started.new_token, started.login_code
            data = _describe(started.info) | {"new_token": token, "login_code": code}
            if state.json_mode:
                document = json_document("gateway start", Outcome(data=data))
                write_json(document, keep_secrets=True)  # the one time the token is shown
                return
            _print_info(state, data)
            if token:
                _show_token(state, FIRST_CLIENT, token)
            if code:
                _show_login_code(state, code)
            state.console.print("Stop with Ctrl-C or `forge gateway stop`.", markup=False)

        run_gateway(settings, exposure, announce)
        if state.json_mode:  # stdout already has its one document
            raise typer.Exit(Exit.OK)
        return Outcome(data={}, human=lambda st: st.console.print("The gateway has stopped."))

    @group.command("stop")
    @command("gateway stop")
    def stop(ctx: typer.Context, json_out: JsonOption = False) -> Outcome:
        """Stop the running gateway and its tunnel."""
        from forge_studio.gateway.state import RunState

        state = RunState(ctx.obj.load_config().settings.resolved_home)
        info = state.current()
        if info is None:
            return Outcome(
                data={"stopped": False},
                human=lambda st: st.console.print("No gateway is running."),
            )
        state.request_stop(info)
        return Outcome(
            data={"stopped": True, "url": info.url},
            human=lambda st: st.console.print("The gateway has stopped."),
        )

    @group.command("login-code")
    @command("gateway login-code")
    def login_code(ctx: typer.Context, json_out: JsonOption = False) -> Outcome:
        """Make a new one-time code for the OAuth login page. The previous code ends."""
        from forge_studio.errors import GatewayError
        from forge_studio.gateway.grants import LoginCodes
        from forge_studio.gateway.state import RunState

        home = ctx.obj.load_config().settings.resolved_home
        info = RunState(home).current()
        if info is None or not info.oauth:
            raise GatewayError(
                "No gateway with OAuth is running.",
                hint="Start it with --oauth: forge gateway start --expose --oauth --tunnel NAME",
            )
        code = LoginCodes(home).create()
        return Outcome(
            data={"login_code": code},
            human=lambda st: _show_login_code(st, code),
            keep_secrets=True,
        )

    @group.command("status")
    @command("gateway status")
    def status(ctx: typer.Context, json_out: JsonOption = False) -> Outcome:
        """Show whether the gateway runs, where, and which tunnel programs are installed."""
        from forge_studio.gateway.state import RunState
        from forge_studio.gateway.tunnels import installed_tunnels

        info = RunState(ctx.obj.load_config().settings.resolved_home).current()
        running, programs = _describe(info) if info else None, sorted(installed_tunnels())

        def human(state: CliState) -> None:
            if running:
                _print_info(state, running)
            else:
                state.console.print("No gateway is running. Start it with: forge gateway start")
            found = ", ".join(programs) or "none"
            state.console.print(f"Tunnel programs found: {found}", markup=False)

        data = {"running": info is not None, "gateway": running, "tunnel_programs": programs}
        return Outcome(data=data, human=human)


def _warn(state: CliState, text: str) -> None:
    state.err.print(f"{state.icon('warn')} {text}", style="forge.warn", markup=False)


def _check_exposure(state: CliState, exposed: bool, expose: bool, yes: bool) -> None:
    if exposed and not expose:
        raise CliError(
            "EXPOSE_REQUIRED",
            "Other machines could reach the gateway with these options.",
            hint="Add --expose if that is what you want.",
            exit_code=Exit.REFUSED,
        )
    if expose and not exposed:
        raise CliError(
            "USAGE",
            "--expose needs to know how: --tunnel, --public-url or --host.",
            hint="For example: forge gateway start --expose --tunnel cloudflared",
            exit_code=Exit.USAGE,
        )
    if exposed:
        _warn(state, WARNING)
        require_consent(
            state, "Make Forge reachable from other machines?", yes=yes,
            how="Add --yes if you accept this.",
        )  # fmt: skip


def _register_clients(group: typer.Typer) -> None:
    def store(ctx: typer.Context) -> TokenStore:
        from forge_studio.gateway.tokens import TokenStore

        return TokenStore(ctx.obj.load_config().settings.resolved_home)

    def grants(ctx: typer.Context) -> GrantStore:
        from forge_studio.gateway.grants import GrantStore

        return GrantStore(ctx.obj.load_config().settings.resolved_home)

    def with_token(label: str, token: str) -> Outcome:
        return Outcome(
            data={"client": label, "token": token},
            human=lambda st: _show_token(st, label, token),
            keep_secrets=True,
        )

    @group.command("list-clients")
    @command("gateway list-clients")
    def list_clients(ctx: typer.Context, json_out: JsonOption = False) -> Outcome:
        """Show who may use the gateway and when they last ran a tool."""
        from forge_studio.gateway.audit import AuditLog

        logins = grants(ctx).all()
        access = [(c.label, "token", c.created_at) for c in store(ctx).clients()]
        access += [(g.label, "oauth", g.created_at) for g in logins]
        last = AuditLog(ctx.obj.load_config().settings.resolved_home).last_calls()
        rows = [
            {
                "client": label,
                "access": how,
                "created_at": created_at,
                "last_call_at": last.get(label, {}).get("time"),
                "last_tool": last.get(label, {}).get("tool"),
            }
            for label, how, created_at in access
        ]

        def human(state: CliState) -> None:
            from forge_studio.cli.ui.widgets import make_table

            if not rows:
                state.console.print(
                    "No client has access yet. `forge gateway start` makes a token."
                )
                return
            cells = [[str(value or "-") for value in row.values()] for row in rows]
            columns = ("Client", "Access", "Since", "Last call", "Last tool")
            state.console.print(make_table(state, columns, cells))

        return Outcome(data={"clients": rows}, human=human)

    @group.command("add-client")
    @command("gateway add-client")
    def add_client(ctx: typer.Context, client: ClientArgument, json_out: JsonOption = False) -> Outcome:  # fmt: skip
        """Create a token for one more client, so each can be removed on its own."""
        return with_token(client, store(ctx).add(client))

    @group.command("rotate-token")
    @command("gateway rotate-token")
    def rotate_token(
        ctx: typer.Context, client: ClientArgument = "default", json_out: JsonOption = False
    ) -> Outcome:
        """Replace a client's token. The old one stops working at once."""
        return with_token(client, store(ctx).rotate(client))

    @group.command("remove-client")
    @command("gateway remove-client")
    def remove_client(ctx: typer.Context, client: ClientArgument, json_out: JsonOption = False) -> Outcome:  # fmt: skip
        """Take a client's access away at once."""
        if not grants(ctx).remove(client):
            store(ctx).remove(client)
        return Outcome(
            data={"client": client, "removed": True},
            human=lambda st: st.console.print(f"{client} has no access any more.", markup=False),
        )
