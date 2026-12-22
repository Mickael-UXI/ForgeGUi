"""The MCP address that Claude Code connects to, open only while one of its turns runs."""

from __future__ import annotations

import base64
import secrets
from collections.abc import Callable
from typing import Any

from mcp.server.lowlevel import Server
from mcp.server.transport_security import TransportSecuritySettings
from mcp_types import (
    CallToolRequestParams,
    CallToolResult,
    ImageContent,
    ListToolsResult,
    PaginatedRequestParams,
    TextContent,
    Tool,
)
from starlette.applications import Starlette
from starlette.responses import JSONResponse

from forge_studio import __version__
from forge_studio.mcp_adapter.tool_binding import annotations_for
from forge_studio.studio.engines.base import Brief
from forge_studio.studio.turn import Turn

DOOR_PATH = "/agent/mcp"
_VISITOR = "forge_studio.visitor"

Visitor = tuple[Turn, Brief]


class AgentDoor:
    """An MCP server whose tools are those of the turn that the password belongs to."""

    def __init__(self) -> None:
        self._visitors: dict[str, Visitor] = {}

    def open(self, turn: Turn, brief: Brief, address: str) -> tuple[str, str, Callable[[], None]]:
        password = secrets.token_urlsafe(32)
        self._visitors[password] = (turn, brief)
        return address, password, lambda: self._visitors.pop(password, None) and None

    def build(self, routes: list[Any]) -> Starlette:
        """The whole web app: the MCP endpoint with ``routes`` beside it."""

        async def list_tools(ctx: Any, _: PaginatedRequestParams | None) -> ListToolsResult:
            _turn, brief = ctx.request.scope[_VISITOR]
            return ListToolsResult(
                tools=[
                    Tool(
                        name=tool.name, title=tool.title, description=tool.description,
                        input_schema=tool.input_model.model_json_schema(),
                        annotations=annotations_for(tool),
                    )
                    for tool in brief.tools
                ]
            )  # fmt: skip

        async def call_tool(ctx: Any, params: CallToolRequestParams) -> CallToolResult:
            turn, _brief = ctx.request.scope[_VISITOR]
            outcome = await turn.call_tool(params.name, dict(params.arguments or {}))
            pictures = [
                ImageContent(
                    type="image", mime_type=image.mime, data=base64.b64encode(image.data).decode()
                )
                for image in outcome.images
            ]
            return CallToolResult(
                content=[TextContent(type="text", text=outcome.text), *pictures],
                is_error=not outcome.ok,
            )

        server: Server[Any] = Server(
            "forge-studio", version=__version__, on_list_tools=list_tools, on_call_tool=call_tool
        )
        return server.streamable_http_app(
            streamable_http_path=DOOR_PATH,
            stateless_http=True,  # the password in every request says whose it is
            custom_starlette_routes=routes,
            # The Studio's own guard checks Host for every path.
            transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
        )

    async def admit(self, app: Any, scope: Any, receive: Any, send: Any) -> None:
        """Let a request for DOOR_PATH in when it carries the password of a running turn."""
        header = next((v for k, v in scope["headers"] if k == b"authorization"), b"").decode(
            "latin"
        )
        scheme, _, password = header.partition(" ")
        visitor = self._visitors.get(password) if scheme.lower() == "bearer" else None
        if visitor is None:
            await JSONResponse({"error": "unauthorized"}, status_code=401)(scope, receive, send)
            return
        await app({**scope, _VISITOR: visitor}, receive, send)
