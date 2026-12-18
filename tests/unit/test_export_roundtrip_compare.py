from __future__ import annotations

import pytest

from forge_studio.models.exporting import ExportFormat
from forge_studio.services.export_service import compare_roundtrip

BASE = {"tris": 972, "dimensions_m": [3.0, 1.0, 1.5], "materials": 2}


def test_identical_geometry_passes() -> None:
    report = compare_roundtrip(BASE, dict(BASE), ExportFormat.glb)
    assert report.verified and report.ok
    assert {c.name for c in report.checks} == {"triangles", "dimensions_m", "materials"}


def test_triangle_mismatch_fails() -> None:
    report = compare_roundtrip(BASE, {**BASE, "tris": 970}, ExportFormat.glb)
    assert not report.ok
    failed = [c for c in report.checks if not c.ok]
    assert [c.name for c in failed] == ["triangles"]


def test_dimension_tolerance_allows_float_noise_but_not_real_drift() -> None:
    noisy = {**BASE, "dimensions_m": [3.000001, 1.0, 1.4999999]}
    assert compare_roundtrip(BASE, noisy, ExportFormat.fbx).ok
    scaled = {**BASE, "dimensions_m": [300.0, 100.0, 150.0]}  # the classic cm-vs-m export bug
    report = compare_roundtrip(BASE, scaled, ExportFormat.fbx)
    assert not report.ok and not next(c for c in report.checks if c.name == "dimensions_m").ok


def test_material_mismatch_fails_for_formats_that_keep_materials() -> None:
    assert not compare_roundtrip(BASE, {**BASE, "materials": 0}, ExportFormat.glb).ok


@pytest.mark.parametrize("fmt", [ExportFormat.stl])
def test_formats_without_materials_skip_the_material_check(fmt: ExportFormat) -> None:
    report = compare_roundtrip(BASE, {**BASE, "materials": 0}, fmt)
    assert report.ok
    assert "materials" not in {c.name for c in report.checks}
