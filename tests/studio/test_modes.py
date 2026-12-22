"""Ultra Code and the persistent mode, with stand-in models."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from forge_studio.errors import StudioError
from forge_studio.studio.check import run_check, take_apart
from forge_studio.studio.conversations import Conversation, GoalRound, _settle
from forge_studio.studio.goals import _stands_still
from forge_studio.studio.ultra import read_tasks
from tests.studio.conftest import Window
from tests.studio.standins import Say, Vendor
from tests.studio.test_working import finished, wait_for


def block(**data: Any) -> str:
    return f"\n```json\n{json.dumps(data)}\n```"


@pytest.fixture
async def ready(window: Window) -> Window:
    """Both vendors by key, so that both answer with ``vendor.brain``."""
    await window.prefer(claude={"via": "key"}, chatgpt={"via": "key", "model": "gpt-9"})
    for agent, key in (("claude", "sk-ant-good"), ("chatgpt", "sk-good")):
        await window.send("PUT", f"/api/accounts/{agent}/key", key=key)
    return window


async def begin(window: Window, text: str, mode: str) -> str:
    id_: str = (await window.post("/api/conversations"))["id"]
    await window.post(f"/api/conversations/{id_}/messages", text=text, to="team", mode=mode)
    return id_


# --- Ultra Code -----------------------------------------------------------------------------------

TASKS = [
    {"id": "a", "title": "Walls", "role": "builder", "agent": "Claude", "brief": "Make walls"},
    {"id": "b", "title": "Roof", "role": "builder", "agent": "ChatGPT", "brief": "Make a roof"},
    {"id": "c", "title": "Door", "role": "builder", "agent": "Claude", "brief": "Make a door",
     "after": ["a", "b"]},
]  # fmt: skip


def order_of(request: str) -> str:
    """The end of the prompt: what this turn has to do. The conversation stands before it."""
    return request.rsplit("The scene now:", 1)[-1]


async def test_the_lead_divides_and_everything_is_checked(ready: Window, vendor: Vendor) -> None:
    reviews = 0

    def brain(instructions: str, request: str, _n: int) -> Say:
        nonlocal reviews
        now = order_of(request)
        if "is the lead" in instructions:
            joins = "All work has ended" in now
            return Say("A house stands." if joins else "Three parts." + block(tasks=TASKS))
        if "is the reviewer" in instructions:
            reviews += 1
            return Say(f"Seen.\nVERDICT: {'CHANGES' if reviews == 1 else 'APPROVED'}")
        if "is the tester" in instructions:
            return Say("Measured.\nVERDICT: APPROVED")
        return Say("Made.")

    vendor.brain = brain
    messages = await finished(ready, await begin(ready, "A house", "ultra"))
    said = [(m["role"], m["round"], m["task"]) for m in messages[1:]]
    assert said[0] == ("lead", None, None)
    assert sorted(said[1:3]) == [("builder", None, "Roof"), ("builder", None, "Walls")]
    assert said[3] == ("builder", None, "Door")  # it waited for the two others
    assert sorted(said[4:6]) == [("reviewer", 1, None), ("tester", 1, None)]
    assert said[6] == ("builder", 2, None)  # what the review asked for
    assert sorted(said[7:9]) == [("reviewer", 2, None), ("tester", 2, None)]
    assert said[9] == ("lead", 2, None)
    assert [t["status"] for t in messages[1]["tasks"]] == ["done"] * 3
    assert "```" not in json.dumps(messages[1]["parts"])
    judges = {m["author"] for m in messages if m["round"] == 1}
    assert judges == {"claude", "chatgpt"}  # two different models


async def test_no_more_agents_than_allowed_and_a_pause_holds_all(
    ready: Window, vendor: Vendor
) -> None:
    many = [{"id": str(n), "title": f"Part {n}", "brief": "Make it"} for n in range(5)]
    vendor.brain = lambda i, r, n: (
        Say("Parts." + block(tasks=many)) if "is the lead" in i
        else Say("", [("forge_server_info", {})]) if n == 0 and "is the builder" in i
        else Say("Made.\nVERDICT: APPROVED")
    )  # fmt: skip
    await ready.prefer(ultra={"parallel": 3})
    most = 0
    publish = ready.studio.hub.publish

    def watch(kind: str, **data: Any) -> None:
        nonlocal most
        if kind == "tasks":
            most = max(most, sum(t["status"] == "working" for t in data["tasks"]))
        publish(kind, **data)

    ready.studio.hub.publish = watch  # type: ignore[method-assign]
    id_ = await begin(ready, "Parts", "ultra")
    await ready.post("/api/run/pause", paused=True)
    assert (await ready.get("/api/state"))["run"]["paused"] is True
    await asyncio.sleep(0.5)
    held = len(vendor.requests)
    await asyncio.sleep(0.4)
    assert len(vendor.requests) == held  # nobody goes on
    await ready.post("/api/run/pause", paused=False)
    messages = await finished(ready, id_)
    assert most == 3
    assert {t["status"] for t in messages[1]["tasks"]} == {"done"}


async def test_stopping_ends_every_agent(ready: Window, vendor: Vendor) -> None:
    vendor.brain = lambda i, _r, _n: (
        Say("Parts." + block(tasks=TASKS)) if "is the lead" in i
        else Say("", [("forge_delete_object", {"names": ["X"]})])
    )  # fmt: skip
    id_ = await begin(ready, "A house", "ultra")
    await wait_for(lambda: len(ready.studio.toolbox._waiting) == 2)  # two at the same time
    await ready.post("/api/run/stop")
    messages = await finished(ready, id_)
    assert [m["status"] for m in messages[2:]] == ["stopped", "stopped"]
    assert {t["status"] for t in messages[1]["tasks"]} == {"skipped"}


def test_a_list_of_tasks_is_made_safe() -> None:
    pool = ["claude", "chatgpt"]
    tasks = read_tasks({"tasks": [
        {"id": "a", "brief": "x", "after": ["b", "a"], "agent": "nobody", "role": "lead"},
        {"id": "b", "brief": "y", "after": ["a"], "agent": "ChatGPT", "role": "planner"},
        {"id": "b", "brief": "twice"}, {"id": "c"}, "text",
        *[{"brief": "more"} for _ in range(20)],
    ]}, pool)  # fmt: skip
    assert len(tasks) <= 8
    assert (tasks[0].after, tasks[0].role, tasks[0].agent) == ([], "builder", "claude")
    assert (tasks[1].after, tasks[1].role, tasks[1].agent) == (["a"], "planner", "chatgpt")
    assert read_tasks(None, pool) == read_tasks({"tasks": "no"}, pool) == []


# --- the persistent mode --------------------------------------------------------------------------


def judge(*met: bool, evidence: str = "seen") -> str:
    listed = [{"n": n, "met": m, "evidence": evidence} for n, m in enumerate(met, 1)]
    return "Checked." + block(criteria=listed)


async def goal_of(window: Window, id_: str) -> dict[str, Any]:
    await wait_for(lambda: window.studio.runs.current is None)
    goal: dict[str, Any] = (await window.get(f"/api/conversations/{id_}"))["goal"]
    return goal


async def test_it_only_ends_when_somebody_else_saw_every_criterion(
    ready: Window, vendor: Vendor
) -> None:
    verdicts = [judge(True, False), judge(True, True, evidence=""), judge(True, True)]
    asked: list[str] = []

    def brain(instructions: str, request: str, _n: int) -> Say:
        if "is the lead" in instructions:
            return Say("A lamp." + block(criteria=["It has a foot", "It is 40 cm tall"]))
        if "is the tester" in instructions:
            return Say(verdicts.pop(0))
        asked.append(order_of(request))
        return Say("Everything is finished!")

    vendor.brain = brain
    id_ = await begin(ready, "A lamp", "goal")
    goal = await goal_of(ready, id_)
    assert goal["status"] == "draft"  # nothing is built before the user agrees
    assert not asked
    texts = [c["text"] for c in goal["criteria"]]
    assert texts == ["It has a foot", "It is 40 cm tall"]
    await ready.post(f"/api/conversations/{id_}/goal", criteria=[*texts[:1], "It is 50 cm tall"])
    goal = await goal_of(ready, id_)
    assert goal["status"] == "met", goal
    assert [r["met"] for r in goal["rounds"]] == [1, 0, 2]  # no evidence, not met
    assert len(asked) == 3
    assert "It is 50 cm tall" in asked[0]
    assert goal["used"] == 120 * 7


async def test_the_users_check_has_to_pass_too(
    ready: Window, vendor: Vendor, tmp_path: Path
) -> None:
    code = tmp_path / "code"
    code.mkdir()
    (code / "test.py").write_text("import sys, pathlib\nprint('looking')\n"
                                  "sys.exit(0 if pathlib.Path('ok').exists() else 3)")  # fmt: skip
    builds: list[str] = []

    def brain(instructions: str, request: str, _n: int) -> Say:
        if "is the lead" in instructions:
            return Say("Yes." + block(criteria=["The test passes"]))
        if "is the tester" in instructions:
            return Say(judge(True))
        builds.append(order_of(request))
        if len(builds) == 2:
            (code / "ok").touch()
        return Say("Done.")

    vendor.brain = brain
    id_ = await begin(ready, "Fix it", "goal")
    await goal_of(ready, id_)
    path = f"/api/conversations/{id_}/goal"
    check = f'"{sys.executable}" test.py'
    refused = await ready.send("POST", path, criteria=["The test passes"], check=check)
    assert "open code folder" in refused.json()["error"]["message"]
    await ready.prefer(code={"path": str(code)})
    await ready.post(path, criteria=["The test passes"], check=check)
    goal = await goal_of(ready, id_)
    assert goal["status"] == "met", goal
    assert [r["check"] for r in goal["rounds"]] == [False, True]
    assert "looking" in builds[1]  # the builder reads what the test printed
    assert "code 3" in builds[1]


async def test_it_stops_without_progress_and_at_its_limits(ready: Window, vendor: Vendor) -> None:
    vendor.brain = lambda i, _r, _n: Say(
        "Yes." + block(criteria=["One", "Two"]) if "is the lead" in i
        else judge(True, False) if "is the tester" in i else "Done."
    )  # fmt: skip
    id_ = await begin(ready, "Go", "goal")
    await goal_of(ready, id_)
    path = f"/api/conversations/{id_}/goal"
    await ready.post(path, criteria=["One", "Two"], max_rounds=10)
    goal = await goal_of(ready, id_)
    assert (goal["status"], len(goal["rounds"])) == ("stuck", 4)  # one good, three no better
    await ready.post(path, criteria=["One", "Two"], max_rounds=5)
    goal = await goal_of(ready, id_)
    assert (goal["status"], len(goal["rounds"])) == ("limit", 5)
    await ready.post(path, criteria=["One", "Two"], max_rounds=20, max_tokens=goal["used"] + 600)
    goal = await goal_of(ready, id_)
    assert (goal["status"], goal["reason"]) == (
        "limit", "The most tokens you allowed are used up.",
    )  # fmt: skip
    await ready.post(f"{path}/approve")
    assert (await goal_of(ready, id_))["status"] == "approved"
    assert (await ready.send("POST", f"{path}/go-on")).status_code == 409


async def test_it_asks_what_only_the_user_knows(ready: Window, vendor: Vendor) -> None:
    def brain(instructions: str, request: str, _n: int) -> Say:
        if "is the lead" in instructions:
            return Say("Yes." + block(criteria=["It has the logo"]))
        if "is the tester" in instructions:
            return Say(judge(True))
        return Say("Done." if "Blue" in request else "I need this.\n\nQUESTION: Which colour?")

    vendor.brain = brain
    id_ = await begin(ready, "A sign", "goal")
    await goal_of(ready, id_)
    path = f"/api/conversations/{id_}/goal"
    await ready.post(path, criteria=["It has the logo"])
    goal = await goal_of(ready, id_)
    assert (goal["status"], goal["question"]) == ("question", "Which colour?")
    assert (await ready.send("POST", f"{path}/go-on")).status_code == 409
    await ready.post(f"{path}/go-on", answer="Blue")
    assert (await goal_of(ready, id_))["status"] == "met"


def test_a_goal_survives_the_end_of_the_app() -> None:
    kept = Conversation.model_validate({"goal": {"to": "claude", "status": "working", "used": 5}})
    goal = _settle(kept).goal
    assert goal is not None
    assert (goal.status, goal.used) == ("paused", 5)


def test_standing_still() -> None:
    def rounds(*met: int) -> list[GoalRound]:
        return [GoalRound(number=n, met=m) for n, m in enumerate(met, 1)]

    assert not _stands_still(rounds(0, 0, 0))
    assert _stands_still(rounds(0, 0, 0, 0))
    assert _stands_still(rounds(2, 1, 2, 1))
    assert not _stands_still(rounds(1, 1, 1, 2))


async def test_the_check_is_one_program_and_ends(tmp_path: Path) -> None:
    for command in ("a && b", "a | b", "", 'a "b'):
        with pytest.raises(StudioError):
            take_apart(command)
    missing = await run_check("no-such-program-here", tmp_path)
    assert (missing.ok, missing.summary) == (False, "There is no program no-such-program-here.")
    slow = tmp_path / "slow.py"
    slow.write_text("import time\nprint('begun', flush=True)\ntime.sleep(60)")
    found = await run_check(f'"{sys.executable}" slow.py', tmp_path, 1.5)
    assert not found.ok
    assert "stopped after" in found.summary
    assert found.output == "begun"


async def test_the_check_does_not_see_the_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret")
    (tmp_path / "env.py").write_text("import os\nprint(os.environ.get('OPENAI_API_KEY'))")
    assert (await run_check(f'"{sys.executable}" env.py', tmp_path)).output == "None"
