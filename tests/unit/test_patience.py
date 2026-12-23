from __future__ import annotations

import shutil
from functools import partial
from pathlib import Path

import pytest

from forge_studio import patience
from forge_studio.studio import folders


def test_a_file_in_use_is_waited_for(monkeypatch: pytest.MonkeyPatch) -> None:
    tries: list[int] = []

    def action() -> str:
        tries.append(1)
        if len(tries) < 3:
            raise PermissionError("in use")
        return "done"

    assert patience.patiently(action, refuses=True) == "done"
    tries.clear()
    with pytest.raises(PermissionError):  # elsewhere it means what it says
        patience.patiently(action, refuses=False)
    assert len(tries) == 1

    def never() -> None:
        raise PermissionError("not yours")

    monkeypatch.setattr(patience, "WAIT_S", 0.05)
    with pytest.raises(PermissionError):
        patience.patiently(never, refuses=True)


def test_a_folder_with_an_open_file_goes_as_soon_as_it_can(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = tmp_path / "files"
    folder.mkdir()
    (folder / "a.png").write_bytes(b"1")
    tries: list[Path] = []
    really = shutil.rmtree

    def in_use(path: Path) -> None:
        tries.append(path)
        if len(tries) < 3:
            raise PermissionError("in use")
        really(path)

    monkeypatch.setattr(folders, "patiently", partial(patience.patiently, refuses=True))
    monkeypatch.setattr(shutil, "rmtree", in_use)
    folders.remove_folder(folder)
    assert len(tries) == 3 and not folder.exists()
    folders.remove_folder(folder)  # nothing there is nothing to say
    assert not caplog.records

    def never(path: Path) -> None:
        raise PermissionError("in use for good")

    monkeypatch.setattr(patience, "WAIT_S", 0.05)
    monkeypatch.setattr(shutil, "rmtree", never)
    folders.remove_folder(folder)
    assert "could not be removed" in caplog.text
