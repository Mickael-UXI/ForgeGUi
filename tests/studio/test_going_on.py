"""Long work goes on until it is done: no end after some number of tool calls, a word when an agent
goes in circles, and a fresh request when a model has read too much."""

from __future__ import annotations

import json
from typing import Any

import pytest

from forge_studio.config import StudioSettings
from forge_studio.studio import runs
from forge_studio.studio.engines import chat_completions
from tests.studio.conftest import Window
from tests.studio.standins import ClaudeProgram, Refusal, Say, Vendor
from tests.studio.test_modes import block, goal_of, judge
from tests.studio.test_working import actions, finished

SERVICES = ["chatgpt", "own", "claude"]
GO_ON = "Go on where you stopped"
CIRCLES = "The agent did the same thing again and again without getting further."


async def connect(window: Window, vendor: Vendor, who: str) -> None:
    """ChatGPT by plan, Claude by key, or a server of the user's own; no most of calls."""
    if who == "chatgpt":
        await window.sign_in_chatgpt()
    elif who == "claude":
        await window.prefer(claude={"via": "key"})
        await window.send("PUT", "/api/accounts/claude/key", key="sk-ant-good")
    else:
        address = f"{vendor.url}/chat/v1"
        await window.prefer(providers={"own": {"address": address, "model": "big"}})
    window.studio.runs._max_steps = StudioSettings().max_steps


def look(number: int) -> tuple[str, dict[str, Any]]:
    """A call that needs no Blender and is a new one for every number."""
    return "forge_search_tools", {"query": f"tool {number}"}


def text_of(message: dict[str, Any]) -> str:
    return "".join(p["text"] for p in message["parts"] if p["kind"] == "text")


def asked(vendor: Vendor) -> list[str]:
    """What the models read, one text for each request, without instructions and tools."""
    kinds = {"responses": "input", "chat": "messages", "messages": "messages"}
    return [json.dumps(body[kinds[kind]]) for kind, body, _ in vendor.requests if kind in kinds]


# --- how many calls -------------------------------------------------------------------------------


def test_nothing_ends_a_turn_by_the_number_of_calls_unless_the_user_wants_it() -> None:
    assert StudioSettings().max_steps is None


@pytest.mark.parametrize("each", [1, 45])
async def test_many_calls_are_no_reason_to_stop(window: Window, vendor: Vendor, each: int) -> None:
    await connect(window, vendor, "chatgpt")
    vendor.brain = lambda _i, _r, done: (
        Say("", [look(n) for n in range(done, done + each)]) if done < 45 else Say("Finished.")
    )
    message = (await window.talk("Look around", "chatgpt"))["messages"][1]
    assert message["status"] == "done", message["problem"]
    assert len(actions(message)) == 45
    assert text_of(message).endswith("Finished.")


async def test_a_round_of_the_persistent_mode_is_not_cut_off(
    window: Window, vendor: Vendor
) -> None:
    await connect(window, vendor, "claude")

    def brain(instructions: str, _request: str, done: int) -> Say:
        if "is the lead" in instructions:
            return Say("A map." + block(criteria=["It has trees"]))
        if "is the tester" in instructions:
            return Say(judge(True))
        return Say("", [look(done)]) if done < 45 else Say("Finished.")

    vendor.brain = brain
    id_ = (await window.post("/api/conversations"))["id"]
    path = f"/api/conversations/{id_}"
    await window.post(f"{path}/messages", text="A map", to="claude", mode="goal")
    await goal_of(window, id_)
    await window.post(f"{path}/goal", criteria=["It has trees"])
    goal = await goal_of(window, id_)
    assert (goal["status"], len(goal["rounds"])) == ("met", 1), goal


async def test_the_number_that_the_user_set_is_kept(window: Window, vendor: Vendor) -> None:
    await connect(window, vendor, "chatgpt")
    await window.prefer(limits={"steps": 3})
    heard: list[str] = []

    def brain(_i: str, request: str, done: int) -> Say:
        if done == 0:
            return Say("", [look(n) for n in range(9)])
        heard.append(request)
        return Say("Six are missing.")

    vendor.brain = brain
    message = (await window.talk("Look around", "chatgpt"))["messages"][1]
    assert len(actions(message)) == 3
    assert "You have used every tool call of this turn" in heard[0]
    assert (message["status"], text_of(message)) == ("done", "Six are missing.")  # it may explain


async def test_after_the_most_of_the_user_it_goes_on_from_there(
    window: Window, vendor: Vendor
) -> None:
    await connect(window, vendor, "claude")
    await window.prefer(limits={"steps": 1})
    vendor.brain = lambda _i, _r, done: Say("The walls stand.", [look(done)])
    said = await window.talk("Build a castle", "claude")
    message = said["messages"][1]
    assert message["problem"]["code"] == "LIMIT_REACHED"
    vendor.requests.clear()
    vendor.brain = lambda _i, _r, _done: Say("The towers stand too.")
    await window.post(
        f"/api/conversations/{said['id']}/retry", message=message["id"], agent="claude"
    )
    messages = await finished(window, said["id"])
    assert text_of(messages[-1]) == "The towers stand too."
    assert messages[1]["id"] == message["id"]  # what was built and said stays
    assert "Go on from there" in asked(vendor)[0]


