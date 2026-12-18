"""The shipped smoke script must pass: it is the Phase 1 and 2 gates and what users run after install."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "smoke_test.py"

pytestmark = pytest.mark.blender


def test_gate_scenario_passes_over_real_stdio(launcher: str) -> None:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--mode", launcher, "--json", "--size", "192x144"],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
        # An explicit environment, like the protocol tests use. Once another test has used bpy
        # in this process, bpy has exported OCIO with a C-level setenv: os.environ never shows
        # it, but a child started without env= inherits it, and the Blender 4.x binary then
        # fails to load bpy 5.x's colour config and exits before its worker is ready.
        env=dict(os.environ),
    )
    report = json.loads(proc.stdout)
    failed = [s for s in report["steps"] if not s["ok"]]
    assert proc.returncode == 0 and report["ok"], failed
    names = [s["name"] for s in report["steps"]]
    assert names == [
        "list tools",
        "check Blender",
        "create project",
        "create red cube",
        "create blue sphere",
        "inspect scene",
        "render preview",
        "export GLB",
        "list assets",
        "save project",
        "job history",
        "p2 create project",
        "p2 create body",
        "p2 create cutter",
        "p2 boolean cutout",
        "p2 bevel edges",
        "p2 generate UVs",
        "p2 PBR material",
        "p2 apply material",
        "p2 QC validate",
        "p2 QC report",
        "p2 export GLB",
    ]
