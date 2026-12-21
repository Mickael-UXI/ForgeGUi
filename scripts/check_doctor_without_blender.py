#!/usr/bin/env python3
"""Run ``doctor`` where no Blender is installed: only its Blender check may fail.

    python scripts/check_doctor_without_blender.py [path/to/forge-studio-mcp]

``doctor`` rightly exits 1 without Blender, so its exit code alone cannot tell a broken install from
a machine that only lacks Blender. Exit code 0 = as expected, 1 = anything else.
"""

from __future__ import annotations

import json
import subprocess
import sys


def main() -> int:
    program = sys.argv[1] if len(sys.argv) > 1 else "forge-studio-mcp"
    done = subprocess.run(
        [program, "doctor", "--no-worker", "--json"],
        capture_output=True,
        check=False,
        text=True,
        timeout=120,
    )
    sys.stderr.write(done.stderr)
    print(done.stdout)
    checks = json.loads(done.stdout)
    failed = sorted(c["name"] for c in checks if c["status"] == "fail")
    if (failed, done.returncode) != (["blender"], 1):
        print(f"expected only 'blender' to fail with exit code 1, got {failed}, {done.returncode}")
        return 1
    print("As expected: everything is healthy except the missing Blender.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
