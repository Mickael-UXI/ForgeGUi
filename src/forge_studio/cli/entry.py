"""Console-script entry point of ``forge`` / ``forgegui``.

``--version`` is answered before Typer, Rich or Pydantic are imported: it is the call that
installers, package managers and health checks make most often.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

from forge_studio import __version__


def run(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args in (["--version"], ["-V"]):
        print(f"forge {__version__}")
        return 0
    from forge_studio.cli.app import invoke

    return invoke(args)


def main() -> None:
    sys.exit(run())
