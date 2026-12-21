"""What the owner allowed through OAuth, and the one-time codes that prove who the owner is."""

from __future__ import annotations

import hmac
import re
import secrets
import time
from pathlib import Path
from typing import Any

from mcp.shared.auth import OAuthClientInformationFull
from pydantic import BaseModel, Field, ValidationError

from forge_studio.errors import GatewayError
from forge_studio.gateway.files import WatchedFile, gateway_dir
from forge_studio.gateway.tokens import digest_of

ACCESS_TTL_S = 3600
REFRESH_TTL_S = 30 * 24 * 3600
# A client that lost our answer tries its old refresh token once more. Later than this, two parties
# hold the same token, so the grant ends.
REFRESH_GRACE_S = 60
MAX_LIVE_ACCESS_TOKENS = 8

LOGIN_CODE_TTL_S = 600
clock = time.time  # tests move it without moving the time of the whole process
_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # without 0/O and 1/I
_LOGIN_CODE_LENGTH = 12  # 60 bits


class Grant(BaseModel):
    """One OAuth client the owner let in. Tokens are kept as digests only.

    ``client`` can hold a client secret in readable form, because the SDK compares it that way. It
    opens nothing by itself: every token still needs the owner's approval or a refresh token.
    """

    label: str
    client: OAuthClientInformationFull
    resource: str
    created_at: str
    access: dict[str, int] = Field(default_factory=dict)  # digest -> when it ends
    refresh: str = ""
    refresh_ends: int = 0
    previous_refresh: str = ""
    previous_ends: int = 0


class GrantStore(WatchedFile):
    def __init__(self, home: Path) -> None:
        super().__init__(gateway_dir(home) / "oauth.json")
        self._grants: dict[str, Grant] = {}

    def all(self) -> list[Grant]:
        self._refresh()
        return sorted(self._grants.values(), key=lambda g: g.label)

    def of_client(self, client_id: str) -> Grant | None:
        return next((g for g in self.all() if g.client.client_id == client_id), None)

    def with_access(self, token: str) -> Grant | None:
        wanted, now = digest_of(token), clock()
        for grant in self.all():
            for digest, ends in grant.access.items():
                if hmac.compare_digest(digest, wanted) and ends > now:
                    return grant
        return None

    def issue(self, grant: Grant, *, first: bool = False) -> tuple[str, str]:
        """New access and refresh tokens for ``grant``, which is stored with them."""
        self._refresh()
        now = int(clock())
        access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        live = {} if first else {d: ends for d, ends in grant.access.items() if ends > now}
        live[digest_of(access)] = now + ACCESS_TTL_S
        grant.access = dict(list(live.items())[-MAX_LIVE_ACCESS_TOKENS:])
        grant.previous_refresh, grant.previous_ends = grant.refresh, now + REFRESH_GRACE_S
        grant.refresh, grant.refresh_ends = digest_of(refresh), now + REFRESH_TTL_S
        self._grants[grant.label] = grant
        self._save()
        return access, refresh

    def with_refresh(self, client_id: str, token: str) -> Grant | None:
        """The grant this refresh token belongs to. A token that was replaced ends the grant."""
        grant, wanted, now = self.of_client(client_id), digest_of(token), clock()
        if grant is None:
            return None
        if hmac.compare_digest(grant.refresh, wanted):
            return grant if grant.refresh_ends > now else None
        if grant.previous_refresh and hmac.compare_digest(grant.previous_refresh, wanted):
            if grant.previous_ends > now:
                return grant
            self.remove(grant.label)
        return None

    def remove(self, label: str) -> bool:
        self._refresh()
        if self._grants.pop(label, None) is None:
            return False
        self._save()
        return True

    def _load(self, data: dict[str, Any]) -> None:
        try:
            grants = [Grant.model_validate(g) for g in data.get("grants", [])]
        except ValidationError as exc:
            raise GatewayError(
                f"{self.path} is damaged.", hint="Move it away; the clients must log in again."
            ) from exc
        self._grants = {g.label: g for g in grants}

    def _dump(self) -> dict[str, Any]:
        return {"grants": [g.model_dump(mode="json") for g in self._grants.values()]}


class LoginCodes(WatchedFile):
    """At most one code at a time. It works once, and only for ten minutes."""

    def __init__(self, home: Path) -> None:
        super().__init__(gateway_dir(home) / "login.json")
        self._digest, self._ends = "", 0.0

    def create(self) -> str:
        letters = "".join(secrets.choice(_LETTERS) for _ in range(_LOGIN_CODE_LENGTH))
        self._digest, self._ends = digest_of(letters), clock() + LOGIN_CODE_TTL_S
        self._save()
        return "-".join(letters[i : i + 4] for i in range(0, len(letters), 4))

    def use(self, typed: str) -> bool:
        self._refresh()
        letters = re.sub(r"[\s-]", "", typed).upper()
        right = hmac.compare_digest(self._digest, digest_of(letters)) and self._ends > clock()
        if right:
            self.clear()
        return right

    def clear(self) -> None:
        self.path.unlink(missing_ok=True)

    def _load(self, data: dict[str, Any]) -> None:
        self._digest, self._ends = str(data.get("digest", "")), float(data.get("ends", 0))

    def _dump(self) -> dict[str, Any]:
        return {"digest": self._digest, "ends": self._ends}
