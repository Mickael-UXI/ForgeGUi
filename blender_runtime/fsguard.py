"""Defence in depth: the runtime refuses to touch paths outside the roots the server allows.

The server already validates paths with ``PathPolicy``; this second check protects against a
bug or a compromised server-side caller. Roots arrive via the ``FORGE_ALLOWED_ROOTS``
environment variable (a JSON list) when the worker is launched.
"""

from __future__ import annotations

import json
import os
from typing import Any

_roots: list[str] = []
_enforced = False


def configure_from_env() -> None:
    """Load roots from the environment. No variable means no enforcement (unit tests)."""
    global _roots, _enforced
    raw = os.environ.get("FORGE_ALLOWED_ROOTS")
    if raw is None:
        _roots, _enforced = [], False
        return
    values: Any = json.loads(raw)
    _roots = [os.path.normcase(os.path.realpath(str(v))) for v in values]
    _enforced = True


def set_roots(roots: list[str]) -> None:
    global _roots, _enforced
    _roots = [os.path.normcase(os.path.realpath(r)) for r in roots]
    _enforced = True


def check(path: str) -> str:
    """Return the real path if allowed, else raise ``PermissionError``."""
    if "\x00" in path:
        raise PermissionError("NUL byte in path")
    real = os.path.normcase(os.path.realpath(path))
    if not _enforced:
        return real
    for root in _roots:
        if real == root or real.startswith(root + os.sep):
            return real
    raise PermissionError("path is outside the allowed roots: %s" % path)
