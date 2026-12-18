"""ULID generation (time-ordered, URL-safe ids) without an extra dependency.

Why: ids double as correlation ids and job ids; sorting them lexicographically sorts them by
creation time, which makes SQLite listing and log reading easy.
"""

from __future__ import annotations

import os
import time

_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def new_ulid(now_ms: int | None = None) -> str:
    """Return a 26-character ULID (48-bit ms timestamp + 80 random bits)."""
    ts = int(time.time() * 1000) if now_ms is None else now_ms
    value = (ts << 80) | int.from_bytes(os.urandom(10), "big")
    chars = []
    for _ in range(26):
        chars.append(_CROCKFORD[value & 0x1F])
        value >>= 5
    return "".join(reversed(chars))


def ulid_timestamp_ms(ulid: str) -> int:
    """Decode the millisecond timestamp embedded in a ULID."""
    value = 0
    for ch in ulid[:10]:
        value = (value << 5) | _CROCKFORD.index(ch)
    return value
