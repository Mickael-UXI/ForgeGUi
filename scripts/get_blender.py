"""Bring Blender with the app's own helper: ``python scripts/get_blender.py FOLDER``.

The automatic tests on Windows use it, so that the button in the app is tried for real.
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from typing import Any

from forge_studio.studio.blender_setup import BlenderSetup

TRIES = 3


async def fetch(home: Path) -> Path | None:
    found: list[Path] = []
    told: set[str] = set()

    def tell(now: dict[str, Any]) -> None:
        if now["phase"] not in told:
            told.add(now["phase"])
            print(now["phase"], now.get("problem") or "", flush=True)
        if now.get("total") and "size" not in told:
            told.add("size")
            print(f"{now['total'] / 1e6:.0f} MB", flush=True)

    async def use(program: Path) -> None:
        found.append(program)

    setup = BlenderSetup(home, tell, use)
    for _ in range(TRIES):
        told.clear()
        setup.start()
        await setup.wait()
        if found:
            return found[0]
    return None


def main() -> int:
    program = asyncio.run(fetch(Path(sys.argv[1]).resolve()))
    if program is None:
        return 1
    print(program)
    if environment := os.environ.get("GITHUB_ENV"):
        with Path(environment).open("a", encoding="utf-8") as file:
            file.write(f"FORGE_BLENDER_PATH={program}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
