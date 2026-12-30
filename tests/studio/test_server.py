"""Who may talk to the Studio's server, and what it keeps."""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

import httpx2
import pytest

from forge_studio.studio.conversations import ActionPart, ConversationStore, Message
from forge_studio.studio.events import RESET, EventHub
from tests.studio.conftest import Window


async def test_only_the_window_gets_in(window: Window) -> None:
    base = str(window.http.base_url)
    async with httpx2.AsyncClient(base_url=base) as stranger:
        for path in ("/", "/api/state", "/api/events", "/static/index.html", "/?key=wrong"):
            assert (await stranger.get(path)).status_code == 403, path
        assert (await stranger.post("/agent/mcp", json={})).status_code == 401
        wrong = {"Authorization": "Bearer nobody"}
        assert (await stranger.post("/agent/mcp", json={}, headers=wrong)).status_code == 401


@pytest.mark.parametrize(
    "headers", [{"Origin": "https://evil.example"}, {"Origin": "null"}, {"Host": "evil.example"}]
)
async def test_other_origins_and_hosts_are_refused(window: Window, headers: dict[str, str]) -> None:
    answer = await window.http.post("/api/run/stop", headers=headers)
    assert answer.status_code == 403


async def test_a_change_needs_an_origin(window: Window) -> None:
    del window.http.headers["Origin"]
    assert (await window.http.post("/api/run/stop")).status_code == 403
    assert (await window.http.get("/api/state")).status_code == 200


async def test_the_page_may_not_load_from_elsewhere(window: Window) -> None:
    policy = (await window.http.get("/")).headers["content-security-policy"]
    assert "default-src 'none'" in policy
    assert "script-src 'self';" in policy
    assert "unsafe" not in policy


async def test_wrong_input_is_a_clear_error(window: Window) -> None:
    id_ = (await window.post("/api/conversations"))["id"]
    path = f"/api/conversations/{id_}/messages"
    for body in (
        {"text": "x", "to": "nobody"},
        {"text": "x"},
        {"text": "x", "to": "claude", "a": 1},
    ):
        answer = await window.http.post(path, json=body)
        assert answer.json()["error"]["code"] == "BAD_REQUEST"
    empty = await window.send("POST", path, text="  ", to="claude")
    assert "Write a message" in empty.json()["error"]["message"]
    for bad in ("../../etc/passwd", "x", "%2e%2e%2fpreferences"):
        assert (await window.http.get(f"/api/conversations/{bad}")).status_code == 404
        assert (await window.http.get(f"/api/images/{bad}")).status_code == 404


async def test_files_outside_forge_are_not_revealed(window: Window) -> None:
    answer = await window.http.post("/api/reveal", json={"path": "/etc/passwd"})
    assert answer.json()["error"]["code"] == "PATH_NOT_ALLOWED"


async def test_another_program_is_not_taken_for_blender(window: Window, tmp_path: Path) -> None:
    fake = tmp_path / "blender"
    fake.write_text("#!/bin/sh\necho hello\n")
    fake.chmod(0o755)
    before = window.studio.app.settings.blender.path
    for path in ("/bin/sh", "blender", str(tmp_path / "blender-none"), str(fake)):
        answer = await window.http.post("/api/blender", json={"path": path})
        assert "not Blender" in answer.json()["error"]["message"], path
    assert window.studio.app.settings.blender.path == before


async def test_conversations_are_listed_renamed_and_deleted(window: Window) -> None:
    id_ = (await window.talk("First words of it", "claude"))["id"]
    renamed = await window.send("PATCH", f"/api/conversations/{id_}", title="  Chair ")
    assert renamed.json()["title"] == "Chair"
    assert [c["title"] for c in (await window.get("/api/state"))["conversations"]] == ["Chair"]
    assert (await window.send("DELETE", f"/api/conversations/{id_}")).status_code == 200
    assert (await window.get("/api/state"))["conversations"] == []


def test_a_crash_leaves_no_running_message(tmp_path: Path) -> None:
    store = ConversationStore(tmp_path)
    conversation = store.create()
    part = ActionPart(id="A", tool="t", title="T", risk="write", state="waiting")
    conversation.messages.append(Message(author="claude", status="working", parts=[part]))
    store.save(conversation)
    (tmp_path / "broken.json").write_text("{")
    again = ConversationStore(tmp_path)
    assert len(again.heads()) == 1
    message = again.get(conversation.id).messages[0]
    assert message.status == "stopped"
    assert isinstance(message.parts[0], ActionPart)
    assert message.parts[0].state == "failed"


async def test_events_can_be_picked_up_again() -> None:
    hub = EventHub(keep=3)
    for number in range(5):
        hub.publish("n", number=number)

    async def first(after: int) -> list[tuple[int, str]]:
        found = []
        async for event in hub.follow(after, beat_s=0.05):
            if event is None:
                return found
            found.append((event.seq, event.kind))
        return found

    assert await first(3) == [(4, "n"), (5, "n")]
    assert await first(0) == [(5, RESET)]  # what it missed is gone
    assert await first(99) == [(5, RESET)]  # from an earlier start of the app
    waiting = asyncio.create_task(first(5))
    await asyncio.sleep(0.01)
    hub.publish("late")
    assert await waiting == [(6, "late")]


async def test_the_event_stream_of_a_message(window: Window) -> None:
    seq = (await window.get("/api/state"))["seq"]
    await window.talk("A box", "claude")
    kinds = []
    async with window.http.stream("GET", f"/api/events?after={seq}") as stream:
        async for line in stream.aiter_lines():
            if line.startswith("data: "):
                event = json.loads(line.removeprefix("data: "))
                kinds.append(event["kind"])
                if event["kind"] == "run" and event["run"] is None:
                    break
    kinds = [k for k in kinds if k not in ("stage", "accounts", "infinity")]
    assert kinds[:4] == ["message", "conversation", "run", "message"]
    assert "text" in kinds
    assert kinds[-2:] == ["message", "run"]


async def test_an_idle_connection_stays_open(window: Window) -> None:
    """Clients let go of one after about five seconds. A server that does it at the same moment
    cuts off the call that is just on its way."""
    address = urlsplit(window.running.address)
    reader, writer = await asyncio.open_connection(address.hostname, address.port)
    for idle in (6, 0):
        writer.write(f"GET /api/state HTTP/1.1\r\nHost: {address.netloc}\r\n\r\n".encode())
        head = await reader.readuntil(b"\r\n\r\n")
        length = re.search(rb"content-length: (\d+)", head, re.IGNORECASE)
        assert length is not None
        await reader.readexactly(int(length[1]))
        await asyncio.sleep(idle)
    writer.close()


async def test_a_change_of_the_settings_leaves_the_others_alone(window: Window) -> None:
    where = "PATCH", "/api/preferences"
    await window.prefer(limits={"steps": 40}, infinity={"use": {"groq": True}})
    await window.send(*where, limits={"day_tokens": 5000})
    chain = {"use": {"own": False}, "order": ["own", "claude"]}
    await window.send(*where, infinity=chain, level="high")
    await window.send(*where, limits={"steps": None}, providers={"groq": {"model": "fast"}})
    value = window.studio.preferences.value
    assert (value.limits.steps, value.limits.day_tokens, value.level) == (None, 5000, "high")
    assert value.infinity.use == {"groq": True, "own": False}
    assert value.infinity.order == ["own", "claude"]
    assert value.providers["groq"].model == "fast"
    refused = await window.send(*where, limits={"day_tokens": 5}, level="low")
    assert refused.json()["error"]["code"] == "BAD_REQUEST"
    assert window.studio.preferences.value == value, "all of it or nothing"
