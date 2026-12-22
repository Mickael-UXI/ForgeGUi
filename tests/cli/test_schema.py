"""``forge schema export``."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from forge_studio.profiles import tools_in
from tests.cli.conftest import Forge


@pytest.mark.parametrize("format_", ["openai", "gemini", "openapi", "jsonschema"])
def test_the_command_prints_only_the_document(forge: Forge, format_: str) -> None:
    plain = forge("schema", "export", "--format", format_, "--profile", "core")
    assert plain.code == 0
    envelope = forge("schema", "export", "--format", format_, "--profile", "core", "--json").json
    assert envelope["data"]["tools"] == 25
    assert json.loads(plain.out) == envelope["data"]["document"]


def test_the_command_does_not_replace_files_unasked(forge: Forge) -> None:
    arguments = ("schema", "export", "-f", "openai", "-o", "tools.json", "--json")
    path = forge(*arguments).json["data"]["path"]
    assert len(json.loads(Path(path).read_text())) == len(tools_in("full"))
    refused = forge(*arguments)
    assert refused.json["error"]["code"] == "FILE_EXISTS"
    assert forge(*arguments, "--overwrite").code == 0
    assert forge("schema", "export", "-f", "openai", "--server-url", "https://x").code == 2
    assert forge("schema", "export", "-f", "yaml").code == 2
