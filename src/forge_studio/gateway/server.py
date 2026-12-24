"""Run the gateway: listen, optionally open a tunnel, and clean up whatever happens."""

from __future__ import annotations

import asyncio
import contextlib
import os
import signal
import socket
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from urllib.parse import urlsplit

import uvicorn

from forge_studio.config import ForgeSettings
from forge_studio.context import AppContext
from forge_studio.errors import GatewayError, InternalError, ValidationFailed
from forge_studio.gateway.audit import AuditLog
from forge_studio.gateway.grants import GrantStore, LoginCodes
from forge_studio.gateway.guard import Guard
from forge_studio.gateway.oauth import OAuthDoor, check_issuer
from forge_studio.gateway.ratelimit import RateLimiter
from forge_studio.gateway.rest import RestDoor
from forge_studio.gateway.state import RunInfo, RunState
from forge_studio.gateway.tokens import TokenStore
from forge_studio.gateway.tunnels import Tunnel
from forge_studio.ids import new_ulid
from forge_studio.logging_setup import get_logger
from forge_studio.mcp_adapter import build_gateway_app
from forge_studio.mcp_adapter.http_security import RequestBodyLimitMiddleware, is_loopback
from forge_studio.projects.store import now_iso

log = get_logger("gateway")

FIRST_CLIENT = "default"
BEAT_S = 1.0
CLOSE_CONNECTIONS_AFTER_S = 5
KEEP_ALIVE_S = 75  # longer than clients do, or a call could meet a connection that just closes


@dataclass(frozen=True)
class Exposure:
    """Every way the gateway can be reached from another machine."""

    host: str = "127.0.0.1"
    tunnel: str | None = None
    public_url: str | None = None
    oauth: bool = False

    @property
    def is_exposed(self) -> bool:
        return not is_loopback(self.host) or bool(self.tunnel or self.public_url)


@dataclass(frozen=True)
class Started:
    """What the person who started the gateway must be told. The secrets are shown only now."""

    info: RunInfo
    new_token: str | None = None  # of the first client, when this start created it
    login_code: str | None = None  # with OAuth


Announce = Callable[[Started], None]


def check_public_url(url: str) -> str:
    """``https://host[:port]`` without anything behind it (http only for a private network)."""
    parts = urlsplit(url)
    if parts.scheme not in ("https", "http") or not parts.netloc or parts.username:
        raise ValidationFailed(f"{url!r} is not an address such as https://forge.example.com.")
    if parts.path not in ("", "/") or parts.query or parts.fragment:
        raise ValidationFailed(
            "The public address must not have a path.",
            hint="Forward the whole host name to the gateway; it answers at /mcp and /v1.",
        )
    return f"{parts.scheme}://{parts.netloc}".lower()


class _Server(uvicorn.Server):
    """uvicorn without its signal handling, which would end the process before our cleanup."""

    @contextlib.contextmanager
    def capture_signals(self) -> Iterator[None]:
        yield


def build_guarded_app(
    settings: ForgeSettings, tokens: TokenStore, audit: AuditLog, port: int, host: str
) -> tuple[Guard, Callable[[str], None]]:
    """The whole ASGI application, and a function that tells it its public address."""
    gateway = settings.gateway
    running: list[AppContext] = []
    addresses = [f"http://127.0.0.1:{port}"]

    def started(app: AppContext) -> None:
        app.on_tool_call = audit.tool_call
        running.append(app)

    def core() -> AppContext:
        if not running:
            raise InternalError("The gateway is not running yet.")
        return running[-1]

    def digest(label: str) -> str | None:
        return next((c.digest for c in tokens.clients() if c.label == label), None)

    max_body = gateway.max_body_mb * 1024 * 1024
    tools = settings.model_copy(
        update={"tools": settings.tools.model_copy(update={"profile": gateway.profile})}
    )
    mcp = build_gateway_app(tools, started, max_body)
    mcp.router.routes.extend(
        RestDoor(core, digest, gateway.profile, lambda: addresses[-1]).routes()
    )
    guard = Guard(
        RequestBodyLimitMiddleware(mcp, max_body),
        tokens,
        audit,
        RateLimiter(gateway.requests_per_minute, gateway.burst),
        port=port,
        allowed_origins=gateway.allowed_origins,
        any_ip=not is_loopback(host),
    )

    def announce_address(url: str) -> None:
        addresses.append(url)
        guard.allow_url(url)

    return guard, announce_address


