"""MCP protocol behaviour through the official SDK client, in memory (no subprocess).

Everything here goes over the real MCP message layer: schema validation, structured output,
progress notifications, resources and prompts. Blender-backed cases are marked ``blender``.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest
from mcp.client import Client

from forge_studio.mcp_adapter import build_server
from forge_studio.tools.registry import discover_tools
from tests.conftest import make_settings

SNAPSHOT = Path(__file__).parent / "snapshots" / "tools.json"
ENVELOPE_KEYS = {
    "ok", "summary", "data", "warnings", "artifacts", "next_steps",
    "job_id", "timing_ms", "correlation_id", "error",
}  # fmt: skip


@asynccontextmanager
async def connected(home: Path, launcher: str = "auto") -> AsyncIterator[Client]:
    """An in-memory MCP client. Opened inside the test body so anyio scopes stay in one task."""
    async with Client(build_server(make_settings(home, launcher))) as c:
        yield c


def _text(result: Any) -> str:
    return str(result.content[0].text)


# ---- tool listing and schemas (no Blender needed) -------------------------------------


async def test_every_registered_tool_is_listed_with_a_strict_schema(forge_home: Path) -> None:
    async with connected(forge_home) as light_client:
        listed = (await light_client.list_tools()).tools
        assert {t.name for t in listed} == {t.name for t in discover_tools()}
        assert len(listed) >= 18
        for tool in listed:
            assert tool.name.startswith("forge_"), tool.name
            assert tool.input_schema.get("additionalProperties") is False, (
                f"{tool.name}: extra args allowed"
            )
            assert tool.output_schema is not None, f"{tool.name}: no output schema"
            assert tool.annotations is not None, f"{tool.name}: no annotations"
            for key, prop in tool.input_schema.get("properties", {}).items():
                assert prop.get("description"), f"{tool.name}.{key} has no description"
            # what / when / returns, as the spec requires of every description
            low = (tool.description or "").lower()
            assert "when to use:" in low and "returns:" in low and "engine:" in low, tool.name


async def test_annotations_match_what_the_tools_do(forge_home: Path) -> None:
    async with connected(forge_home) as light_client:
        by_name = {t.name: t for t in (await light_client.list_tools()).tools}
        for name in (
            "forge_server_info",
            "forge_inspect_scene",
            "forge_list_projects",
            "forge_get_job_status",
        ):
            ann = by_name[name].annotations
            assert ann is not None and ann.read_only_hint is True, name
        assert by_name["forge_delete_object"].annotations.destructive_hint is True
        assert by_name["forge_cancel_job"].annotations.destructive_hint is True
        for tool in by_name.values():
            assert tool.annotations.open_world_hint is False, (
                f"{tool.name}: core makes no network calls"
            )


def _snapshot_of(tools: list[Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for t in sorted(tools, key=lambda x: x.name):
        out[t.name] = {
            "description": t.description,
            "annotations": t.annotations.model_dump(exclude_none=True) if t.annotations else None,
            "input_schema": t.input_schema,
            "output_schema_sha256": hashlib.sha256(
                json.dumps(t.output_schema, sort_keys=True).encode()
            ).hexdigest(),
        }
    return out


async def test_tool_schemas_match_the_committed_snapshot(forge_home: Path) -> None:
    async with connected(forge_home) as light_client:
        """A tool's public contract must not change by accident.

        Intentional changes: run ``FORGE_UPDATE_SNAPSHOTS=1 pytest tests/protocol`` and commit the diff.
        """
        current = _snapshot_of((await light_client.list_tools()).tools)
        if os.environ.get("FORGE_UPDATE_SNAPSHOTS") == "1" or not SNAPSHOT.exists():
            SNAPSHOT.write_text(
                json.dumps(current, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
            pytest.skip("snapshot written; re-run to compare")
        expected = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        assert sorted(current) == sorted(expected), "tools were added or removed"
        changed = [n for n in current if current[n] != expected[n]]
        assert not changed, (
            f"public contract changed for {changed}; update the snapshot if intended"
        )


async def test_resources_and_prompts_are_exposed(forge_home: Path) -> None:
    async with connected(forge_home) as light_client:
        resources = {str(r.uri) for r in (await light_client.list_resources()).resources}
        templates = {
            t.uri_template
            for t in (await light_client.list_resource_templates()).resource_templates
        }
        assert {"forge://projects", "forge://docs/tool-guide"} <= resources
        assert templates == {"forge://project/{project_id}/assets", "forge://asset/{asset_id}"}
        guide = (await light_client.read_resource("forge://docs/tool-guide")).contents[0].text
        assert "forge_render_preview" in guide
        prompts = {p.name for p in (await light_client.list_prompts()).prompts}
        assert prompts == {"forge_build_simple_scene", "forge_review_scene"}
        built = await light_client.get_prompt(
            "forge_build_simple_scene", {"description": "a red cube"}
        )
        assert "a red cube" in built.messages[0].content.text


async def test_server_info_is_a_valid_envelope(forge_home: Path) -> None:
    async with connected(forge_home) as light_client:
        result = await light_client.call_tool("forge_server_info", {})
        assert not result.is_error
        env = result.structured_content
        assert env is not None and set(env) == ENVELOPE_KEYS
        assert env["ok"] is True and env["correlation_id"] and env["error"] is None
        assert env["data"]["tool_count"] >= 18
        assert env["data"]["name"] == "forge-studio-mcp"
        assert env["data"]["conventions"]
        assert _text(result).startswith(env["summary"]), "text content leads with the summary"


async def test_unknown_arguments_are_rejected_by_the_sdk_layer(forge_home: Path) -> None:
    async with connected(forge_home) as light_client:
        """Schema violations are rejected before our code runs, as a plain SDK error (documented)."""
        result = await light_client.call_tool("forge_server_info", {"bogus": 1})
        assert result.is_error
        assert "bogus" in _text(result) or "extra" in _text(result).lower()


async def test_domain_errors_come_back_as_structured_envelopes(forge_home: Path) -> None:
    async with connected(forge_home) as light_client:
        result = await light_client.call_tool(
            "forge_get_job_status", {"job_id": "01ZZZZZZZZZZZZZZZZZZZZZZZZ"}
        )
        assert result.is_error
        env = result.structured_content
        assert env is not None and env["ok"] is False
        assert env["error"]["code"] == "JOB_NOT_FOUND"
        assert env["error"]["message"] and "Traceback" not in json.dumps(env)
        assert env["correlation_id"]


async def test_stack_traces_and_paths_never_leak_into_errors(forge_home: Path) -> None:
    async with connected(forge_home) as light_client:
        result = await light_client.call_tool("forge_open_project", {"project": "../../etc/passwd"})
        blob = json.dumps(result.structured_content or _text(result))
        assert "Traceback" not in blob and 'File "' not in blob
        assert result.is_error


# ---- with a real Blender ---------------------------------------------------------------


@pytest.mark.blender
async def test_tools_work_through_the_protocol_with_progress(
    forge_home: Path, launcher: str
) -> None:
    async with connected(forge_home, launcher) as client:
        progress: list[tuple[float, float | None, str | None]] = []

        async def on_progress(p: float, total: float | None, msg: str | None) -> None:
            progress.append((p, total, msg))

        created = await client.call_tool(
            "forge_create_3d_object", {"primitive": "cube", "name": "RedCube", "color": "red"}
        )
        assert (
            not created.is_error
            and created.structured_content["data"]["object"]["name"] == "RedCube"
        )
        render = await client.call_tool(
            "forge_render_preview", {"width": 96, "height": 96}, progress_callback=on_progress
        )
        assert not render.is_error, _text(render)
        assert render.structured_content["data"]["image"]["nonblank"] is True
        assert progress, "a render must report progress to the client"
        assert [p for p, _, _ in progress] == sorted(p for p, _, _ in progress), (
            "progress is monotonic"
        )


@pytest.mark.blender
async def test_json_string_arguments_are_tolerated(forge_home: Path, launcher: str) -> None:
    async with connected(forge_home, launcher) as client:
        """Some MCP clients send arrays as JSON strings; the server must accept them."""
        result = await client.call_tool(
            "forge_create_3d_object",
            {"primitive": "uv_sphere", "dimensions": "[1,1,1]", "location": "[2,0,0.5]"},
        )
        assert not result.is_error, _text(result)
        assert result.structured_content["data"]["object"]["location"] == [2.0, 0.0, 0.5]


@pytest.mark.blender
async def test_resources_reflect_real_state(forge_home: Path, launcher: str) -> None:
    async with connected(forge_home, launcher) as client:
        await client.call_tool("forge_create_project", {"name": "Res Test"})
        await client.call_tool("forge_create_3d_object", {"primitive": "cube"})
        exported = await client.call_tool("forge_export_asset", {"format": "glb", "name": "crate"})
        asset_id = exported.structured_content["data"]["asset"]["id"]
        projects = json.loads((await client.read_resource("forge://projects")).contents[0].text)
        assert [p["slug"] for p in projects] == ["res-test"]
        detail = json.loads(
            (await client.read_resource(f"forge://asset/{asset_id}")).contents[0].text
        )
        assert detail["name"] == "crate" and len(detail["exports"]) == 1
