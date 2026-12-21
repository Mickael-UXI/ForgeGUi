from __future__ import annotations

import asyncio
import logging
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from forge_studio.errors import ObjectNotFound
from forge_studio.models.common import ToolInput, ToolOutput
from forge_studio.security.secrets import REDACTED, read_secret, redact, redact_text
from forge_studio.tools.registry import ToolDefinition, ToolHints
from forge_studio.tools.runner import result_to_text, run_tool

APP = SimpleNamespace(on_tool_call=None)  # all the runner needs of an AppContext


def test_redact_masks_secret_keys_recursively() -> None:
    data = {"api_key": "abc123456", "nested": [{"Authorization": "Bearer abcdefgh"}], "ok": 1}
    out = redact(data)
    assert out["api_key"] == REDACTED
    assert out["nested"][0]["Authorization"] == REDACTED
    assert out["ok"] == 1
    assert data["api_key"] == "abc123456"  # input untouched


@pytest.mark.parametrize(
    "text",
    ["token=abcdef123456", "Bearer abcdef123456", "password: hunter2hunter2", "api_key=XYZXYZXYZ"],
)
def test_redact_text_masks_inline_secrets(text: str) -> None:
    out = redact_text(f"calling with {text} now")
    assert REDACTED in out
    assert "abcdef123456" not in out and "hunter2hunter2" not in out and "XYZXYZXYZ" not in out


def test_redact_leaves_ordinary_text_alone() -> None:
    assert redact_text("Created cube 'RedCube' (12 tris)") == "Created cube 'RedCube' (12 tris)"


def test_read_secret_prefers_environment() -> None:
    assert read_secret("MY_KEY", {"MY_KEY": "v"}) == "v"


class _In(ToolInput):
    n: int = 1


class _Data(BaseModel):
    value: int = 0


def _definition(handler: Any) -> ToolDefinition:
    return ToolDefinition(
        name="forge_test_tool", title="t", group="test", description="d",
        input_model=_In, data_model=_Data, handler=handler, hints=ToolHints(),
    )  # fmt: skip


async def test_success_envelope() -> None:
    async def ok(app: Any, params: Any, ctx: Any) -> ToolOutput[_Data]:
        return ToolOutput(summary="done", data=_Data(value=7), next_steps=["forge_x"])

    result = await run_tool(_definition(ok), APP, _In())  # type: ignore[arg-type]
    assert result.ok and result.summary == "done" and result.data.value == 7
    assert result.timing_ms is not None and result.timing_ms >= 0
    assert result.correlation_id and len(result.correlation_id) == 26


async def test_forge_error_becomes_structured_error() -> None:
    async def fail(app: Any, params: Any, ctx: Any) -> ToolOutput[_Data]:
        raise ObjectNotFound("No object 'X'.", hint="List objects first.")

    result = await run_tool(_definition(fail), APP, _In())  # type: ignore[arg-type]
    assert not result.ok
    assert result.error is not None
    assert result.error.code == "OBJECT_NOT_FOUND"
    assert result.error.hint == "List objects first."
    assert result.summary.startswith("OBJECT_NOT_FOUND")


async def test_unexpected_exception_never_leaks_details(caplog: pytest.LogCaptureFixture) -> None:
    async def crash(app: Any, params: Any, ctx: Any) -> ToolOutput[_Data]:
        raise RuntimeError("secret internal path /home/alice/.ssh/id_rsa")

    with caplog.at_level(logging.ERROR, logger="forge_studio"):
        result = await run_tool(_definition(crash), APP, _In())  # type: ignore[arg-type]
    text = result_to_text(result)
    assert result.error is not None and result.error.code == "INTERNAL_ERROR"
    assert "id_rsa" not in text and "Traceback" not in text and "RuntimeError" not in text
    assert result.correlation_id in text  # lets the user find the server-side log line


async def test_pydantic_validation_error_is_mapped() -> None:
    async def bad(app: Any, params: Any, ctx: Any) -> ToolOutput[_Data]:
        _In.model_validate({"n": "not-an-int"})
        raise AssertionError("unreachable")

    result = await run_tool(_definition(bad), APP, _In())  # type: ignore[arg-type]
    assert result.error is not None and result.error.code == "VALIDATION_ERROR"


async def test_cancellation_propagates() -> None:
    async def slow(app: Any, params: Any, ctx: Any) -> ToolOutput[_Data]:
        await asyncio.sleep(30)
        raise AssertionError("unreachable")

    task = asyncio.create_task(run_tool(_definition(slow), APP, _In()))  # type: ignore[arg-type]
    await asyncio.sleep(0.05)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_logging_at_info_does_not_crash_and_redacts_arguments(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Regression: an `extra` key named `args` is reserved by logging and crashed every call."""

    class SecretIn(ToolInput):
        api_key: str = "sk-supersecretvalue"

    async def ok(app: Any, params: Any, ctx: Any) -> ToolOutput[_Data]:
        return ToolOutput(summary="ok", data=_Data())

    definition = ToolDefinition(
        name="forge_test_tool", title="t", group="test", description="d",
        input_model=SecretIn, data_model=_Data, handler=ok, hints=ToolHints(),
    )  # fmt: skip
    forge_logger = logging.getLogger("forge_studio")
    previous = forge_logger.propagate
    forge_logger.propagate = True  # setup_logging() disables propagation; caplog needs it
    try:
        with caplog.at_level(logging.INFO, logger="forge_studio"):
            result = await run_tool(definition, APP, SecretIn())  # type: ignore[arg-type]
    finally:
        forge_logger.propagate = previous
    assert result.ok
    record = next(r for r in caplog.records if r.getMessage() == "tool call")
    assert "sk-supersecretvalue" not in str(record.tool_args)  # type: ignore[attr-defined]


def test_result_to_text_truncates_large_data() -> None:
    from forge_studio.models.common import ToolResult

    class Big(BaseModel):
        blob: str

    result: ToolResult[Big] = ToolResult(ok=True, summary="s", data=Big(blob="x" * 50_000))
    text = result_to_text(result)
    assert len(text) < 8_000 and "truncated" in text


def test_validation_error_class_is_importable() -> None:
    assert issubclass(ValidationError, Exception)
