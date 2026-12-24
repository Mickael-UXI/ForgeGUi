"""The providers beside Claude and ChatGPT, what is left of their limits, and the improver."""

from __future__ import annotations

import json
import time

import pytest

from forge_studio.studio.limits import window_of_claude_code, windows_in
from forge_studio.studio.providers import PROVIDERS
from tests.conftest import LAUNCHERS
from tests.studio.conftest import Window
from tests.studio.standins import ClaudeProgram, Say, Vendor
from tests.studio.test_talking import texts


async def use(window: Window, vendor: Vendor, **more: object) -> None:
    address = f"{vendor.url}/chat/v1"
    await window.prefer(providers={"own": {"address": address, "model": "big", **more}})


def test_every_address_is_safe() -> None:
    for provider in PROVIDERS.values():
        if provider.kind == "local":
            assert provider.address.startswith("http://localhost:")
            assert provider.variable is None
        elif provider.kind != "own":
            assert provider.address.startswith("https://")
            assert provider.page.startswith("https://")


async def test_another_server_answers(window: Window, vendor: Vendor) -> None:
    await use(window, vendor)
    models = await window.get("/api/accounts/own/models")
    assert [m["id"] for m in models["models"]] == ["small:free", "big"]  # free ones first
    found = await window.talk("A box", "own")
    assert texts(found)[1] == ("own", "Hello from the stand-in.")
    assert found["messages"][1]["usage"] == {"input_tokens": 70, "output_tokens": 7}
    kind, body, _ = vendor.requests[-1]
    assert kind == "chat"
    names = [t["function"]["name"] for t in body["tools"]]
    assert "forge_call_tool" in names
    assert len(names) < 12  # few tools: most free plans cannot read all of them
    state = await window.get("/api/state")
    (left,) = state["usage"]["windows"]["own"]
    assert (left["name"], left["limit"], left["left"]) == ("requests", 30, 2)
    assert left["state"] == "close"
    assert 170 < left["resets_at"] - time.time() < 180
    assert state["usage"]["days"][state["usage"]["today"]]["own"]["turns"] == 1


@pytest.mark.skipif(not LAUNCHERS, reason="needs Blender")
async def test_it_uses_tools_and_gets_its_own_extras_back(window: Window, vendor: Vendor) -> None:
    await use(window, vendor)
    vendor.strict = True
    vendor.brain = lambda _i, _r, done: (
        Say("Done.") if done else Say("Looking.", [("forge_describe_capabilities", {})])
    )
    found = await window.talk("What can you do?", "own")
    action = next(p for p in found["messages"][1]["parts"] if p["kind"] == "action")
    assert action["state"] == "done", action
    assert action["ms"] >= 0
    sent = vendor.requests[-1][1]["messages"]
    assert sent[-1]["role"] == "tool"
    assert sent[-1]["tool_call_id"] == "call_0"
    assert sent[-2]["reasoning_content"] == "Let me think."
    call = sent[-2]["tool_calls"][0]
    assert json.loads(call["function"]["arguments"]) == {}
    assert call["extra_content"]["google"]["thought_signature"] == "sig"


@pytest.mark.parametrize(
    ("status", "code", "action"),
    [(401, "ACCOUNT_ERROR", "connect"), (429, "USAGE_LIMIT", None), (400, "ACCOUNT_ERROR", None)],
)
async def test_its_problems_are_explained(
    window: Window, vendor: Vendor, status: int, code: str, action: str | None
) -> None:
    await use(window, vendor)
    vendor.fails_with = (status, {"error": {"message": "tools are not supported"}})
    problem = (await window.talk("A box", "own"))["messages"][1]["problem"]
    assert (problem["code"], problem["action"]) == (code, action)
    if status == 400:
        assert "tools are not supported" in problem["message"]


async def test_a_provider_needs_a_model_a_key_and_a_safe_address(window: Window) -> None:
    path = f"/api/conversations/{(await window.post('/api/conversations'))['id']}/messages"
    for providers, to, said in (
        ({}, "groq", "no API key"),
        ({"own": {"address": "http://example.com/v1"}}, "own", "https"),
        ({"own": {}}, "own", "no address"),
    ):
        await window.prefer(providers=providers)
        answer = await window.send("POST", path, text="A box", to=to)
        assert answer.status_code == 409
        assert said in answer.json()["error"]["message"]
    states = {
        p["id"]: p["ready"] for p in (await window.get("/api/state"))["accounts"]["providers"]
    }
    assert not any(states.values())


async def test_a_team_can_mix_them(window: Window, vendor: Vendor, program: ClaudeProgram) -> None:
    await use(window, vendor)
    await window.prefer(team={"planner": "own", "builder": "claude", "reviewer": "own"})
    vendor.brain = lambda i, _r, _n: Say("Fine.\nVERDICT: APPROVED" if "reviewer" in i else "Plan.")
    found = await window.talk("Build", "team")
    assert [m["author"] for m in found["messages"]] == ["you", "own", "claude", "own"]
    assert found["messages"][-1]["verdict"] == "approved"


async def test_the_improver_changes_the_prompt_and_nothing_else(
    window: Window, vendor: Vendor
) -> None:
    await use(window, vendor)
    vendor.brain = lambda _i, _r, _n: Say(
        "A pine chair, 0.9 m tall.\n=== CHANGES ===\n- Added a size\n- Named the wood"
    )
    better = await window.post("/api/improve", text="a chair", agent="own")
    assert better == {"text": "A pine chair, 0.9 m tall.",
                      "changes": ["Added a size", "Named the wood"], "questions": []}  # fmt: skip
    assert "tools" not in vendor.requests[-1][1]
    assert (await window.get("/api/state"))["conversations"] == []


async def test_the_day_can_have_an_end(window: Window, vendor: Vendor) -> None:
    await use(window, vendor)
    await window.prefer(limits={"day_tokens": 1000})
    window.studio.book.used("own", 1000, 0)
    id_ = (await window.post("/api/conversations"))["id"]
    path = f"/api/conversations/{id_}/messages"
    answer = await window.send("POST", path, text="x", to="own")
    assert answer.json()["error"]["code"] == "LIMIT_REACHED"


def test_what_the_vendors_say_is_left() -> None:
    (tokens,) = windows_in({"anthropic-ratelimit-input-tokens-limit": "1000",
                            "anthropic-ratelimit-input-tokens-remaining": "0",
                            "anthropic-ratelimit-input-tokens-reset": "2099-01-01T00:00:00Z"})  # fmt: skip
    assert (tokens.name, tokens.state) == ("input-tokens", "reached")
    assert tokens.resets_at is not None
    assert windows_in({"x-ratelimit-remaining-requests": "abc"}) == []
    window = window_of_claude_code(
        {"status": "allowed_warning", "rateLimitType": "five_hour", "utilization": 0.91,
         "resetsAt": 2_000_000_000}
    )  # fmt: skip
    assert window is not None
    assert (window.name, window.state, window.used_part) == ("five_hour", "close", 0.91)
    assert window_of_claude_code({"status": "something new"}) is None
