"""Turn a :class:`ToolDefinition` into an MCP SDK ``Tool``.

We build the SDK ``Tool`` by hand (instead of ``@server.tool()`` on a typed function) so the
input schema is exactly our Pydantic model's (``extra="forbid"``), and the output schema is the
documented envelope ``ToolResult[<data model>]``. Every call goes through :func:`run_tool`, so
errors are always structured envelopes with ``isError=true``, never stack traces.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.tools.base import Tool
from mcp.server.mcpserver.utilities.func_metadata import ArgModelBase, FuncMetadata
from mcp_types import CallToolResult, TextContent, ToolAnnotations
from pydantic import BaseModel, create_model

from forge_studio.mcp_adapter.http_security import CLIENT_SCOPE_KEY
from forge_studio.tools.registry import LOCAL_CLIENT, ToolDefinition
from forge_studio.tools.runner import result_to_text, run_tool

if TYPE_CHECKING:
    from forge_studio.context import AppContext


def app_from(ctx: Context[Any, Any]) -> AppContext:
    """The :class:`AppContext` created by the server lifespan."""
    return cast("AppContext", ctx.request_context.lifespan_context)


def client_of(ctx: Context[Any, Any]) -> str:
    """The gateway's name for the caller, or "local" when the call did not come through it."""
    request = ctx.request_context.request
    scope = getattr(request, "scope", None) or {}
    return str(scope.get(CLIENT_SCOPE_KEY, LOCAL_CLIENT))


def annotations_for(definition: ToolDefinition) -> ToolAnnotations:
    hints = definition.hints
    return ToolAnnotations(
        title=definition.title,
        readOnlyHint=hints.read_only,
        # The MCP spec only defines destructiveHint for non-read-only tools.
        destructiveHint=None if hints.read_only else hints.destructive,
        idempotentHint=hints.idempotent,
        openWorldHint=hints.open_world,
    )


def build_tool(definition: ToolDefinition) -> Tool:
    input_model = definition.input_model

    # The SDK validates arguments against ``arg_model`` (our model + its base class), including
    # the JSON-string pre-parse that Claude Desktop needs for arrays/objects.
    arg_model = create_model(f"{definition.name}_args", __base__=(ArgModelBase, input_model))

    async def wrapper(ctx: Context[Any, Any], **kwargs: Any) -> CallToolResult:
        app = app_from(ctx)
        params: BaseModel = input_model.model_construct(**kwargs)  # already validated by the SDK

        async def report(fraction: float, message: str) -> None:
            try:
                await ctx.report_progress(min(max(fraction, 0.0), 1.0), 1.0, message)
            except Exception:  # progress is best-effort and must never fail a tool
                return

        result = await run_tool(definition, app, params, report, client_of(ctx))
        return CallToolResult(
            content=[TextContent(type="text", text=result_to_text(result))],
            structured_content=result.model_dump(mode="json", exclude_none=False),
            is_error=not result.ok,
        )

    return Tool(
        fn=wrapper,
        name=definition.name,
        title=definition.title,
        description=definition.description,
        parameters=input_model.model_json_schema(),
        fn_metadata=FuncMetadata(
            arg_model=arg_model,
            output_schema=definition.result_model.model_json_schema(mode="serialization"),
        ),
        is_async=True,
        context_kwarg="ctx",
        annotations=annotations_for(definition),
    )