def _listen(host: str, port: int) -> socket.socket:
    """Bind first, so a port in use is a clear error before anything else happens."""
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    listener = socket.socket(family, socket.SOCK_STREAM)
    try:
        if os.name == "posix":
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((host.strip("[]"), port))
    except OSError as exc:
        listener.close()
        raise GatewayError(
            f"Cannot listen on {host}:{port}: {exc.strerror or exc}.",
            hint="Stop the program that uses the port, or choose another one with --port.",
        ) from exc
    return listener


def run_gateway(settings: ForgeSettings, exposure: Exposure, announce: Announce) -> None:
    """Serve until Ctrl-C, SIGTERM or ``forge gateway stop``.

    ``announce`` is called once, when the gateway can be reached.
    """
    asyncio.run(serve(settings, exposure, announce))


async def serve(settings: ForgeSettings, exposure: Exposure, announce: Announce) -> None:
    home = settings.resolved_home
    state = RunState(home)
    other = state.current()
    if other is not None:
        raise GatewayError(
            f"A gateway is already running at {other.url} (process {other.pid}).",
            hint="Stop it first: forge gateway stop",
        )
    if exposure.oauth and not exposure.tunnel:  # tunnels always give an https address
        check_issuer(exposure.public_url or f"http://{exposure.host}")
    listener = _listen(exposure.host, settings.gateway.port)
    port = int(listener.getsockname()[1])
    tokens, codes = TokenStore(home), LoginCodes(home)
    audit = AuditLog(home, settings.gateway.audit_max_mb * 1_000_000)
    app, announce_address = build_guarded_app(settings, tokens, audit, port, exposure.host)
    server = _Server(
        uvicorn.Config(
            app,
            log_level=settings.logging.level.lower(),
            log_config=None,  # logs go through ours: stderr and the log file, redacted
            access_log=False,
            server_header=False,
            # X-Forwarded-For is whatever the caller wrote; believing it would let one caller pose
            # as many addresses and get around the limit on refused requests.
            proxy_headers=False,
            timeout_keep_alive=KEEP_ALIVE_S,
            timeout_graceful_shutdown=CLOSE_CONNECTIONS_AFTER_S,
        )
    )
    stop = asyncio.Event()
    _stop_on_signals(stop)
    serving = asyncio.create_task(server.serve(sockets=[listener]))
    tunnel: Tunnel | None = None
    published = False
    try:
        while not server.started:
            if serving.done():
                await serving
                raise GatewayError("The gateway could not start; see the log.")
            await asyncio.sleep(0.02)
        needs_token = not exposure.oauth and not tokens.clients()
        new_token = tokens.add(FIRST_CLIENT) if needs_token else None
        public = exposure.public_url
        if exposure.tunnel:  # only now, when a token exists and the guard answers
            tunnel = Tunnel(exposure.tunnel, port)
            public = await tunnel.start()
        if public:
            announce_address(public)
        shown = "127.0.0.1" if is_loopback(exposure.host) else exposure.host
        local_url = f"http://{shown}:{port}"
        login_code = None
        if exposure.oauth:
            hosts = settings.gateway.oauth_redirect_hosts
            app.open_login(OAuthDoor(public or local_url, GrantStore(home), codes, audit, hosts))
            login_code = codes.create()
        info = RunInfo(
            run_id=new_ulid(), pid=os.getpid(), started_at=now_iso(), url=local_url,
            public_url=public, tunnel=exposure.tunnel, exposed=exposure.is_exposed,
            profile=settings.gateway.profile, oauth=exposure.oauth,
        )  # fmt: skip
        state.publish(info)
        published = True
        audit.write("started", url=info.url, public_url=public, tunnel=exposure.tunnel)
        announce(Started(info, new_token, login_code))
        while not (stop.is_set() or serving.done() or state.stop_requested(info.run_id)):
            if tunnel is not None and not tunnel.running:
                raise GatewayError(f"{tunnel.kind.name} stopped, so the gateway stopped too.")
            state.beat()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), BEAT_S)
    finally:
        if tunnel is not None:  # close the public door first
            await tunnel.stop()
        server.should_exit = True
        with contextlib.suppress(asyncio.CancelledError):
            await serving
        listener.close()
        if published:
            audit.write("stopped")
            state.clear()
        codes.clear()


def _stop_on_signals(stop: asyncio.Event) -> None:
    loop = asyncio.get_running_loop()
    for number in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(number, stop.set)
        except NotImplementedError:  # Windows
            signal.signal(number, lambda *_: loop.call_soon_threadsafe(stop.set))
