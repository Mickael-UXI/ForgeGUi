"""Requests that wait in line while the agents work."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest

from forge_studio.studio.waiting import MOST_WAITING, Line
from tests.studio.conftest import Window
from tests.studio.standins import Say, Vendor
from tests.studio.test_working import wait_for


@pytest.fixture
async def ready(window: Window, vendor: Vendor) -> AsyncIterator[Window]:
    """ChatGPT is connected. Its first answer asks for a permission, and waits for it."""
    turns = iter([Say("", [("forge_delete_object", {"names": ["Box"]})])])
    vendor.brain = lambda _i, _r, _done: next(turns, Say("The work is done."))
    await window.prefer(chatgpt={"via": "key", "model": "gpt-9"})
    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    yield window


async def ask(window: Window, id_: str, text: str, **more: Any) -> Any:
    path = f"/api/conversations/{id_}/messages"
    return await window.post(path, text=text, to="chatgpt", **more)


async def busy(window: Window) -> str:
    """A conversation in which somebody works until :func:`free`."""
    id_ = str((await window.post("/api/conversations"))["id"])
    await ask(window, id_, "A box")
    await wait_for(lambda: window.studio.toolbox._waiting)
    return id_


async def free(window: Window) -> None:
    (action,) = window.studio.toolbox._waiting
    await window.post(f"/api/approvals/{action}", decision="refuse")


async def line(window: Window) -> Any:
    return (await window.get("/api/state"))["line"]


async def until_idle(window: Window) -> None:
    for _ in range(200):
        state = await window.get("/api/state")
        if state["run"] is None and (not state["line"]["waiting"] or state["line"]["held"]):
            return
        await asyncio.sleep(0.05)
    raise AssertionError("they still work")


async def said(window: Window, id_: str) -> list[str]:
    found = await window.get(f"/api/conversations/{id_}")
    return [m["parts"][0]["text"] for m in found["messages"] if m["author"] == "you"]


async def test_what_is_sent_during_the_work_is_done_after_it(ready: Window) -> None:
    first = await busy(ready)
    other = str((await ready.post("/api/conversations"))["id"])
    answer = await ask(ready, first, "A lid for the box")
    assert answer["waits"] == 1
    assert (await ask(ready, other, "A tree with fruit"))["waits"] == 2
    waiting = (await line(ready))["waiting"]
    assert [w["text"] for w in waiting] == ["A lid for the box", "A tree with fruit"]
    assert waiting[1]["title"] == "A tree with fruit"
    assert await said(ready, first) == ["A box"]

    await free(ready)
    await until_idle(ready)
    assert await said(ready, first) == ["A box", "A lid for the box"]
    assert await said(ready, other) == ["A tree with fruit"]
    assert (await line(ready)) == {"held": False, "why": None, "waiting": []}


async def test_stop_holds_the_line_until_the_user_says_go(ready: Window) -> None:
    id_ = await busy(ready)
    await ask(ready, id_, "A lid for the box")
    await ready.post("/api/run/stop")
    held = await line(ready)
    assert held["held"]
    assert held["why"] == "You stopped the agents."
    assert await said(ready, id_) == ["A box"]
    await ready.post("/api/line/go")
    await until_idle(ready)
    assert await said(ready, id_) == ["A box", "A lid for the box"]


async def test_a_failure_holds_the_line_and_keeps_the_request(ready: Window) -> None:
    id_ = await busy(ready)
    await ask(ready, id_, "A lid for the box")
    await ask(ready, id_, "Paint it red")
    await ready.send("DELETE", "/api/accounts/chatgpt/key")
    await free(ready)
    await until_idle(ready)
    held = await line(ready)
    assert held["held"]
    assert held["why"]
    assert [w["text"] for w in held["waiting"]] == ["A lid for the box", "Paint it red"]


async def test_one_can_be_taken_out_and_a_deleted_conversation_takes_its_own_along(
    ready: Window,
) -> None:
    id_ = await busy(ready)
    other = str((await ready.post("/api/conversations"))["id"])
    for text, where in (("A lid", id_), ("A tree", other), ("A stone", other)):
        await ask(ready, where, text)
    lid = (await line(ready))["waiting"][0]["id"]
    assert (await ready.send("DELETE", f"/api/line/{lid}")).status_code == 200
    assert (await ready.send("DELETE", f"/api/line/{lid}")).status_code == 404
    assert (await ready.send("DELETE", f"/api/conversations/{other}")).status_code == 200
    assert (await line(ready))["waiting"] == []


async def test_a_line_has_an_end(ready: Window) -> None:
    id_ = await busy(ready)
    for number in range(MOST_WAITING):
        await ask(ready, id_, f"Number {number}")
    more = await ready.send(
        "POST", f"/api/conversations/{id_}/messages", text="One more", to="chatgpt"
    )
    assert more.status_code == 409


async def test_the_line_is_still_there_after_the_app_was_closed(
    ready: Window, tmp_path: Path
) -> None:
    id_ = await busy(ready)
    await ask(ready, id_, "A lid for the box")
    kept = Path(ready.studio.line.path)
    again = Line(kept, lambda _line: None, ready.studio.line.start, lambda: False)
    assert again.state()["held"]
    assert again.state()["why"] == "The app was closed."
    assert [w["text"] for w in again.state()["waiting"]] == ["A lid for the box"]
