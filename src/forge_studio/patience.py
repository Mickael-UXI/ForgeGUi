"""Windows refuses to replace or remove a file while another process has it open, if only to read it
or to scan it for viruses. That passes in a moment, so wait for it."""

from __future__ import annotations

import sys
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")
WAIT_S = 2.0


def patiently(action: Callable[[], T], *, refuses: bool = sys.platform == "win32") -> T:
    """Do it, and on Windows try again for a moment when the file is in use."""
    end = time.monotonic() + WAIT_S
    while True:
        try:
            return action()
        except PermissionError:
            if not refuses or time.monotonic() > end:
                raise
            time.sleep(0.02)
