from __future__ import annotations

import re
import time

import pytest

from forge_studio.errors import (
    ForgeError,
    InternalError,
    ObjectNotFound,
    ValidationFailed,
    all_error_codes,
)
from forge_studio.ids import new_ulid, ulid_timestamp_ms
from forge_studio.models.colors import NAMED_COLORS, parse_color


def test_error_payload_shape_and_defaults() -> None:
    payload = ObjectNotFound("No object 'X'.", details={"name": "X"}).to_payload("corr-1")
    assert set(payload) == {"code", "message", "hint", "details", "correlation_id"}
    assert payload["code"] == "OBJECT_NOT_FOUND"
    assert payload["correlation_id"] == "corr-1"
    assert payload["details"] == {"name": "X"}


def test_error_codes_are_unique_and_screaming_snake() -> None:
    codes = all_error_codes()
    assert len(codes) >= 20
    for code in codes:
        assert re.fullmatch(r"[A-Z][A-Z0-9_]+", code), code
    classes: list[type[ForgeError]] = []
    stack = [ForgeError]
    while stack:
        cls = stack.pop()
        classes.append(cls)
        stack.extend(cls.__subclasses__())
    assert len({c.code for c in classes}) == len(classes), "two error classes share a code"


def test_code_can_be_overridden_per_instance_without_touching_the_class() -> None:
    err = InternalError("x", code="WORKER_CRASHED")
    assert err.code == "WORKER_CRASHED"
    assert InternalError("y").code == "INTERNAL_ERROR"


def test_hint_defaults_come_from_the_class() -> None:
    assert ValidationFailed("bad").hint is None
    assert InternalError("bug").hint is not None


def test_ulid_format_and_ordering() -> None:
    a, b = new_ulid(1_000), new_ulid(2_000)
    assert re.fullmatch(r"[0-9A-HJKMNP-TV-Z]{26}", a)
    assert a < b
    assert ulid_timestamp_ms(new_ulid(1_700_000_000_123)) == 1_700_000_000_123


def test_ulids_are_unique_and_timestamped_now() -> None:
    before = int(time.time() * 1000)
    ids = {new_ulid() for _ in range(2000)}
    assert len(ids) == 2000
    assert before <= ulid_timestamp_ms(next(iter(ids))) <= int(time.time() * 1000) + 1


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("#ff0000", [1.0, 0.0, 0.0, 1.0]),
        ("ff0000", [1.0, 0.0, 0.0, 1.0]),
        ("#00FF0080", [0.0, 1.0, 0.0, 0.501961]),
    ],
)
def test_parse_color(text: str, expected: list[float]) -> None:
    assert parse_color(text) == pytest.approx(expected, abs=1e-5)


@pytest.mark.parametrize("bad", ["", "#ff", "#gg0000", "notacolour", "#ff00000", "rgb(1,2,3)"])
def test_parse_color_rejects_garbage_with_a_hint(bad: str) -> None:
    with pytest.raises(ValidationFailed) as info:
        parse_color(bad)
    assert info.value.hint


def test_every_named_colour_parses() -> None:
    for name in NAMED_COLORS:
        assert len(parse_color(name)) == 4


def test_named_colours_are_case_and_space_insensitive() -> None:
    assert parse_color("  RED ") == parse_color(NAMED_COLORS["red"]) == parse_color("red")
