""" "Oi" gets a plain answer in every mode: no questions, no criteria, no plan, no tools."""

from __future__ import annotations

from typing import Any

import pytest

from tests.studio.conftest import Window
from tests.studio.standins import ClaudeProgram, Say, Vendor
from tests.studio.test_going_on import text_of
from tests.studio.test_modes import block, goal_of, ready
from tests.studio.test_working import finished

__all__ = ["ready"]
MODES = ["talk", "ask", "ultra", "goal"]
HELLO = "Hi! I can build models, maps and characters."


async def say(window: Window, text: str, to: str, mode: str, id_: str | None = None) -> str:
    id_ = id_ or (await window.post("/api/conversations"))["id"]
    await window.post(f"/api/conversations/{id_}/messages", text=text, to=to, mode=mode)
    await finished(window, id_)
    return id_


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("to", ["claude", "both", "team"])
async def test_a_greeting_gets_one_plain_answer(
    ready: Window, vendor: Vendor, to: str, mode: str
) -> None:
    await ready.prefer(level="max")
    heard: list[str] = []
    vendor.brain = lambda i, r, _n: heard.append(i + r) or Say(HELLO)  # type: ignore[func-returns-value]
    id_ = await say(ready, "oi", to, mode)
    conversation = await ready.get(f"/api/conversations/{id_}")
    you, answer = conversation["messages"]
    assert (answer["status"], answer["role"], text_of(answer)) == ("done", None, HELLO)
    assert (you["small_talk"], you["ask_first"], conversation["goal"]) == (True, False, None)
    assert len(heard) == 1
    assert not vendor.requests[-1][1].get("tools")
    for word in ("Ask first", "criteria", "skill_read", "Divide the user's request"):
        assert word not in heard[0]
    assert conversation["title"] == ""  # the first real wish names it


async def test_what_comes_after_it_works_as_chosen(ready: Window, vendor: Vendor) -> None:
    vendor.brain = lambda _i, _r, _n: Say(HELLO)
    id_ = await say(ready, "oi", "claude", "goal")
    vendor.brain = lambda _i, _r, _n: Say("A chair." + block(criteria=["It stands"]))
    await say(ready, "A chair", "claude", "goal", id_)
    assert [c["text"] for c in (await goal_of(ready, id_))["criteria"]] == ["It stands"]
    assert (await ready.get(f"/api/conversations/{id_}"))["title"] == "A chair"


async def test_a_yes_to_the_agent_is_no_small_talk(ready: Window, vendor: Vendor) -> None:
    vendor.brain = lambda _i, _r, _n: Say("Shall I build it?")
    id_ = await say(ready, "A chair", "claude", "talk")
    vendor.brain = lambda _i, _r, _n: Say("Built.")
    await say(ready, "sim", "claude", "talk", id_)
    assert vendor.requests[-1][1]["tools"]


async def test_trying_a_greeting_again_stays_plain(ready: Window, vendor: Vendor) -> None:
    vendor.refuses = lambda _request: (400, {"error": {"message": "Not now"}})
    id_ = await say(ready, "oi", "claude", "ask")
    failed = (await ready.get(f"/api/conversations/{id_}"))["messages"][-1]
    assert failed["status"] == "failed"
    vendor.refuses = lambda _request: None
    vendor.brain = lambda _i, _r, _n: Say(HELLO)
    path = f"/api/conversations/{id_}/retry"
    await ready.post(path, message=failed["id"], agent="claude")
    await finished(ready, id_)
    assert not vendor.requests[-1][1].get("tools")


# --- a question that is no wish, which only the model can tell ------------------------------------


async def test_a_question_becomes_no_goal(ready: Window, vendor: Vendor) -> None:
    vendor.brain = lambda _i, _r, _n: Say("R15 has fifteen parts." + block(criteria=[]))
    id_ = await say(ready, "What is R15?", "claude", "goal")
    conversation = await ready.get(f"/api/conversations/{id_}")
    assert conversation["goal"] is None
    answer = conversation["messages"][-1]
    assert (answer["role"], text_of(answer)) == (None, "R15 has fifteen parts.")


async def test_criteria_that_were_forgotten_are_asked_for_once(
    ready: Window, vendor: Vendor
) -> None:
    said: list[str] = []

    def brain(_i: str, request: str, _n: int) -> Say:
        said.append(request)
        return Say("A chair, then." + (block(criteria=["It stands"]) if len(said) == 2 else ""))

    vendor.brain = brain
    id_ = await say(ready, "A chair", "claude", "goal")
    goal = await goal_of(ready, id_)
    assert (goal["status"], len(goal["criteria"]), len(said)) == ("draft", 1, 2)
    assert "no usable list" in said[1]


async def test_a_question_is_not_divided(ready: Window, vendor: Vendor) -> None:
    vendor.brain = lambda _i, _r, _n: Say("R15 has fifteen parts." + block(tasks=[]))
    id_ = await say(ready, "What is R15?", "team", "ultra")
    messages = (await ready.get(f"/api/conversations/{id_}"))["messages"]
    assert [(m["role"], text_of(m)) for m in messages[1:]] == [(None, "R15 has fifteen parts.")]


async def test_who_asks_first_answers_a_question_without_asking(
    window: Window, program: ClaudeProgram
) -> None:
    program.steps({"text": "Fifteen parts."})
    await say(window, "What is R15?", "claude", "ask")
    told = program.saw("last")["prompt"]
    assert "When the user only asks something" in told


# --- the improver ---------------------------------------------------------------------------------


async def test_there_is_nothing_to_improve_in_a_greeting(ready: Window, vendor: Vendor) -> None:
    body: dict[str, Any] = {"text": "oi", "agent": "claude"}
    answer = await ready.send("POST", "/api/improve", **body)
    assert answer.status_code >= 400, answer.text
    assert answer.json()["error"]["message"] == "There is nothing to improve in a greeting."
    assert not vendor.requests
