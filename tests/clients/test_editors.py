"""Editing a client's file must change one entry and nothing else."""

from __future__ import annotations

import json
import tomllib
from typing import Any

import pytest
import tomlkit
from hypothesis import given, settings
from hypothesis import strategies as st

from forge_studio.clients import jsonc, tomldoc

NAME = "forge-studio"
ENTRY = {"command": "/opt/é/python", "args": ["-m", "forge_studio"], "env": {"FORGE_HOME": "C:\\x"}}

keys = st.text(min_size=1, max_size=8).filter(lambda k: k not in (NAME, "mcpServers"))
scalars = (
    st.none()
    | st.booleans()
    | st.integers()
    | st.floats(allow_nan=False, allow_infinity=False)
    | st.text()
)
values = st.recursive(
    scalars,
    lambda inner: st.lists(inner, max_size=3) | st.dictionaries(keys, inner, max_size=3),
    max_leaves=12,
)
configs = st.builds(
    lambda rest, servers: rest if servers is None else {**rest, "mcpServers": servers},
    st.dictionaries(keys, values, max_size=4),
    st.none() | st.dictionaries(keys, st.dictionaries(keys, values, max_size=3), max_size=3),
)


def with_noise(data: Any, draw: Any) -> str:
    """Print JSON the way people write it: comments, trailing commas, any spacing."""
    gap = st.sampled_from(["", " ", "\n", "\n\t", "\r\n  ", ' // note, "x": {\n', " /* , } */ "])

    def show(value: Any) -> str:
        if isinstance(value, dict | list) and value:
            pairs = (
                [f"{json.dumps(k)}{draw(gap)}:{draw(gap)}{show(v)}" for k, v in value.items()]
                if isinstance(value, dict)
                else [show(v) for v in value]
            )
            body = f"{draw(gap)},{draw(gap)}".join(pairs)
            tail = draw(st.sampled_from(["", ","]))
            left, right = "{}" if isinstance(value, dict) else "[]"
            return f"{left}{draw(gap)}{body}{draw(gap)}{tail}{draw(gap)}{right}"
        return json.dumps(value, ensure_ascii=draw(st.booleans()))

    return f"{draw(gap)}{show(data)}{draw(gap)}"


@settings(max_examples=400, deadline=None)
@given(st.data())
def test_any_jsonc_file_keeps_everything_but_our_entry(data: st.DataObject) -> None:
    config = data.draw(configs)
    text = with_noise(config, data.draw)
    assert jsonc.parse(text) == config
    added = jsonc.set_entry(text, "mcpServers", NAME, ENTRY)
    assert jsonc.parse(added) == {
        **config,
        "mcpServers": {**config.get("mcpServers", {}), NAME: ENTRY},
    }
    assert added.count("// note") == text.count("// note"), "comments survive"
    assert jsonc.set_entry(added, "mcpServers", NAME, ENTRY) == added, "idempotent"
    changed = jsonc.set_entry(added, "mcpServers", NAME, {"command": "new"})
    assert jsonc.parse(changed)["mcpServers"][NAME] == {"command": "new"}
    removed = jsonc.remove_entry(changed, "mcpServers", NAME)
    assert jsonc.parse(removed) == {**config, "mcpServers": config.get("mcpServers", {})}
    assert removed.count("// note") == text.count("// note")


@settings(max_examples=200, deadline=None)
@given(
    config=st.dictionaries(keys, values, max_size=4),
    servers=st.dictionaries(
        keys, st.dictionaries(keys, values, max_size=3), min_size=1, max_size=3
    ),
    indent=st.sampled_from([2, 4, "\t"]),
)
def test_connect_then_disconnect_restores_a_formatted_file_byte_for_byte(
    config: dict[str, Any], servers: dict[str, Any], indent: Any
) -> None:
    text = json.dumps({**config, "mcpServers": servers}, indent=indent, ensure_ascii=False) + "\n"
    added = jsonc.set_entry(text, "mcpServers", NAME, ENTRY)
    assert added == json.dumps(
        {**config, "mcpServers": {**servers, NAME: ENTRY}}, indent=indent, ensure_ascii=False
    ) + "\n", "our entry looks like the rest of the file"  # fmt: skip
    assert jsonc.remove_entry(added, "mcpServers", NAME) == text


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("[]", "not an object"),
        ('{"mcpServers": []}', "not an object"),
        ('{"mcpServers": {}, "mcpServers": {}}', "more than once"),
        ('{"mcpServers": {"forge-studio": {}, "forge-studio": {}}}', "more than once"),
        ('{"a": 1 "b": 2}', "comma"),
        ('{"a": 1}\n}', "unexpected text at line 2"),
        ('{"a": 1', "comma"),
        ("{a: 1}", "quoted name"),
        ('{"a": 01}', "comma"),
        ('{"a": ' + "[" * 5000, "nested too deeply"),
    ],
)
def test_json_that_cannot_be_edited_safely_is_refused(text: str, why: str) -> None:
    with pytest.raises(jsonc.JsoncError, match=why):
        jsonc.set_entry(text, "mcpServers", NAME, ENTRY)


def test_windows_line_ends_are_kept() -> None:
    added = jsonc.set_entry('{\r\n  "mcpServers": {}\r\n}\r\n', "mcpServers", NAME, ENTRY)
    assert "\n" not in added.replace("\r\n", "")


toml_keys = st.text("abcXYZ-_ .é", min_size=1, max_size=6).filter(lambda k: k != "mcp_servers")
toml_values = st.booleans() | st.integers(-(2**40), 2**40) | st.text('ab c"\\\n#é', max_size=8)


@settings(max_examples=200, deadline=None)
@given(
    rest=st.dictionaries(toml_keys, toml_values, max_size=3),
    servers=st.none()
    | st.dictionaries(toml_keys, st.dictionaries(toml_keys, toml_values, max_size=2), max_size=3),
    after=st.booleans(),
)
def test_any_toml_file_keeps_everything_but_our_entry(
    rest: dict[str, Any], servers: dict[str, Any] | None, after: bool
) -> None:
    config = {**rest, **({} if servers is None else {"mcp_servers": servers})}
    if after:
        config["zz"] = {"last": 1}
    text = "# mine\n" + tomlkit.dumps(config)
    added = tomldoc.set_entry(text, "mcp_servers", NAME, ENTRY)
    assert tomllib.loads(added) == {**config, "mcp_servers": {**(servers or {}), NAME: ENTRY}}
    assert added.startswith("# mine\n")
    assert tomldoc.set_entry(added, "mcp_servers", NAME, ENTRY) == added
    removed = tomllib.loads(tomldoc.remove_entry(added, "mcp_servers", NAME))
    assert removed.pop("mcp_servers", {}) == (servers or {})
    config.pop("mcp_servers", None)
    assert removed == config


@pytest.mark.parametrize("text", ["a = ", "mcp_servers = 3\n", "[mcp_servers]\n[mcp_servers]\n"])
def test_toml_that_cannot_be_edited_safely_is_refused(text: str) -> None:
    with pytest.raises(tomldoc.TomlEditError):
        tomldoc.set_entry(text, "mcp_servers", NAME, ENTRY)


def test_an_inline_toml_table_stays_inline() -> None:
    text = 'mcp_servers = {x = {command="a"}}\n'
    added = tomldoc.set_entry(text, "mcp_servers", NAME, ENTRY)
    assert added.count("\n") == 1
    assert tomldoc.remove_entry(added, "mcp_servers", NAME) == text
