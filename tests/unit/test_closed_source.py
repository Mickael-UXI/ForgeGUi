"""The source code stays private: no licence, package or release gives it away by mistake.

What runs inside Blender is the exception, because Blender's licence asks for it (ADR 0010).
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest
import yaml

from forge_studio.studio import support

ROOT = Path(__file__).parents[2]
USES_BLENDER = re.compile(r"^\s*(?:import|from)\s+(?:bpy|bmesh|mathutils)\b", re.M)


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_the_licence_keeps_all_rights_but_opens_what_runs_in_blender() -> None:
    licence = read("LICENSE")
    assert "All rights reserved" in licence and "Todos os direitos reservados" in licence
    assert "Permission is hereby granted" not in licence
    assert read("blender_runtime/LICENSE").startswith("MIT License")
    package = tomllib.loads(read("pyproject.toml"))["project"]
    assert package["license"] == "LicenseRef-Forge-Studio AND MIT"
    assert "Private :: Do Not Upload" in package["classifiers"]


def test_only_the_open_parts_use_blenders_python() -> None:
    """Otherwise the private code would have to be shared under Blender's terms."""
    used = [
        path.relative_to(ROOT).as_posix()
        for folder in ("src", "blender_runtime")
        for path in (ROOT / folder).rglob("*.py")
        if USES_BLENDER.search(path.read_text(encoding="utf-8"))
    ]
    assert any(path.startswith("blender_runtime/") for path in used)
    inside = ("blender_runtime/", "src/forge_studio/skillpack/")
    assert [path for path in used if not path.startswith(inside)] == []


@pytest.mark.parametrize("name", ["release", "windows", "ci"])
def test_no_workflow_hands_out_the_source(name: str) -> None:
    text = read(f".github/workflows/{name}.yml")
    assert not re.search(r"pypi-publish|twine upload|--sdist|dist/\*\.tar\.gz", text)
    jobs = yaml.safe_load(text)["jobs"]
    built = [n for n, job in jobs.items() if "python -m build" in str(job)]
    kept = [n for n in built if "upload-artifact" in str(jobs[n]) or "gh release" in str(jobs[n])]
    assert kept == []


def test_the_app_looks_for_versions_where_people_can_download_them() -> None:
    assert support.DOWNLOADS in read(".github/workflows/release.yml")
    page = read("packaging/public/README.md")
    assert support.PAGES + "latest" in page
    for path in ("packaging/public/README.md", "packaging/windows/installer.iss", "LICENSE"):
        assert "Mickael-UXI/ForgeGUi" not in read(path)


def test_nothing_says_that_the_app_is_open_source() -> None:
    said = re.compile(r"(?<!not )(?:is|an?|and) open.source\b|é de código aberto", re.I)
    texts = [ROOT / "README.md", ROOT / "docs/pt/README.md", ROOT / "docs/studio.md"]
    texts += [*(ROOT / "src/forge_studio/studio/web/js").rglob("*.js")]
    texts += [ROOT / "packaging/windows/installer.iss", ROOT / "pyproject.toml"]
    assert [p.name for p in texts if said.search(p.read_text(encoding="utf-8"))] == []
