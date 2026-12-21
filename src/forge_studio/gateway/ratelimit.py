"""A token bucket for each caller, with bounded memory."""

from __future__ import annotations

import math
import time
from collections import OrderedDict
from collections.abc import Callable


class RateLimiter:
    """``per_minute`` requests on average, ``burst`` at once. The least recent callers are forgotten
    first, so an attacker with many addresses cannot fill the memory."""

    def __init__(
        self,
        per_minute: int,
        burst: int,
        *,
        max_keys: int = 4096,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._rate = per_minute / 60
        self._burst = float(burst)
        self._max_keys = max_keys
        self._clock = clock
        self._buckets: OrderedDict[str, tuple[float, float]] = OrderedDict()

    def take(self, key: str) -> int:
        """Use one request. Returns 0 when it is allowed, else the seconds to wait."""
        level, wait = self._level(key)
        self._buckets.pop(key, None)  # so it becomes the most recent
        self._buckets[key] = (level if wait else level - 1, self._clock())
        while len(self._buckets) > self._max_keys:
            self._buckets.popitem(last=False)
        return wait

    def wait(self, key: str) -> int:
        """The seconds to wait, without using a request."""
        return self._level(key)[1]

    def _level(self, key: str) -> tuple[float, int]:
        now = self._clock()
        level, seen = self._buckets.get(key, (self._burst, now))
        level = min(self._burst, level + (now - seen) * self._rate)
        return level, 0 if level >= 1 else max(1, math.ceil((1 - level) / self._rate))
