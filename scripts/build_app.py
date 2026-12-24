"""Build the executables with PyInstaller: ``python scripts/build_app.py [folder] [single]``.

FORGE_ROBLOX_CLIENT is the public id of the owner's OAuth app at Roblox, for signing in there.
FORGE_CLOUD_URL and FORGE_CLOUD_KEY (the publishable key) name the Supabase project that people sign
in to. With them the finished app opens only after a sign-in; without them it has none.
"""

from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHAPES = ("folder", "single")


def commit_time() -> str:
    command = ["git", "log", "-1", "--format=%ct"]
    return subprocess.run(
        command, check=True, cwd=ROOT, capture_output=True, text=True
    ).stdout.strip()


@contextlib.contextmanager
def online() -> Iterator[None]:
    """Put the project beside the program's code while it is packed, never into the repository."""
    url, key = (os.environ.get(f"FORGE_CLOUD_{name}", "").strip() for name in ("URL", "KEY"))
    roblox = os.environ.get("FORGE_ROBLOX_CLIENT", "").strip()
    if not (url or key):
        print("No FORGE_CLOUD_URL: this app will have no sign-in.")
    if not (url or key or roblox):
        yield
        return
    if roblox and not roblox.isdecimal():
        raise SystemExit("FORGE_ROBLOX_CLIENT is the public client id, which is a number.")
    sys.path.insert(0, str(ROOT / "src"))
    from forge_studio.studio.cloud import BUILT_IN, Place  # noqa: PLC0415 - only needed here

    Place(url.rstrip("/"), key)  # refuses a secret key
    about = {"url": url, "key": key, "roblox": roblox}
    BUILT_IN.write_text(json.dumps(about), encoding="utf-8")
    try:
        yield
    finally:
        BUILT_IN.unlink()


def main() -> int:
    shapes = sys.argv[1:] or list(SHAPES)
    if unknown := set(shapes) - set(SHAPES):
        print(f"Unknown shape: {', '.join(sorted(unknown))}. Known: {', '.join(SHAPES)}")
        return 2
    with online():
        build(shapes)
    return 0


def build(shapes: list[str]) -> None:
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
        if shape == "folder":
            for_installer(size)
        print(f"{shape}: {size / 1e6:.0f} MB in {time.monotonic() - started:.0f} s")


def for_installer(size: int) -> None:
    """What packaging/windows/installer.iss needs: its pictures, and the size of the program."""
    target = ROOT / "dist" / "installer"
    art = ROOT / "packaging" / "windows" / "art.py"
    subprocess.run([sys.executable, str(art), str(target)], check=True)
    (target / "size.iss").write_text(f"#define Megabytes {size // 2**20}\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
