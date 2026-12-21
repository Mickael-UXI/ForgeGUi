"""The generated OpenAPI document."""

from __future__ import annotations

import json

from openapi_spec_validator import OpenAPIV31SpecValidator

from forge_studio.adapters_nonmcp.openapi import build_openapi, http_status
from forge_studio.catalog import NEEDS_CONFIRMATION, all_tools, risk_of
from forge_studio.errors import all_error_codes

DOCUMENT = build_openapi(all_tools(), "https://forge.example")


def test_the_document_is_valid_openapi_3_1() -> None:
    OpenAPIV31SpecValidator(DOCUMENT).validate()  # type: ignore[arg-type]
    text = json.dumps(DOCUMENT)
    assert '"#/$defs/' not in text, "references point into components"
    assert DOCUMENT["servers"] == [{"url": "https://forge.example"}]
    assert DOCUMENT["security"] == [{"bearer": []}]


def test_every_tool_is_one_operation_with_its_own_arguments() -> None:
    for tool in all_tools():
        operation = DOCUMENT["paths"][f"/v1/tools/{tool.name}/invoke"]["post"]
        assert operation["operationId"] == tool.name
        reference = operation["requestBody"]["content"]["application/json"]["schema"]["$ref"]
        schema = DOCUMENT["components"]["schemas"][reference.rsplit("/", 1)[1]]
        assert set(schema.get("properties", {})) == set(tool.input_model.model_fields)
        asks = [p["name"] for p in operation.get("parameters", [])]
        assert asks == (["confirm"] if risk_of(tool) in NEEDS_CONFIRMATION else [])


def test_every_error_code_has_a_documented_status() -> None:
    operation = DOCUMENT["paths"]["/v1/tools/forge_undo/invoke"]["post"]
    for code in all_error_codes():
        status = http_status(code)
        assert status == 500 if code == "INTERNAL_ERROR" else str(status) in operation["responses"]
    assert [http_status(c) for c in ("JOB_NOT_FOUND", "BLENDER_NOT_FOUND", "FILE_EXISTS",
            "VALIDATION_ERROR")] == [404, 503, 409, 422]  # fmt: skip
