from __future__ import annotations

import pytest

from forge_studio import patience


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
