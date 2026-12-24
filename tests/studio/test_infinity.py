"""ForgeInfinity: one conversation that goes from service to service when one has run out."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from forge_studio.errors import AccountError
from forge_studio.studio import crew, infinity
from forge_studio.studio.engines.base import DECLINED, UNFINISHED, declines
from forge_studio.studio.infinity import may_cost
from forge_studio.studio.limits import back_at
from forge_studio.studio.preferences import Preferences
from tests.studio.conftest import Window
from tests.studio.standins import ClaudeProgram, Say, Vendor
from tests.studio.test_talking import texts

LIMIT = (429, {"error": {"message": "Too many requests"}})


async def test_everybody_can_use_it(window: Window) -> None:
    """Nobody has to be let in, and it needs no sign-in at Forge Studio."""
    await window.studio.claude_code.check()
    state = (await window.get("/api/state"))["infinity"]
    assert [link["agent"] for link in state["links"]] == ["claude"]
    assert state["now"] == "claude"
    assert set(state) == {"links", "now", "moves"}
    found = await window.talk("A box", "infinity")
    assert [(m["author"], m["status"]) for m in found["messages"]] == [
        ("you", "done"), ("claude", "done"),
    ]  # fmt: skip
    assert (await window.send("GET", "/api/thinking/infinity")).status_code == 200


async def test_the_next_one_goes_on_where_the_first_had_to_stop(
    chain: Window, vendor: Vendor
) -> None:
    vendor.fails_with = LIMIT
    found = await chain.talk("A red chair", "infinity")
    assert [(m["author"], m["status"]) for m in found["messages"]] == [
        ("you", "done"), ("own", "failed"), ("chatgpt", "failed"), ("claude", "done"),
    ]  # fmt: skip
    first, second = (m["problem"] for m in found["messages"][1:3])
    assert (first["code"], first["next"]) == ("USAGE_LIMIT", "chatgpt")
    assert second["next"] == "claude"
    state = (await chain.get("/api/state"))["infinity"]
    assert state["now"] == "claude"
    assert [(m["from"], m["to"]) for m in state["moves"]] == [
        ("own", "chatgpt"), ("chatgpt", "claude"),
    ]  # fmt: skip
    until = {link["agent"]: link["until"] for link in state["links"]}
    assert until["claude"] is None
    assert 0 < until["own"] - time.time() <= infinity.UNSAID_REST_S

    # The next message goes straight to the one that still works.
    vendor.fails_with = None
    sent = len(vendor.requests)
    again = await chain.talk("And a table", "infinity", found["id"])
    assert again["messages"][-1]["author"] == "claude"
    assert len(vendor.requests) == sent
    # Until the user wants the first one tried again.
    await chain.post("/api/infinity/own/wake")
    assert (await chain.get("/api/state"))["infinity"]["now"] == "own"


async def test_what_was_done_is_told_and_not_done_again(chain: Window, vendor: Vendor) -> None:
    def brain(_i: str, _r: str, done: int) -> Say:
        if done:
            vendor.fails_with = LIMIT  # from the next request on
        return Say("I looked at the scene.", [("skill_that_is_not_there", {})])

    vendor.brain = brain
    await chain.prefer(limits={"steps": 50}, infinity={"order": ["own", "claude"]})
    found = await chain.talk("A red chair", "infinity")
    own, claude = found["messages"][1:]
    assert own["status"] == "failed"
    assert "I looked at the scene." in texts(found)[1][1]
    assert claude["status"] == "done"
    conversation = chain.studio.conversations.get(found["id"])
    said = crew.prompt(conversation, "claude", None, "", "x")
    assert "I looked at the scene." in said


async def test_it_reads_how_long_a_limit_lasts(chain: Window, vendor: Vendor) -> None:
    now = time.time()
    assert 119 < (back_at({"retry-after": "120"}) or 0) - now < 122
    assert back_at({"retry-after": "Wed, 21 Oct 2037 07:28:00 GMT"}) == 2139722880
    assert back_at({}) is None
    assert back_at({"retry-after": "soon"}) is None
    chain.studio.chain.ran_out("own", AccountError("x", code="USAGE_LIMIT", back_at=now + 7200))
    chain.studio.chain.ran_out("chatgpt", AccountError("x"))  # not a limit: only a moment
    links = {x["agent"]: x for x in (await chain.get("/api/state"))["infinity"]["links"]}
    assert links["own"]["until"] == now + 7200
    assert links["chatgpt"]["until"] - now <= infinity.SHORT_REST_S + 1
    assert links["claude"]["until"] is None


async def test_when_all_have_run_out_it_says_who_comes_back_first(
    chain: Window, vendor: Vendor, program: ClaudeProgram
) -> None:
    vendor.fails_with = LIMIT
    program.steps(error="rate_limit", text="You've hit your limit")
    found = await chain.talk("A box", "infinity")
    last = found["messages"][-1]
    assert last["author"] == "claude"
    assert last["problem"]["next"] is None
    assert "can be tried again at" in last["problem"]["hint"]
    answer = await chain.send(
        "POST", f"/api/conversations/{found['id']}/messages", text="A box", to="infinity"
    )
    assert answer.status_code == 409
    assert "has run out" in answer.json()["error"]["message"]


async def test_a_model_that_declines_is_not_walked_around(chain: Window, vendor: Vendor) -> None:
    vendor.fails_with = (400, {"error": {"message": "No.", "code": "content_policy_violation"}})
    found = await chain.talk("A box", "infinity")
    assert [m["author"] for m in found["messages"]] == ["you", "own"]
    assert found["messages"][1]["problem"]["code"] == DECLINED
    assert (await chain.get("/api/state"))["infinity"]["now"] == "own"
    assert not declines(None)
    assert not declines("max_output_tokens")
    assert not infinity.Chain.passes_on(AccountError("x", code=UNFINISHED))


async def test_the_users_own_limit_ends_it(chain: Window, vendor: Vendor) -> None:
    vendor.brain = lambda _i, _r, _n: Say("Again.", [("forge_describe_capabilities", {})])
    await chain.prefer(limits={"steps": 2})
    found = await chain.talk("A box", "infinity")
    assert [m["author"] for m in found["messages"]] == ["you", "own"]
    assert found["messages"][1]["problem"]["code"] == "LIMIT_REACHED"


async def test_what_can_cost_money_waits_for_the_user(window: Window, vendor: Vendor) -> None:
    chosen = Preferences.model_validate({
        "claude": {"via": "key"},
        "providers": {"openrouter": {"model": "a/b:free"},
                      "own": {"address": "http://localhost:1234/v1"}},
    })  # fmt: skip
    assert may_cost("claude", chosen)
    assert may_cost("deepseek", chosen)
    assert not any(may_cost(a, chosen) for a in ("chatgpt", "openrouter", "own", "groq", "ollama"))
    chosen.providers["openrouter"].model = "a/b"
    assert may_cost("openrouter", chosen)

    await window.prefer(claude={"via": "key"})
    await window.send("PUT", "/api/accounts/claude/key", key="sk-ant-good")
    (link,) = (await window.get("/api/state"))["infinity"]["links"]
    assert link == {"agent": "claude", "on": False, "costs": True, "until": None, "why": None}
    answer = await window.send("GET", "/api/thinking/infinity")
    assert answer.json()["error"]["message"] == "No service is switched on in ForgeInfinity."
    await window.prefer(infinity={"use": {"claude": True}})
    assert (await window.talk("A box", "infinity"))["messages"][1]["status"] == "done"


async def test_a_dead_service_is_left_out_before_anything_is_said(
    chain: Window, vendor: Vendor
) -> None:
    await chain.prefer(providers={"own": {"address": "http://127.0.0.1:9/v1", "model": "big"}})
    found = await chain.talk("A box", "infinity")
    assert [m["author"] for m in found["messages"]] == ["you", "chatgpt"]
    links = (await chain.get("/api/state"))["infinity"]["links"]
    assert links[0]["agent"] == "own"
    assert links[0]["until"] > time.time()


async def test_agents_at_the_same_time_change_together(chain: Window, vendor: Vendor) -> None:
    """Ultra Code in ForgeInfinity: the board says who really did a task."""
    tasks = {"tasks": [{"id": i, "title": i, "role": "builder", "agent": "Claude",
                        "brief": f"make {i}", "after": []} for i in ("a", "b")]}  # fmt: skip

    def brain(_i: str, request: str, _n: int) -> Say:
        if "Divide the user" in request:
            vendor.fails_with = LIMIT
            return Say(f"Two tasks.\n```json\n{json.dumps(tasks)}\n```")
        return Say("Never asked.")

    vendor.brain = brain
    id_ = (await chain.post("/api/conversations"))["id"]
    await chain.post(
        f"/api/conversations/{id_}/messages", text="Two things", to="infinity", mode="ultra"
    )
    run = chain.studio.runs.current
    assert run is not None
    assert run.task is not None
    await asyncio.wait_for(run.task, 60)
    found: dict[str, Any] = await chain.get(f"/api/conversations/{id_}")
    lead = found["messages"][1]
    assert lead["author"] == "own"
    assert [(t["status"], t["agent"]) for t in lead["tasks"]] == [("done", "claude")] * 2
    done = {m["id"]: m for m in found["messages"]}
    assert all(done[t["message"]]["status"] == "done" for t in lead["tasks"])


async def test_a_failed_message_can_be_tried_again_with_the_chain(
    chain: Window, vendor: Vendor, program: ClaudeProgram
) -> None:
    vendor.fails_with = LIMIT
    program.steps(error="rate_limit", text="You've hit your limit")
    found = await chain.talk("A box", "infinity")
    vendor.fails_with = None
    await chain.post("/api/infinity/own/wake")
    last = found["messages"][-1]["id"]
    await chain.post(f"/api/conversations/{found['id']}/retry", message=last, agent="infinity")
    run = chain.studio.runs.current
    if run is not None and run.task is not None:
        await run.task
    found = await chain.get(f"/api/conversations/{found['id']}")
    assert (found["messages"][-1]["author"], found["messages"][-1]["status"]) == ("own", "done")
