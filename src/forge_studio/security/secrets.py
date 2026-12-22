"""Secret handling: read from the environment/keyring only, redact everywhere else.

Why: API keys must never appear in tool arguments, logs, job params or the database. Anything
that is about to be persisted or logged goes through :func:`redact` first.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from typing import Any

REDACTED = "***redacted***"
KEYRING_SERVICE = "forge-studio-mcp"
_SECRET_KEY = re.compile(r"(token|secret|password|api[_-]?key|authorization|credential)", re.I)
_SECRET_VALUE = re.compile(
    r"(?i)\b(bearer|token|api[_-]?key|secret|password)(\s*[=:]\s*|\s+)([^\s,;\"']{6,})"
)


def redact_text(text: str) -> str:
    """Mask ``token=...`` / ``Bearer ...`` style secrets inside free text."""
    return _SECRET_VALUE.sub(lambda m: f"{m.group(1)}{m.group(2)}{REDACTED}", text)


def redact(value: Any) -> Any:
    """Recursively mask secret-looking values in dicts/lists/strings."""
    if isinstance(value, Mapping):
        return {
            k: (REDACTED if isinstance(k, str) and _SECRET_KEY.search(k) else redact(v))
            for k, v in value.items()
        }
    if isinstance(value, list | tuple):
        return [redact(v) for v in value]
    if isinstance(value, str):
        return redact_text(value)
    return value


def read_secret(name: str, env: Mapping[str, str] | None = None) -> str | None:
    """Return a secret from the environment, falling back to the OS keyring when installed.

    The keyring is optional (``pip install keyring``); a missing backend is not an error.
    """
    source = os.environ if env is None else env
    value = source.get(name)
    if value:
        return value
    try:  # pragma: no cover - depends on optional keyring + OS backend
        import keyring  # noqa: PLC0415 - optional dependency, only touched when asked for

        password: str | None = keyring.get_password(KEYRING_SERVICE, name)
        return password
    except Exception:
        return None
