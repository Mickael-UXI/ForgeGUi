"""Bearer tokens of the gateway: one per client, shown once, stored only as a digest."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from forge_studio.errors import GatewayClientExists, GatewayClientNotFound, ValidationFailed
from forge_studio.gateway.files import WatchedFile, gateway_dir
from forge_studio.projects.store import now_iso

TOKEN_PREFIX = "fgw_"  # noqa: S105 - lets secret scanners and people recognise a leaked token
TOKEN_BYTES = 32
OAUTH_PREFIX = "oauth-"
_LABEL = re.compile(r"[a-z0-9][a-z0-9_.-]{0,39}")


@dataclass(frozen=True)
class Client:
    label: str
    digest: str
    created_at: str


def digest_of(token: str) -> str:
    """Plain SHA-256 is enough here: a token is 256 random bits, not a password."""
    return hashlib.sha256(token.encode("utf-8", "surrogateescape")).hexdigest()


class TokenStore(WatchedFile):
    """The clients that have a fixed token (``tokens.json``)."""

    def __init__(self, home: Path) -> None:
        super().__init__(gateway_dir(home) / "tokens.json")
        self._clients: dict[str, Client] = {}

    def clients(self) -> list[Client]:
        self._refresh()
        return sorted(self._clients.values(), key=lambda c: c.label)

    def verify(self, token: str) -> Client | None:
        self._refresh()
        wanted = digest_of(token)
        found: Client | None = None
        for client in self._clients.values():  # no early exit: the time says nothing
            if hmac.compare_digest(client.digest, wanted):
                found = client
        return found

    def add(self, label: str) -> str:
        """Create a client and return its token. Nobody can read the token again later."""
        if not _LABEL.fullmatch(label):
            raise ValidationFailed(
                f"{label!r} is not a usable name for a client.",
                hint="Use up to 40 lower-case letters, digits, dots, dashes and underscores.",
            )
        if label.startswith(OAUTH_PREFIX):
            raise ValidationFailed(
                f"Names that start with {OAUTH_PREFIX} are kept for OAuth logins."
            )
        self._refresh()
        if label in self._clients:
            raise GatewayClientExists(f"There is already a client called {label}.")
        return self._issue(label)

    def rotate(self, label: str) -> str:
        """Give a client a new token; the old one stops working immediately."""
        self._require(label)
        return self._issue(label)

    def remove(self, label: str) -> None:
        self._require(label)
        del self._clients[label]
        self._save()

    def _require(self, label: str) -> None:
        self._refresh()
        if label not in self._clients:
            known = ", ".join(sorted(self._clients)) or "none yet"
            raise GatewayClientNotFound(
                f"There is no client called {label}.", hint=f"Known clients: {known}."
            )

    def _issue(self, label: str) -> str:
        token = TOKEN_PREFIX + secrets.token_urlsafe(TOKEN_BYTES)
        self._clients[label] = Client(label, digest_of(token), now_iso())
        self._save()
        return token

    def _load(self, data: dict[str, Any]) -> None:
        self._clients = {
            str(c["label"]): Client(str(c["label"]), str(c["digest"]), str(c["created_at"]))
            for c in data.get("clients", [])
        }

    def _dump(self) -> dict[str, Any]:
        return {"clients": [asdict(c) for c in self._clients.values()]}
