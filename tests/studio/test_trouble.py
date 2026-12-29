"""What happens when the computer itself makes trouble: a full disk, a file that is in use."""

from __future__ import annotations

from typing import Any

import pytest

from tests.studio.conftest import Window
from tests.studio.standins import Say, Vendor

WRITE = "forge_studio.studio.conversations.write_private_json"
FULL = OSError(28, "No space left on device")


def full(*_: Any) -> None:
    raise FULL


async def connected(window: Window, vendor: Vendor) -> str:
    vendor.brain = lambda _i, _r, _done: Say("The box is ready.")
    await window.prefer(chatgpt={"via": "key", "model": "gpt-9"})
    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    return str((await window.post("/api/conversations"))["id"])


async def test_a_message_that_cannot_be_saved_holds_nobody_up(
    window: Window, vendor: Vendor, monkeypatch: pytest.MonkeyPatch
) -> None:
    id_ = await connected(window, vendor)
    with monkeypatch.context() as broken:
        broken.setattr(WRITE, full)
        answer = await window.send(
            "POST", f"/api/conversations/{id_}/messages", text="A box", to="chatgpt"
        )
        assert answer.status_code == 409
        assert "could not be saved" in answer.json()["error"]["message"]
    assert (await window.get("/api/state"))["run"] is None
    found = await window.talk("A box", "chatgpt", id_)
    assert [m["author"] for m in found["messages"]] == ["you", "chatgpt"]


async def test_an_answer_that_cannot_be_saved_is_still_shown(
    window: Window, vendor: Vendor, monkeypatch: pytest.MonkeyPatch
) -> None:
    id_ = await connected(window, vendor)
    told: list[dict[str, Any]] = []
    publish = window.studio.hub.publish
    monkeypatch.setattr(window.studio.hub, "publish",
                        lambda kind, **more: (told.append({"kind": kind, **more}), publish(kind, **more)))  # fmt: skip
    write = window.studio.conversations.save

    def once(conversation: Any) -> None:
        write(conversation)
        monkeypatch.setattr(WRITE, full)  # the disk is full from now on

    monkeypatch.setattr(window.studio.conversations, "save", once)
    found = await window.talk("A box", "chatgpt", id_)
    assert found["messages"][-1]["status"] == "done"
    shown = [e["message"] for e in told if e["kind"] == "message"]
    assert shown[-1]["status"] == "done"
    assert any(e["kind"] == "trouble" and "could not be saved" in e["message"] for e in told)
    assert (await window.get("/api/state"))["run"] is None