# --- going in circles -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "call",
    [
        ("forge_server_info", {}),  # works, and says nothing new
        ("forge_explain_tool", {"name": "forge_no_such_tool"}),  # never works
    ],
)
async def test_going_in_circles_ends(
    window: Window, vendor: Vendor, call: tuple[str, dict[str, Any]]
) -> None:
    await connect(window, vendor, "chatgpt")
    vendor.brain = lambda _i, _r, _n: Say("", [call])
    message = (await window.talk("Loop", "chatgpt"))["messages"][1]
    assert (message["status"], message["problem"]["message"]) == ("failed", CIRCLES)
    assert 10 <= len(actions(message)) <= 20
    warned = [text for text in asked(vendor) if "Try another way" in text]
    assert len(warned) >= 3  # it had the chance to do something else


async def test_something_new_ends_the_circle(window: Window, vendor: Vendor) -> None:
    await connect(window, vendor, "chatgpt")
    vendor.brain = lambda _i, _r, done: (
        Say("Finished.") if done == 40
        else Say("", [look(done) if done % 9 == 0 else ("forge_server_info", {})])
    )  # fmt: skip
    message = (await window.talk("Work", "chatgpt"))["messages"][1]
    assert message["status"] == "done", message["problem"]


async def test_waiting_for_a_job_is_no_circle(window: Window, vendor: Vendor) -> None:
    await connect(window, vendor, "chatgpt")
    waits = [("forge_list_jobs", {}), ("forge_call_tool", {"name": "forge_list_jobs"})]
    vendor.brain = lambda _i, _r, done: (
        Say("", [waits[done % 2]]) if done < 40 else Say("It is ready.")
    )
    message = (await window.talk("Wait", "chatgpt"))["messages"][1]
    assert message["status"] == "done", message["problem"]


# --- more than a model can read -------------------------------------------------------------------


def step_by_step(_i: str, request: str, done: int) -> Say:
    """Works until it is told to go on in a fresh request, and then finishes."""
    if GO_ON in request:
        return Say("Everything is finished.")
    return Say(f"Part {done}.", [look(done)])


@pytest.mark.parametrize("who", SERVICES)
async def test_a_long_answer_goes_on_in_a_fresh_request(
    window: Window, vendor: Vendor, who: str
) -> None:
    await connect(window, vendor, who)
    vendor.brain = step_by_step
    vendor.reads = lambda request: (130_000 if "Part 2." in request else 100, 0)
    messages = (await window.talk("Build a castle", who))["messages"]
    assert len(messages) == 2  # for the user it is one answer
    assert messages[1]["status"] == "done", messages[1]["problem"]
    assert text_of(messages[1]).endswith("Everything is finished.")
    long, fresh = asked(vendor)[-2:]
    assert "Part 2." in long
    assert "Build a castle" in fresh
    assert fresh.count("[tool forge_search_tools: done.") == 4
    assert GO_ON in fresh
    assert "call_id" not in fresh  # nothing of the long history
    assert "tool_result" not in fresh


TOO_LONG: dict[str, Refusal] = {
    "chatgpt": (200, {"error": {"code": "context_length_exceeded", "message":
                "Your input exceeds the context window of this model."}}),
    "own": (400, {"error": {"code": None, "message":
            "This model's maximum context length is 8192 tokens. However, you requested 9001."}}),
    "claude": (400, {"type": "error", "error": {"type": "invalid_request_error", "message":
               "prompt is too long: 1003231 tokens > 1000000 maximum"}}),
}  # fmt: skip


@pytest.mark.parametrize("who", SERVICES)
async def test_a_service_that_finds_it_too_long_gets_a_fresh_request(
    window: Window, vendor: Vendor, who: str
) -> None:
    await connect(window, vendor, who)
    vendor.brain = step_by_step
    vendor.refuses = lambda request: (
        TOO_LONG[who] if "Part 1." in request and GO_ON not in request else None
    )
    message = (await window.talk("Build a castle", who))["messages"][1]
    assert message["status"] == "done", message["problem"]
    assert text_of(message).endswith("Everything is finished.")


