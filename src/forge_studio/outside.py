"""Starting programs that are not ours from the packaged Windows executables.

A PyInstaller executable tells Windows to look for DLLs in its own folder first, and every program
it starts inherits that. Blender would then load our copies of DLLs that it brings itself, and stop.
See "Launching external programs from the frozen application" in PyInstaller's manual.
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def outside_program() -> Iterator[None]:
    """Start the program inside this block. It changes nothing unless Forge is an executable."""
    folder = getattr(sys, "_MEIPASS", None)
    if sys.platform != "win32" or folder is None:
        yield
        return
    import ctypes  # noqa: PLC0415 - only here

    kernel = ctypes.windll.kernel32
    kernel.SetDllDirectoryW(None)
    try:
        yield
    finally:
        kernel.SetDllDirectoryW(str(folder))
