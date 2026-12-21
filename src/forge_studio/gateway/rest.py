"""The REST door: the same tools as MCP, for programs that only speak HTTP and JSON."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from typing import Any

from pydantic import BaseModel
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Route

from forge_studio.adapters_nonmcp.openapi import JOB_TOOL, build_openapi, http_status
from forge_studio.adapters_nonmcp.schemas import to_jsonschema
from forge_studio.catalog import NEEDS_CONFIRMATION, describe, get_tool, risk_of
from forge_studio.context import AppContext
from forge_studio.errors import ConfirmationRequired, ForgeError, ToolNotFound, ValidationFailed
from forge_studio.gateway.guard import origin_of
from forge_studio.mcp_adapter.http_security import CLIENT_SCOPE_KEY
from forge_studio.models.common import ToolResult
from forge_studio.models.jobs import JobRecord
from forge_studio.profiles import PROFILES, tools_in
from forge_studio.tools.registry import ToolDefinition
from forge_studio.tools.runner import error_result, parse_arguments, run_tool

HEARTBEAT_S = 15.0
MAX_WATCHERS = 16
MAX_QUEUED_EVENTS = 256


def reply(result: ToolResult[Any]) -> JSONResponse:
    status = 200 if result.error is None else http_status(result.error.code)
    return JSONResponse(result.model_dump(mode="json"), status_code=status)


def failure(exc: ForgeError) -> JSONResponse:
    return reply(error_result(exc, None))


class RestDoor:
    """Handlers. ``get_app`` returns the running core; ``digest_of`` tells which token a
    client has now, so an event stream ends when that token is replaced or removed."""

    def __init__(
        self,
        get_app: Callable[[], AppContext],
        digest_of: Callable[[str], str | None],
        profile: str,
        public_url: Callable[[], str],
    ) -> None:
        self._app = get_app
        self._digest_of = digest_of
        self._profile = profile
        self._public_url = public_url
        self._watchers = 0

    def routes(self) -> list[Route]:
        return [
            Route("/healthz", self.health, methods=["GET"]),
            Route("/openapi.json", self.openapi, methods=["GET"]),
            Route("/v1/tools", self.tools, methods=["GET"]),
            Route("/v1/tools/{name}", self.tool, methods=["GET"]),
            Route("/v1/tools/{name}/invoke", self.invoke, methods=["POST"]),
            Route("/v1/jobs/{id}", self.job, methods=["GET"]),
            Route("/v1/events", self.events, methods=["GET"]),
        ]

    async def health(self, request: Request) -> Response:
        return JSONResponse({"ok": True})

    async def openapi(self, request: Request) -> Response:
        try:
            tools = self._chosen(request)
        except ForgeError as exc:
            return failure(exc)
        return JSONResponse(build_openapi(tools, origin_of(self._public_url())))

    async def tools(self, request: Request) -> Response:
        try:
            tools = self._chosen(request)
        except ForgeError as exc:
            return failure(exc)
        return JSONResponse({"count": len(tools), "tools": [describe(t).as_dict() for t in tools]})

    async def tool(self, request: Request) -> Response:
        try:
            return JSONResponse(to_jsonschema(self._named(request)))
        except ForgeError as exc:
            return failure(exc)

    async def invoke(self, request: Request) -> Response:
        try:
            definition = self._named(request)
            confirmed = request.query_params.get("confirm", "").lower() == "true"
            if risk_of(definition) in NEEDS_CONFIRMATION and not confirmed:
                raise ConfirmationRequired(
                    f"{definition.name} is marked {risk_of(definition)}.",
                    hint="Repeat the request with ?confirm=true if the user wants this.",
                )
            arguments = parse_arguments(definition, await _json_object(request))
        except ForgeError as exc:
            return failure(exc)
        return await self._run(request, definition, arguments)

    async def job(self, request: Request) -> Response:
        definition = get_tool(JOB_TOOL)
        assert definition is not None
        try:
            arguments = parse_arguments(definition, {"job_id": request.path_params["id"]})
        except ForgeError as exc:
            return failure(exc)
        return await self._run(request, definition, arguments)

    async def events(self, request: Request) -> Response:
        if self._watchers >= MAX_WATCHERS:
            busy = {"code": "TOO_MANY_STREAMS", "message": "Too many open event streams."}
            return JSONResponse({"ok": False, "error": busy}, status_code=503)
        return StreamingResponse(
            self._job_events(request.scope[CLIENT_SCOPE_KEY]),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    async def _job_events(self, client: str) -> AsyncIterator[str]:
        queue: asyncio.Queue[JobRecord] = asyncio.Queue(MAX_QUEUED_EVENTS)

        def remember(record: JobRecord) -> None:
            if queue.full():  # a slow reader loses the oldest news, never the newest
                queue.get_nowait()
            queue.put_nowait(record)

        digest = self._digest_of(client)
        stop = self._app().jobs.watch(remember)
        self._watchers += 1
        try:
            yield ": connected\n\n"
            while digest is not None and self._digest_of(client) == digest:
                try:
                    record = await asyncio.wait_for(queue.get(), HEARTBEAT_S)
                except TimeoutError:
                    yield ": still here\n\n"
                    continue
                news = record.model_dump(
                    mode="json", include={"id", "tool", "state", "progress", "stage"}
                )
                yield f"event: job\ndata: {json.dumps(news)}\n\n"
        finally:
            self._watchers -= 1
            stop()

    async def _run(
        self, request: Request, definition: ToolDefinition, arguments: BaseModel
    ) -> Response:
        client = request.scope[CLIENT_SCOPE_KEY]
        return reply(await run_tool(definition, self._app(), arguments, client=client))

    def _chosen(self, request: Request) -> list[ToolDefinition]:
        profile = request.query_params.get("profile", self._profile)
        if profile not in PROFILES:
            raise ValidationFailed(
                f"There is no profile {profile!r}.", hint=f"Choose one of: {', '.join(PROFILES)}."
            )
        return tools_in(profile)

    def _named(self, request: Request) -> ToolDefinition:
        definition = get_tool(request.path_params["name"])
        if definition is None:
            raise ToolNotFound(f"There is no tool called {request.path_params['name']!r}.")
        return definition


async def _json_object(request: Request) -> dict[str, Any]:
    body = await request.body()
    if not body.strip():
        return {}
    kind = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if kind != "application/json":
        raise ValidationFailed("Send the arguments as application/json.")
    try:
        value = json.loads(body)
    except (ValueError, RecursionError) as exc:
        raise ValidationFailed(f"The body is not valid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ValidationFailed("The body must be one JSON object with the tool's arguments.")
    return value
