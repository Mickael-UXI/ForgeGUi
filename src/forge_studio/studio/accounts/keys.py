"""API keys: from the environment, or kept in the system's own password store."""

from __future__ import annotations

import os
from typing import Any, Literal

from forge_studio.errors import AccountError
from forge_studio.security.secrets import KEYRING_SERVICE, read_secret

KeySource = Literal["environment", "keyring"]
MAX_KEY_CHARS = 500


def _keyring() -> Any:
    try:
        import keyring  # noqa: PLC0415 - optional

        return keyring
    except ImportError as exc:
        raise _no_store() from exc


def _no_store(name: str = "the API key's variable") -> AccountError:
    return AccountError(
        "This system has no password store, so the key was not saved.",
        hint=f"Set {name} in the environment before starting Forge Studio instead.",
    )


class ApiKey:
    """One key, such as ``OPENAI_API_KEY``."""

    def __init__(self, variable: str) -> None:
        self.variable = variable
        self._kept: bool | None = None  # in the password store; asking it is slow

    def read(self) -> str | None:
        return read_secret(self.variable)

    def source(self) -> KeySource | None:
        if os.environ.get(self.variable):
            return "environment"
        if self._kept is None:
            self._kept = bool(self.read())
        return "keyring" if self._kept else None

    def save(self, value: str) -> None:
        value = value.strip()
        if not value or len(value) > MAX_KEY_CHARS or not value.isascii() or " " in value:
            raise AccountError("This does not look like an API key.", hint="Copy it again.")
        try:
            _keyring().set_password(KEYRING_SERVICE, self.variable, value)
        except AccountError:
            raise
        except Exception as exc:  # each system's store raises its own errors
            raise _no_store(self.variable) from exc
        self._kept = True

    def forget(self) -> None:
        if self.source() == "environment":
            raise AccountError(
                f"This key comes from the {self.variable} variable.",
                hint="Remove it there; Forge Studio did not save it.",
            )
        if self.source() == "keyring":
            _keyring().delete_password(KEYRING_SERVICE, self.variable)
        self._kept = False
