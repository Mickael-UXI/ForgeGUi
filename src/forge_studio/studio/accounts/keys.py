"""API keys: from the environment, or kept in the system's own password store."""

from __future__ import annotations

import os
from typing import Any, Literal

from forge_studio.errors import AccountError
from forge_studio.security.secrets import KEYRING_SERVICE, read_secret

KeySource = Literal["environment", "keyring"]
MAX_KEY_CHARS = 500
PIECE_CHARS = 1000  # Windows keeps at most 1280 characters under one name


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
    """One key, such as ``OPENAI_API_KEY``. A long one is kept in several pieces."""

    def __init__(self, variable: str, most: int = MAX_KEY_CHARS) -> None:
        self.variable = variable
        self._most = most
        self._kept: bool | None = None  # in the password store; asking it is slow

    def read(self) -> str | None:
        whole = read_secret(self.variable)
        if whole is None or os.environ.get(self.variable):
            return whole
        piece, number = whole, 2
        while len(piece) == PIECE_CHARS and number <= self._most // PIECE_CHARS + 1:
            piece = read_secret(f"{self.variable}_{number}") or ""
            whole, number = whole + piece, number + 1
        return whole

    def source(self) -> KeySource | None:
        if os.environ.get(self.variable):
            return "environment"
        if self._kept is None:
            self._kept = bool(self.read())
        return "keyring" if self._kept else None

    def save(self, value: str) -> None:
        value = value.strip()
        if not value or len(value) > self._most or not value.isascii() or " " in value:
            raise AccountError("This does not look like an API key.", hint="Copy it again.")
        old = [] if os.environ.get(self.variable) else self._pieces(self.read() or "")
        new = dict(self._pieces(value))
        try:
            for name, piece in new.items():
                _keyring().set_password(KEYRING_SERVICE, name, piece)
            for name, piece in old:
                if piece and name not in new:
                    _keyring().delete_password(KEYRING_SERVICE, name)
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
            for name, piece in reversed(self._pieces(self.read() or "")):
                if piece or name == self.variable:
                    _keyring().delete_password(KEYRING_SERVICE, name)
        self._kept = False

    def _pieces(self, value: str) -> list[tuple[str, str]]:
        """What is kept under which name. After a full piece there is another one."""
        cut = [value[i : i + PIECE_CHARS] for i in range(0, max(len(value), 1), PIECE_CHARS)]
        return [
            (self.variable if n == 0 else f"{self.variable}_{n + 1}", c) for n, c in enumerate(cut)
        ]
