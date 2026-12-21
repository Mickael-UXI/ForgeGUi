"""What the exporter does when a Blender ships without a complete add-on."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

bpy = pytest.importorskip("bpy")

from blender_runtime.commands.export import _require_options  # noqa: E402
from blender_runtime.registry import UnsupportedFormat  # noqa: E402

pytestmark = pytest.mark.blender


def operator(*names: str) -> Any:
    rna = SimpleNamespace(properties=dict.fromkeys(names))
    return SimpleNamespace(get_rna_type=lambda: rna)


def missing_operator() -> Any:
    def get_rna_type() -> None:
        raise KeyError("get_rna_type() called with a non-existent operator")

    return SimpleNamespace(get_rna_type=get_rna_type)


@pytest.mark.parametrize(
    ("found", "word", "missing"),
    [
        (operator("filepath"), "incomplete", ["use_selection"]),
        (operator(), "not available", ["filepath", "use_selection"]),
        (missing_operator(), "not available", ["filepath", "use_selection"]),
    ],
)
def test_an_unusable_exporter_is_refused(found: Any, word: str, missing: list[str]) -> None:
    with pytest.raises(UnsupportedFormat) as info:
        _require_options("fbx", found, "filepath", "use_selection")
    assert word in str(info.value) and bpy.app.version_string in str(info.value)
    assert info.value.data == {"format": "fbx", "missing_options": missing}


def test_an_operator_that_does_not_exist_is_refused_and_a_real_one_is_not() -> None:
    assert hasattr(bpy.ops.no_such_module, "no_such_export"), "why hasattr() is not enough"
    with pytest.raises(UnsupportedFormat, match="not available"):
        _require_options("x", bpy.ops.no_such_module.no_such_export, "filepath")
    _require_options("glb", bpy.ops.export_scene.gltf, "filepath", "use_selection")
