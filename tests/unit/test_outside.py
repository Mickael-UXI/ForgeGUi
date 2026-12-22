from __future__ import annotations

import ctypes
import sys
from types import SimpleNamespace

import pytest

from forge_studio.outside import outside_program


def test_an_executable_forgets_its_dll_folder_only_while_it_starts_a_program(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    told: list[str | None] = []
    kernel = SimpleNamespace(SetDllDirectoryW=told.append)
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(kernel32=kernel), raising=False)
    monkeypatch.setattr(sys, "platform", "win32")
    with outside_program():
        pass
    assert told == []  # not an executable
    monkeypatch.setattr(sys, "_MEIPASS", r"C:\App\_internal", raising=False)
    with pytest.raises(OSError), outside_program():
        assert told == [None]
        raise OSError
    assert told == [None, r"C:\App\_internal"]
