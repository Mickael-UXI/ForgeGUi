"""Run a tool: correlation id, timing, structured logging, error mapping, result envelope."""

from __future__ import annotations

import asyncio
import contextlib
import json
import time
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ValidationError

from forge_studio.errors import ForgeError, InternalError, ValidationFailed
from forge_studio.ids import new_ulid
from forge_studio.logging_setup import correlation_id_var, get_logger
from forge_studio.models.common import ErrorInfo, ToolResult
from forge_studio.security.secrets import redact
from forge_studio.tools.registry import (
    LOCAL_CLIENT,
    ReportFn,
    ToolCallContext,
    ToolCallEvent,
    ToolDefinition,
    _noop_report,
)

if TYPE_CHECKING:
    from forge_studio.context import AppContext

log = get_logger("tools")
MAX_TEXT_DATA_CHARS = 6000


def parse_arguments(definition: ToolDefinition, raw: dict[str, Any]) -> BaseModel:
    """Validate arguments that did not come through the MCP SDK.

    Like the SDK, accept a list or object that a client sent as JSON text; some models do that,
    and the Gemini export asks for it. Raises :class:`ValidationFailed` with one line per problem.
    """
    values = dict(raw)
    for name, value in raw.items():
        field = definition.input_model.model_fields.get(name)
        if field is None or field.annotation is str or not isinstance(value, str):
            continue
        with contextlib.suppress(ValueError, RecursionError):
            parsed = json.loads(value)
            if isinstance(parsed, list | dict):
                values[name] = parsed
    try:
        return definition.input_model.model_validate(values)
    except ValidationError as exc:
        problems = "; ".join(_pydantic_problems(exc))
        raise ValidationFailed(
            f"Invalid input for {definition.name}: {problems}",
            hint="forge_explain_tool shows the arguments a tool takes.",
        ) from exc


async def run_tool(
    definition: ToolDefinition,
    app: AppContext,
    params: BaseModel,
    report: ReportFn | None = None,
    client: str = LOCAL_CLIENT,
) -> ToolResult[Any]:
    """Execute ``definition`` and always return an envelope (errors included).

    ``client`` names the caller for the audit log; it never decides what the tool may do.
    """
    correlation_id = new_ulid()
    token = correlation_id_var.set(correlation_id)
    started = time.perf_counter()
    ctx = ToolCallContext(correlation_id, report or _noop_report, client)
    outcome = "ok"
    try:
        output = await definition.handler(app, params, ctx)
        result: ToolResult[Any] = ToolResult(
            ok=True, summary=output.summary, data=output.data, warnings=output.warnings,
            artifacts=output.artifacts, next_steps=output.next_steps, job_id=output.job_id,
            correlation_id=correlation_id,
        )  # fmt: skip
    except asyncio.CancelledError:
        outcome = "cancelled"
        raise
    except ForgeError as exc:
        outcome = f"error:{exc.code}"
        result = error_result(exc, correlation_id)
    except ValidationError as exc:
        outcome = "error:VALIDATION_ERROR"
        result = error_result(
            ValidationFailed("Invalid input: " + "; ".join(_pydantic_problems(exc))), correlation_id
        )
    except Exception:
        outcome = "error:INTERNAL_ERROR"
        log.exception("tool %s crashed", definition.name)  # traceback stays server-side
        result = error_result(
            InternalError("The tool failed unexpectedly.", details={"tool": definition.name}),
            correlation_id,
        )
    finally:
        correlation_id_var.reset(token)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        if app.on_tool_call is not None:
            app.on_tool_call(
                ToolCallEvent(client, definition.name, outcome, elapsed_ms, correlation_id)
            )
    result.timing_ms = elapsed_ms
    log.info(
        "tool call",
        extra={
            "tool": definition.name,
            "tool_args": redact(params.model_dump(mode="json")),
            "duration_ms": result.timing_ms,
            "outcome": outcome,
            "correlation_id": correlation_id,
        },
    )
    return result


def error_result(exc: ForgeError, correlation_id: str | None) -> ToolResult[Any]:
    payload = exc.to_payload(correlation_id)
    return ToolResult(
        ok=False,
        summary=f"{exc.code}: {exc.message}",
        error=ErrorInfo(
            code=payload["code"], message=exc.message, hint=exc.hint, details=exc.details
        ),
        correlation_id=correlation_id,
        next_steps=[],
    )


def _pydantic_problems(exc: ValidationError) -> list[str]:
    return [f"{'.'.join(str(p) for p in e['loc']) or 'input'}: {e['msg']}" for e in exc.errors()]


def result_to_text(result: ToolResult[Any]) -> str:
    """Human/LLM-readable rendering of an envelope (some clients only show text content)."""
    lines = [result.summary]
    if result.error is not None:
        if result.error.hint:
            lines.append(f"Hint: {result.error.hint}")
        if result.error.details:
            lines.append("Details: " + json.dumps(result.error.details, default=str)[:1500])
    else:
        if result.warnings:
            lines.append("Warnings:\n" + "\n".join(f"- {w}" for w in result.warnings))
        for artifact in result.artifacts:
            lines.append(
                f"Artifact: {artifact.path} ({artifact.kind}, {artifact.size_bytes} bytes)"
            )
        if result.job_id:
            lines.append(f"Job: {result.job_id}")
        if result.next_steps:
            lines.append("Next steps: " + ", ".join(result.next_steps))
        if result.data is not None:
            blob = json.dumps(
                result.data.model_dump(mode="json", exclude_none=True), separators=(",", ":")
            )
            if len(blob) > MAX_TEXT_DATA_CHARS:
                blob = blob[:MAX_TEXT_DATA_CHARS] + "...(truncated; see structuredContent)"
            lines.append("Data: " + blob)
    lines.append(f"[correlation_id={result.correlation_id}]")
    return "\n".join(lines)