@pytest.mark.parametrize("who", SERVICES)
async def test_a_question_that_is_too_long_is_said_plainly(
    window: Window, vendor: Vendor, who: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(chat_completions, "_SEES", {})
    await connect(window, vendor, who)
    vendor.refuses = lambda _request: TOO_LONG[who]
    message = (await window.talk("Build a castle", who))["messages"][1]
    assert message["status"] == "failed"
    assert message["problem"]["message"] == "The request is too long for this model."
    assert len(asked(vendor)) == 1  # nothing is asked twice
    assert not chat_completions._SEES  # it is no sign of a model that cannot see


async def test_claude_code_says_plainly_that_it_is_too_long(
    window: Window, program: ClaudeProgram
) -> None:
    program.steps(error="invalid_request", text="Prompt is too long")
    message = (await window.talk("Build a castle", "claude"))["messages"][1]
    assert message["problem"]["message"] == "The request is too long for this model."


# --- what counts ----------------------------------------------------------------------------------


@pytest.mark.parametrize(("who", "output"), [("chatgpt", 20), ("own", 7), ("claude", 20)])
async def test_what_a_model_reads_again_counts_a_tenth(
    window: Window, vendor: Vendor, who: str, output: int
) -> None:
    await connect(window, vendor, who)
    vendor.reads = lambda _request: (1000, 900)
    vendor.brain = lambda _i, _r, done: Say("", [look(0)]) if done == 0 else Say("Finished.")
    window.studio.runs._max_tokens = 1000  # two answers read twice as much
    message = (await window.talk("A box", who))["messages"][1]
    assert message["status"] == "done", message["problem"]
    assert message["usage"] == {"input_tokens": 2000, "output_tokens": 2 * output}
    assert window.studio.book.today() == 2 * (100 + 90 + output)


async def test_claude_code_says_what_it_read_again(window: Window, program: ClaudeProgram) -> None:
    program.steps({"text": "Hello.", "kept": 900})
    message = (await window.talk("A box", "claude"))["messages"][1]
    assert message["usage"] == {"input_tokens": 950, "output_tokens": 9}
    assert window.studio.book.today() == 50 + 90 + 9


# --- a connection that breaks ----------------------------------------------------------------------


def breaking(vendor: Vendor, times: int) -> Any:
    """One tool, then an answer that breaks off so often."""

    def brain(_i: str, request: str, done: int) -> Say:
        if GO_ON not in request and not done:
            return Say("", [look(1)])
        if times > len(broken):
            broken.append(request)
            vendor.hangs_up = 1
        return Say("The second half of this work is finished now.")

    broken: list[str] = []
    vendor.brain = brain
    return broken


@pytest.mark.parametrize("who", SERVICES)
async def test_work_goes_on_when_the_connection_breaks(
    window: Window, vendor: Vendor, monkeypatch: pytest.MonkeyPatch, who: str
) -> None:
    monkeypatch.setattr(runs, "AGAIN_AFTER_S", (0, 0, 0))
    await connect(window, vendor, who)
    broken = breaking(vendor, 2)
    message = (await window.talk("Look around", who))["messages"][1]
    assert message["status"] == "done", message["problem"]
    assert len(broken) == 2
    assert len(actions(message)) == 1
    assert text_of(message).strip() == "The second half of this work is finished now."
    assert GO_ON in asked(vendor)[-1]


async def test_a_connection_that_stays_broken_ends_the_work(
    window: Window, vendor: Vendor, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(runs, "AGAIN_AFTER_S", (0, 0, 0))
    await connect(window, vendor, "chatgpt")
    broken = breaking(vendor, 99)
    message = (await window.talk("Look around", "chatgpt"))["messages"][1]
    assert message["status"] == "failed"
    assert message["problem"]["code"] == "NO_CONNECTION"
    assert len(broken) == 4


async def test_a_service_that_is_overloaded_is_asked_again_in_the_middle_of_work(
    window: Window, vendor: Vendor, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(runs, "AGAIN_AFTER_S", (0, 0, 0))
    await connect(window, vendor, "chatgpt")
    said = {"error": {"message": "Overloaded", "code": "server_is_overloaded"}}
    refusals: list[Refusal] = [(503, said), (200, said)]
    vendor.refuses = lambda request: (
        refusals.pop() if refusals and (GO_ON in request or "call_output" in request) else None
    )
    breaking(vendor, 0)
    message = (await window.talk("Look around", "chatgpt"))["messages"][1]
    assert message["status"] == "done", message["problem"]
    assert not refusals


async def test_nobody_waits_for_a_service_that_never_answered(
    window: Window, vendor: Vendor, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(runs, "AGAIN_AFTER_S", (99,))
    await connect(window, vendor, "chatgpt")
    vendor.refuses = lambda _request: (503, {"error": {"message": "Overloaded"}})
    message = (await window.talk("Look around", "chatgpt"))["messages"][1]
    assert message["status"] == "failed"


async def test_an_answer_that_is_asked_for_again_is_shown_once(
    window: Window, vendor: Vendor
) -> None:
    await connect(window, vendor, "claude")
    vendor.brain = lambda _i, _r, done: (
        Say("Finished.") if done else Say("I look for tools.", [look(1)])
    )
    vendor.garbles = 1
    message = (await window.talk("Look around", "claude"))["messages"][1]
    assert message["status"] == "done", message["problem"]
    assert text_of(message) == "I look for tools.Finished."


async def test_calls_that_all_have_the_same_index_are_not_mixed_up(
    window: Window, vendor: Vendor
) -> None:
    await connect(window, vendor, "own")
    vendor.one_index = True
    vendor.brain = lambda _i, _r, done: (
        Say("Finished.") if done else Say("", [look(1), look(2), look(3)])
    )
    message = (await window.talk("Look around", "own"))["messages"][1]
    assert len(actions(message)) == 3
    assert "not a JSON object" not in asked(vendor)[-1]
