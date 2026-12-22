"""Build the executables with PyInstaller: ``python scripts/build_app.py [folder] [single]``."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHAPES = ("folder", "single")


def commit_time() -> str:
    command = ["git", "log", "-1", "--format=%ct"]
    return subprocess.run(
        command, check=True, cwd=ROOT, capture_output=True, text=True
    ).stdout.strip()


def main() -> int:
    shapes = sys.argv[1:] or list(SHAPES)
    if unknown := set(shapes) - set(SHAPES):
        print(f"Unknown shape: {', '.join(sorted(unknown))}. Known: {', '.join(SHAPES)}")
        return 2
    for shape in shapes:
        started = time.monotonic()
        command = [
            sys.executable, "-m", "PyInstaller", str(ROOT / "packaging" / "forge.spec"),
            "--noconfirm", "--distpath", str(ROOT / "dist" / shape),
            "--workpath", str(ROOT / "build" / shape), "--log-level", "WARN",
        ]  # fmt: skip
        environment = {**os.environ, "FORGE_SHAPE": shape, "PYTHONHASHSEED": "0"}
        environment.setdefault("SOURCE_DATE_EPOCH", commit_time())
        subprocess.run(command, check=True, env=environment, cwd=ROOT)
        size = sum(p.stat().st_size for p in (ROOT / "dist" / shape).rglob("*") if p.is_file())
        print(f"{shape}: {size / 1e6:.0f} MB in {time.monotonic() - started:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
