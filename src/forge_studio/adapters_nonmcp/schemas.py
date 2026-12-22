"""Tool definitions in the formats of the model vendors, generated from the registry.

A vendor that does not understand a JSON Schema keyword either ignores it or rejects the whole
request, so each format gets its own conversion. Dropping a constraint here is safe: Forge checks
the arguments again, with the full model, when the tool is called.

Sources (read in December 2026): the types of the vendors' own Python SDKs, openai 3.74.1,
anthropic 2.24.0 and google-genai 3.12.0. No request was sent to a vendor.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from copy import deepcopy
from typing import Any

from forge_studio.catalog import risk_of
from forge_studio.tools.registry import ToolDefinition

Schema = dict[str, Any]

JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
# Not in OpenAI's reference, but its API has refused longer ones ("string too long").
OPENAI_MAX_DESCRIPTION = 1024
# The fields of google.genai.types.Schema that mean the same in JSON Schema.
GEMINI_KEYWORDS = (
    "description", "enum", "format", "maxItems", "minItems", "maxLength", "minLength",
    "maximum", "minimum", "pattern",
)  # fmt: skip


# --- helpers ----------------------------------------------------------------------------------


def inline_refs(schema: Schema) -> Schema:
    """Replace every ``$ref`` by what it points to, because many tool consumers cannot follow one."""
    definitions = schema.get("$defs", {})

    def resolve(node: Any, open_refs: tuple[str, ...]) -> Any:
        if isinstance(node, list):
            return [resolve(item, open_refs) for item in node]
        if not isinstance(node, dict):
            return node
        if isinstance(node.get("$ref"), str):
            name = node["$ref"].removeprefix("#/$defs/")
            if name in open_refs:
                raise ValueError(f"the schema {name} contains itself and cannot be inlined")
            siblings = {k: resolve(v, open_refs) for k, v in node.items() if k != "$ref"}
            return resolve(definitions[name], (*open_refs, name)) | siblings
        return {k: resolve(v, open_refs) for k, v in node.items() if k != "$defs"}

    result: Schema = resolve(deepcopy(schema), ())
    return result


def _walk(schema: Schema, change: Callable[[Schema], Schema]) -> Schema:
    """Apply ``change`` to every subschema, innermost first (property names are not schemas)."""
    node = dict(schema)
    for key in ("properties", "patternProperties", "$defs"):
        if key in node:
            node[key] = {name: _walk(child, change) for name, child in node[key].items()}
    for key in ("items", "additionalProperties", "propertyNames"):
        if isinstance(node.get(key), dict):
            node[key] = _walk(node[key], change)
    for key in ("anyOf", "oneOf", "allOf"):
        if key in node:
            node[key] = [_walk(child, change) for child in node[key]]
    return change(node)


def _plain(node: Schema) -> Schema:
    """Drop what only Pydantic and OpenAPI use, and say ``oneOf`` the widely understood way."""
    node = {k: v for k, v in node.items() if k not in ("title", "discriminator")}
    if "oneOf" in node:
        node["anyOf"] = node.pop("oneOf")
    return node


def input_schema(tool: ToolDefinition) -> Schema:
    return tool.input_model.model_json_schema()


def shorten(description: str, limit: int) -> str:
    """Leave out whole lines from the end, never the first; cut that one only if it is too long."""
    lines = description.splitlines()
    while len(lines) > 1 and len("\n".join(lines)) > limit:
        lines.pop()
    text = "\n".join(lines)
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


# --- formats ----------------------------------------------------------------------------------


def to_jsonschema(tool: ToolDefinition) -> dict[str, Any]:
    """Everything Forge knows about a tool, with untouched JSON Schemas."""
    return {
        "name": tool.name,
        "title": tool.title,
        "description": tool.description,
        "category": tool.group,
        "risk": risk_of(tool),
        "needs_blender": tool.requires_blender,
        "input_schema": {"$schema": JSON_SCHEMA_DIALECT} | input_schema(tool),
        "output_schema": {"$schema": JSON_SCHEMA_DIALECT}
        | tool.result_model.model_json_schema(mode="serialization"),
    }


def to_anthropic(tool: ToolDefinition) -> dict[str, Any]:
    """``tools`` of the Messages API. It takes JSON Schema 2020-12, references included."""
    return {
        "name": tool.name,
        "description": tool.description,
        "input_schema": _walk(input_schema(tool), _plain),
    }


def _openai_function(tool: ToolDefinition) -> dict[str, Any]:
    return {
        "name": tool.name,
        "description": shorten(tool.description, OPENAI_MAX_DESCRIPTION),
        "parameters": _walk(inline_refs(input_schema(tool)), _plain),
        # strict mode would require every argument to be sent and forbids most limits.
        "strict": False,
    }


def to_openai(tool: ToolDefinition) -> dict[str, Any]:
    """``tools`` of the Responses API."""
    return {"type": "function"} | _openai_function(tool)


def to_openai_chat(tool: ToolDefinition) -> dict[str, Any]:
    """``tools`` of the Chat Completions API, which local model servers copy."""
    return {"type": "function", "function": _openai_function(tool)}


def to_gemini(tool: ToolDefinition) -> dict[str, Any]:
    """A ``FunctionDeclaration``. Its ``parameters`` are a subset of OpenAPI 3.0, not JSON Schema."""
    declaration: dict[str, Any] = {"name": tool.name, "description": tool.description}
    schema = _gemini_schema(inline_refs(input_schema(tool)))
    if schema.get("properties"):  # "for function with no parameters, this can be left unset"
        declaration["parameters"] = schema
    return declaration


def _gemini_schema(node: Schema) -> Schema:
    if "const" in node:
        node = {k: v for k, v in node.items() if k != "const"} | {"enum": [node["const"]]}
    options = node.get("anyOf") or node.get("oneOf")
    if options:
        return _gemini_union(node, list(options))
    out: Schema = {"type": str(node.get("type", "string")).upper()}
    out |= {k: node[k] for k in GEMINI_KEYWORDS if k in node}
    notes = [str(out.get("description", ""))]  # what has no keyword is said in words
    if out["type"] != "STRING" and "enum" in out:  # its enum may only hold text
        notes.append(f"One of: {', '.join(json.dumps(value) for value in out.pop('enum'))}.")
    if "exclusiveMinimum" in node:
        notes.append(f"Must be greater than {node['exclusiveMinimum']}.")
    if node.get("default") is not None:
        notes.append(f"Default: {json.dumps(node['default'])}.")
    if text := " ".join(note for note in notes if note):
        out["description"] = text
    if out["type"] == "ARRAY":
        out["items"] = _gemini_schema(node.get("items", {}))
    if out["type"] == "OBJECT":
        properties = node.get("properties") or _named_keys(node)
        if not properties and (node.get("additionalProperties") or "patternProperties" in node):
            return _object_as_text(out)
        out["properties"] = {name: _gemini_schema(child) for name, child in properties.items()}
        if node.get("required"):
            out["required"] = list(node["required"])
    return out


def _gemini_union(node: Schema, options: list[Schema]) -> Schema:
    wanted = [option for option in options if option.get("type") != "null"]
    nullable = len(wanted) < len(options)
    if len(wanted) == 1:
        kept = {k: node[k] for k in ("description", "default") if k in node}
        out = _gemini_schema(wanted[0] | kept)
    else:
        out = {"anyOf": [_gemini_schema(option) for option in wanted]}
        if "description" in node:
            out["description"] = node["description"]
    if nullable:
        out["nullable"] = True
    return out


def _named_keys(node: Schema) -> dict[str, Schema]:
    """A map whose keys come from a fixed list is an object with those optional properties."""
    value, keys = node.get("additionalProperties"), node.get("propertyNames", {}).get("enum")
    return dict.fromkeys(keys, value) if keys and isinstance(value, dict) else {}


def _object_as_text(out: Schema) -> Schema:
    """The API has refused objects without named properties, so a free-form one travels as text.

    :func:`forge_studio.tools.runner.parse_arguments` accepts that text on every front door.
    """
    text = f"{out.get('description', '')} Write it as the text of one JSON object.".strip()
    return {"type": "STRING", "description": text}


FORMATS: dict[str, Callable[[ToolDefinition], dict[str, Any]]] = {
    "openai": to_openai,
    "openai-chat": to_openai_chat,
    "gemini": to_gemini,
    "anthropic": to_anthropic,
    "jsonschema": to_jsonschema,
}


def export_tools(tools: Iterable[ToolDefinition], format_: str) -> list[dict[str, Any]]:
    convert = FORMATS[format_]
    return [convert(tool) for tool in tools]
