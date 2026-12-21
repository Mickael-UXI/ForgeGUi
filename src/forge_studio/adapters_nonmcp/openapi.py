"""The OpenAPI 3.1 description of the REST door, generated from the registry.

OpenAPI 3.1 uses JSON Schema 2020-12, so the tools' own schemas are used as they are. Every tool
is its own operation, because consumers turn operations into functions; one generic "invoke"
operation would hide all arguments.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from pydantic.json_schema import JsonSchemaMode, models_json_schema

from forge_studio import __version__
from forge_studio.catalog import NEEDS_CONFIRMATION, risk_of
from forge_studio.tools.registry import ToolDefinition

REF = "#/components/schemas/{model}"
DEFAULT_SERVER_URL = "http://127.0.0.1:8766"
JOB_TOOL = "forge_get_job_status"

DESCRIPTION = (
    "Create, inspect, render and export 3D assets with a headless Blender on the machine that "
    "runs Forge. Every call needs the bearer token of the gateway. A tool answers with one "
    "envelope: `ok`, `summary`, `data`, `error`. Files named in an answer are on that machine."
)
# What an HTTP status means for a tool call; `http_status` picks one from the error code.
FAILURES = {
    "404": "Something named in the request does not exist.",
    "409": "The tool needs `confirm=true`, or the target already exists.",
    "422": "The arguments are not valid, or the tool refused or failed. See `error`.",
    "503": "Blender is missing, busy or crashed.",
}
UNAUTHORIZED = {"description": "The bearer token is missing or wrong."}
TOO_MANY = {"description": "Too many requests; see the Retry-After header."}

_CONFLICTS = frozenset(
    {"CONFIRMATION_REQUIRED", "FILE_EXISTS", "MATERIAL_EXISTS", "PROJECT_EXISTS"}
)
_UNAVAILABLE = frozenset(
    {"BLENDER_NOT_FOUND", "WORKER_START_FAILED", "WORKER_CRASHED", "WORKER_TIMEOUT"}
)


def http_status(error_code: str) -> int:
    """The HTTP status of a tool that failed with ``error_code``."""
    if error_code.endswith("NOT_FOUND") and error_code not in _UNAVAILABLE:
        return 404
    if error_code in _CONFLICTS:
        return 409
    if error_code in _UNAVAILABLE:
        return 503
    return 500 if error_code == "INTERNAL_ERROR" else 422


def build_openapi(
    tools: Iterable[ToolDefinition], server_url: str = DEFAULT_SERVER_URL
) -> dict[str, Any]:
    tools = list(tools)
    models: list[tuple[type[Any], JsonSchemaMode]] = []
    for tool in tools:
        models += [(tool.input_model, "validation"), (tool.result_model, "serialization")]
    names, definitions = models_json_schema(models, ref_template=REF)
    paths: dict[str, Any] = {}
    for tool in tools:
        paths[f"/v1/tools/{tool.name}/invoke"] = {
            "post": _operation(
                tool,
                names[(tool.input_model, "validation")],
                names[(tool.result_model, "serialization")],
            )
        }
    paths |= _fixed_paths()
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "Forge Studio",
            "version": __version__,
            "description": DESCRIPTION,
            "license": {"name": "MIT", "identifier": "MIT"},
        },
        "servers": [{"url": server_url}],
        "security": [{"bearer": []}],
        "tags": [{"name": group} for group in sorted({t.group for t in tools} | {"gateway"})],
        "paths": paths,
        "components": {
            "securitySchemes": {"bearer": {"type": "http", "scheme": "bearer"}},
            "schemas": definitions["$defs"],
        },
    }


def _json(schema: dict[str, Any], description: str) -> dict[str, Any]:
    return {"description": description, "content": {"application/json": {"schema": schema}}}


def _operation(
    tool: ToolDefinition, arguments: dict[str, Any], result: dict[str, Any]
) -> dict[str, Any]:
    operation: dict[str, Any] = {
        "operationId": tool.name,
        "summary": tool.title,
        "description": tool.description,
        "tags": [tool.group],
        "requestBody": {
            "required": bool(tool.input_model.model_json_schema().get("required")),
            "content": {"application/json": {"schema": arguments}},
        },
        "responses": {
            "200": _json(result, "The tool ran."),
            "401": UNAUTHORIZED,
            **{status: _json(result, text) for status, text in FAILURES.items()},
            "429": TOO_MANY,
        },
    }
    if risk_of(tool) in NEEDS_CONFIRMATION:
        operation["parameters"] = [
            {
                "name": "confirm",
                "in": "query",
                "description": f"Must be true: this tool is marked {risk_of(tool)}.",
                "schema": {"type": "boolean", "default": False},
            }
        ]
    return operation


def _fixed_paths() -> dict[str, Any]:
    profile = {
        "name": "profile",
        "in": "query",
        "description": "Tool profile; the gateway's own when left out.",
        "schema": {"type": "string"},
    }
    named = {"in": "path", "required": True, "schema": {"type": "string"}}
    anything = {"type": "object"}

    def get(operation_id: str, summary: str, answer: dict[str, Any], *parameters: Any) -> Any:
        return {
            "get": {
                "operationId": operation_id,
                "summary": summary,
                "tags": ["gateway"],
                "parameters": list(parameters),
                "responses": {
                    "200": answer,
                    "401": UNAUTHORIZED,
                    "404": _json(anything, "It does not exist."),
                    "429": TOO_MANY,
                },
            }
        }

    events = {
        "description": "Server-sent events named `job`, one for each change of a job.",
        "content": {"text/event-stream": {"schema": {"type": "string"}}},
    }
    return {
        "/v1/tools": get("list_tools", "List the tools", _json(anything, "The tools."), profile),
        "/v1/tools/{name}": get(
            "get_tool", "Describe one tool", _json(anything, "The tool."), named | {"name": "name"}
        ),
        "/v1/jobs/{id}": get(
            "get_job", "State and progress of a job", _json(anything, "The job."),
            named | {"name": "id"},
        ),
        "/v1/events": get("watch_jobs", "Follow all jobs", events),
    }  # fmt: skip
