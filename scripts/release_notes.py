"""Print the notes of the current version's release, made from CHANGELOG.md. Needs only Python."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEAD = """\
**To install on Windows 10 or 11 (64-bit), download `ForgeStudio-Setup-{v}.exe` and run it.** It needs no administrator
rights and no Python. You also need [Blender](https://www.blender.org/download/) 4.2 or newer, which is free; the app asks
where it is if it does not find it.

**Em português:** [como instalar e usar](docs/pt/README.md).

| File | For |
|---|---|
| `ForgeStudio-Setup-{v}.exe` | The installer: the app, a Start menu entry, an uninstaller |
| `ForgeStudio-{v}-windows-x64.zip` | The same without installing. Unpack it and start `ForgeStudio.exe` |
| `forge-{v}-windows-x64.exe` | Only the `forge` command in one file, for terminals and AI clients |
| `*.whl`, `*.tar.gz` | The Python package |
| `ForgeStudio-windows.cdx.json` | The list of everything inside the Windows files (CycloneDX) |

**These files are not signed.** Windows may show "Windows protected your PC" for a program it does not know. Compare the file
with `SHA256SUMS.txt`, or check that this repository built it: `gh attestation verify FILE --repo Mickael-UXI/ForgeGUi`.
Then choose *More info* and *Run anyway*, if you want to go on.

This is an early version. What was tested, and what was not, is in the
[support matrix](https://github.com/Mickael-UXI/ForgeGUi/blob/v{v}/docs/SUPPORT_MATRIX.md).

"""


def version() -> str:
    text = (ROOT / "src/forge_studio/__init__.py").read_text(encoding="utf-8")
    found = re.search(r'^__version__ = "(\d+\.\d+\.\d+)"$', text, re.M)
    if not found:
        raise SystemExit("No version in src/forge_studio/__init__.py")
    return found[1]


def changes(wanted: str) -> str:
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    found = re.search(rf"^## \[{re.escape(wanted)}\][^\n]*\n(.*?)(?=^## \[|\Z)", text, re.M | re.S)
    if not found or not found[1].strip():
        raise SystemExit(f"CHANGELOG.md has no entry for {wanted}")
    return found[1].strip()


def for_the_page(text: str, wanted: str) -> str:
    """A release page breaks each line where the file does, and knows no paths inside of the repository."""
    lines: list[str] = []
    for line in text.splitlines():
        goes_on = line.strip() and not re.match(r"\s*([-*|#]|\d+\.\s|\*\*)", line)
        if goes_on and lines and lines[-1].strip() and not lines[-1].startswith(("#", "|")):
            lines[-1] += " " + line.strip()
        else:
            lines.append(line)
    there = f"https://github.com/Mickael-UXI/ForgeGUi/blob/v{wanted}/"
    return re.sub(r"\]\((?!\w+:|#)", f"]({there}", "\n".join(lines))


def main() -> None:
    now = version()
    if "--version" in sys.argv:
        print(now)
    else:
        print(for_the_page(HEAD.format(v=now) + changes(now), now))


if __name__ == "__main__":
    main()
