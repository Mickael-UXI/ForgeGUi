"""Command line front doors.

``forge_studio.cli:main`` is the original ``forge-studio-mcp`` entry point (argparse) and keeps
its behaviour, because existing client configs call it. The ``forge`` command starts in
:mod:`forge_studio.cli.entry`. Names are resolved lazily (PEP 562) so that ``forge --version``
does not pay for importing the settings models.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from forge_studio.cli.legacy import EXIT_FAILED, EXIT_OK, EXIT_USAGE, build_parser, main

__all__ = ["EXIT_FAILED", "EXIT_OK", "EXIT_USAGE", "build_parser", "main"]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from forge_studio.cli import legacy

        return getattr(legacy, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
