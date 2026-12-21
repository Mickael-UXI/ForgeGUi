"""Tool definitions for AIs without MCP: correct for the vendor and still accepted by Forge."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from syrupy.assertion import SnapshotAssertion

from forge_studio.adapters_nonmcp.schemas import (
    FORMATS,
    GEMINI_KEYWORDS,
    OPENAI_MAX_DESCRIPTION,
    export_tools,
    inline_refs,
    shorten,
)
from forge_studio.catalog import all_tools, get_tool
from forge_studio.errors import ValidationFailed
from forge_studio.tools.runner import parse_arguments

TOOLS = all_tools()
# Everything google.genai.types.Schema 3.12.0 has that we may emit.
GEMINI_ALLOWED = {*GEMINI_KEYWORDS, "type", "anyOf", "items", "nullable", "properties", "required"}
GEMINI_TYPES = {"STRING", "NUMBER", "INTEGER", "BOOLEAN", "ARRAY", "OBJECT"}


def subschemas(schema: dict[str, Any]) -> Iterator[dict[str, Any]]:
    yield schema
    for child in (schema.get("properties") or {}).values():
        yield from subschemas(child)
    for child in schema.get("anyOf") or []:
        yield from subschemas(child)
    if isinstance(schema.get("items"), dict):
        yield from subschemas(schema["items"])


def parameters(format_: str) -> dict[str, dict[str, Any]]:
    """Tool name -> the argument schema of that format."""
    out = {}
    for exported in export_tools(TOOLS, format_):
        entry = exported.get("function", exported)
        out[entry["name"]] = entry.get("parameters") or entry.get("input_schema") or {}
    return out


@pytest.mark.parametrize("format_", FORMATS)
def test_every_tool_is_exported_once_with_a_name_vendors_accept(format_: str) -> None:
    entries = [e.get("function", e) for e in export_tools(TOOLS, format_)]
    assert [e["name"] for e in entries] == [t.name for t in TOOLS]
    for entry in entries:
        assert re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", entry["name"])
        assert entry["description"].strip()
    json.dumps(entries)


@pytest.mark.parametrize("format_", ["openai", "openai-chat", "anthropic", "jsonschema"])
def test_json_schema_formats_are_valid_and_accept_the_examples(format_: str) -> None:
    schemas = parameters(format_)
    for tool in TOOLS:
        schema = schemas[tool.name]
        assert schema["type"] == "object"
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(tool.example)


@pytest.mark.parametrize("format_", ["openai", "openai-chat"])
def test_openai_definitions_have_no_references_and_short_descriptions(format_: str) -> None:
    for entry in export_tools(TOOLS, format_):
        function = entry.get("function", entry)
        assert function["strict"] is False
        assert len(function["description"]) <= OPENAI_MAX_DESCRIPTION
        text = json.dumps(function)
        for keyword in ('"$ref"', '"$defs"', '"oneOf"', '"discriminator"'):
            assert keyword not in text


def test_gemini_definitions_use_only_documented_fields() -> None:
    for name, schema in parameters("gemini").items():
        if not schema:  # a tool without arguments leaves `parameters` out
            tool = get_tool(name)
            assert tool is not None and not tool.input_model.model_fields
            continue
        for node in subschemas(schema):
            assert set(node) <= GEMINI_ALLOWED, name
            if "anyOf" in node:
                assert "type" not in node
                continue
            assert node["type"] in GEMINI_TYPES
            assert all(isinstance(value, str) for value in node.get("enum", []))
            if node["type"] == "OBJECT":
                assert node["properties"], "the API has refused objects without properties"
                assert set(node.get("required", [])) <= set(node["properties"])
                for key in node["properties"]:
                    assert re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]{0,63}", key)
            if node["type"] == "ARRAY":
                assert "type" in node["items"] or "anyOf" in node["items"]


def test_what_gemini_cannot_express_is_said_in_words() -> None:
    schema = parameters("gemini")
    width = schema["forge_bevel_edges"]["properties"]["width"]
    assert "Must be greater than 0." in width["description"]
    textures = schema["forge_create_pbr_material"]["properties"]["textures"]
    assert textures["nullable"] is True
    assert "normal" in textures["properties"], "a map with fixed keys becomes named properties"
    free_form = schema["forge_call_tool"]["properties"]["arguments"]
    assert free_form["type"] == "STRING"
    assert "JSON object" in free_form["description"]


def test_a_sample_of_each_format(snapshot: SnapshotAssertion) -> None:
    for name in ("forge_transform_object", "forge_call_tool"):
        tool = get_tool(name)
        assert tool is not None
        for format_ in ("openai", "openai-chat", "gemini", "anthropic"):
            assert json.dumps(export_tools([tool], format_)[0], indent=1) == snapshot(
                name=f"{format_}-{name}"
            )


def test_references_are_inlined_with_their_own_description_winning() -> None:
    schema = {
        "properties": {"a": {"$ref": "#/$defs/A", "description": "mine"}},
        "$defs": {
            "A": {"description": "theirs", "items": {"$ref": "#/$defs/B"}},
            "B": {"type": "number"},
        },
    }
    assert inline_refs(schema) == {
        "properties": {"a": {"description": "mine", "items": {"type": "number"}}}
    }
    with pytest.raises(ValueError, match="contains itself"):
        inline_refs({"$ref": "#/$defs/A", "$defs": {"A": {"items": {"$ref": "#/$defs/A"}}}})


def test_shorten_drops_whole_lines_first() -> None:
    assert shorten("one\ntwo\nthree", 100) == "one\ntwo\nthree"
    assert shorten("one\ntwo\nthree", 8) == "one\ntwo"
    assert shorten("a long first line", 10) == "a long..."


def test_arguments_sent_as_json_text_are_accepted_everywhere() -> None:
    tool = get_tool("forge_call_tool")
    assert tool is not None
    parsed = parse_arguments(tool, {"name": "forge_undo", "arguments": '{"a": 1}'})
    assert parsed.model_dump()["arguments"] == {"a": 1}
    with pytest.raises(ValidationFailed, match="nonsense"):
        parse_arguments(tool, {"name": "forge_undo", "nonsense": 1})
    material = get_tool("forge_create_pbr_material")
    assert material is not None
    kept = parse_arguments(material, {"name": "[1]"}).model_dump()
    assert kept["name"] == "[1]", "text that looks like JSON stays text where text is wanted"


# --- the vendors' own types (pip install -e ".[vendor-check]") ---------------------------------


def test_openai_sdk_accepts_the_definitions() -> None:
    pytest.importorskip("openai")
    from openai.types.chat import ChatCompletionFunctionToolParam
    from openai.types.responses import FunctionToolParam
    from pydantic import ConfigDict, TypeAdapter, with_config

    for type_, format_ in ((FunctionToolParam, "openai"),
                           (ChatCompletionFunctionToolParam, "openai-chat")):  # fmt: skip
        adapter = TypeAdapter(with_config(ConfigDict(extra="forbid"))(type_))
        for entry in export_tools(TOOLS, format_):
            adapter.validate_python(entry)


def test_anthropic_sdk_accepts_the_definitions() -> None:
    pytest.importorskip("anthropic")
    from anthropic.types import ToolParam
    from pydantic import ConfigDict, TypeAdapter, with_config

    adapter = TypeAdapter(with_config(ConfigDict(extra="forbid"))(ToolParam))
    for entry in export_tools(TOOLS, "anthropic"):
        adapter.validate_python(entry)


def test_google_sdk_accepts_the_definitions() -> None:
    types = pytest.importorskip("google.genai.types")
    for entry in export_tools(TOOLS, "gemini"):
        declaration = types.FunctionDeclaration.model_validate(entry)  # its models forbid extras
        again = declaration.model_dump(mode="json", exclude_none=True, by_alias=True)
        assert again == entry, "nothing was dropped or reinterpreted"
