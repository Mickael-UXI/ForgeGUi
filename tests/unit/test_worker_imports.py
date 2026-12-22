"""The worker must not let modules that lie next to its package hide those of Blender's Python."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TRY = """
import runpy, sys
found = runpy.run_path(sys.argv[1], run_name="not_main")
import colorsys, blender_runtime.commands._skeletons
assert callable(found["dispatch"])
print(colorsys.__file__)
"""


def test_neighbours_of_the_runtime_stay_out_of_the_way(tmp_path: Path) -> None:
    shutil.copytree(ROOT / "blender_runtime", tmp_path / "blender_runtime")
    (tmp_path / "colorsys.py").write_text("raise ImportError('made for another Python')")
    # The commands need Blender, so stand-ins are enough here: only the search for modules counts.
    commands = tmp_path / "blender_runtime" / "commands"
    (commands / "__init__.py").write_text("")
    (commands / "_skeletons.py").write_text("")
    worker = tmp_path / "blender_runtime" / "forge_worker.py"
    ran = subprocess.run(
        [sys.executable, "-I", "-c", TRY, str(worker)],
        capture_output=True, text=True, timeout=60, check=False,
    )  # fmt: skip
    assert ran.returncode == 0, ran.stderr
    assert str(tmp_path) not in ran.stdout
