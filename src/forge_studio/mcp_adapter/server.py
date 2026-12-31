"""Build and run the MCP server (stdio or streamable HTTP)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

import anyio
import uvicorn
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette

from forge_studio import __version__
from forge_studio.backends.base import BlenderBackend
from forge_studio.config import ForgeSettings
from forge_studio.context import AppContext
from forge_studio.errors import InternalError
from forge_studio.logging_setup import get_logger
from forge_studio.mcp_adapter.http_security import BearerAuthMiddleware, validate_bind
from forge_studio.mcp_adapter.resources import register_prompts, register_resources
from forge_studio.mcp_adapter.tool_binding import build_tool
from forge_studio.profiles import tools_in

log = get_logger("server")

SERVER_NAME = "forge-studio"
INSTRUCTIONS = (
    "Forge Studio MCP creates, inspects, renders and exports 3D assets with a headless Blender. "
    "All geometry is procedural (no AI generation yet). Units are metres, Z-up. "
    "Start with forge_server_info and forge_check_blender if unsure what is available; "
    "read forge://docs/tool-guide for the workflow. Always use object names that tools return."
)
HIDDEN_TOOLS = (
    " You see the {profile!r} part of the tools. When none fits, call forge_search_tools; it also "
    "finds tools that are not listed, and forge_call_tool runs them."
)


def build_server(
    settings: ForgeSettings,
    backend: BlenderBackend | None = None,
    on_stopped: Callable[[], None] | None = None,
    on_started: Callable[[AppContext], None] | None = None,
) -> MCPServer[AppContext]:
    """Create the MCP server. The :class:`AppContext` lives exactly as long as the server.

    ``on_started`` gets that context before the first request; ``on_stopped`` runs after all cleanup
    (jobs, worker, database) has finished.
    """

    profile = settings.tools.profile
    listed = tools_in(profile)
    instructions = INSTRUCTIONS
    if profile != "full":
        instructions += HIDDEN_TOOLS.format(profile=profile)

    live: list[AppContext] = []  # filled by the lifespan; resources read it (no module globals)

    def get_app() -> AppContext:
        if not live:
            raise InternalError("The server is not running yet.")
        return live[0]

    @asynccontextmanager
    async def lifespan(_server: MCPServer[AppContext]) -> AsyncIterator[AppContext]:
        app = AppContext(settings, backend)
        live.append(app)
        if on_started is not None:
            on_started(app)
        log.info("server ready", extra={"tools": len(listed), "home": str(app.home)})
        try:
            yield app
        finally:
            live.clear()
            # Shielded: a reply that cannot be written cancels the whole server, and that must not
            # cut the cleanup short, or unsaved work is lost.
            with anyio.CancelScope(shield=True):
                try:
                    await app.aclose()
                    log.info("server stopped")
                finally:
                    if on_stopped is not None:  # it ends the process after a stop signal
                        on_stopped()

    server: MCPServer[AppContext] = MCPServer(
        SERVER_NAME,
        title="Forge Studio MCP",
        description="Open-source 3D creation toolkit for AI assistants, backed by headless Blender.",
        instructions=instructions,
        version=__version__,
        tools=[build_tool(definition) for definition in listed],
        lifespan=lifespan,
        log_level=settings.logging.level,
    )
    register_resources(server, get_app)
    register_prompts(server)
    return server


def run_stdio(
    settings: ForgeSettings,
    on_stopped: Callable[[], None] | None = None,
    on_serving: Callable[[asyncio.Task[None]], None] | None = None,
) -> None:
    """Serve over stdio. stdout carries only protocol messages; logs go to stderr/files.

    ``on_serving`` gets the task that runs the server. Cancelling that task, and no other, ends the
    server with its cleanup: the tasks that talk to Blender stay alive while it runs.
    """
    server = build_server(settings, on_stopped=on_stopped)

    async def serve() -> None:
        task = asyncio.current_task()
        if on_serving is not None and task is not None:
            on_serving(task)
        await server.run_stdio_async()

    anyio.run(serve)


def build_gateway_app(
    settings: ForgeSettings, on_started: Callable[[AppContext], None], max_body_bytes: int
) -> Starlette:
    """The MCP endpoint of the remote gateway, without any protection: wrap it in the guard.

    Answers are plain JSON instead of event streams, because tunnels and proxies often hold
    streams back. The cost is that a client sees no progress messages.
    """
    return build_server(settings, on_started=on_started).streamable_http_app(
        json_response=True,
        max_request_body_size=max_body_bytes,
        # The guard checks Host and Origin for every path, not only for this endpoint.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )


def run_http(settings: ForgeSettings) -> None:
    """Serve streamable HTTP on ``settings.http`` (loopback by default, optional bearer token)."""
    http = settings.http
    validate_bind(http)
    server = build_server(settings)
    app: Any = server.streamable_http_app(host=http.host)
    if http.token is not None and http.token.get_secret_value():
        app = BearerAuthMiddleware(app, http.token.get_secret_value())
    else:
        log.warning("HTTP transport running WITHOUT an auth token (loopback only)")
    config = uvicorn.Config(
        app,
        host=http.host,
        port=http.port,
        log_level=settings.logging.level.lower(),
        access_log=False,
    )
    anyio.run(uvicorn.Server(config).serve)
