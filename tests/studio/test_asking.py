"""Questions of an agent, "Ask first", and the improver that asks until the prompt is right."""

from __future__ import annotations

from typing import Any

import pytest

from forge_studio.studio.conversations import title_from
from forge_studio.studio.enhance import LONG, LONGER, MOST_OPTIONS, MOST_QUESTIONS, understood
from tests.studio.conftest import Window
from tests.studio.standins import ClaudeProgram, Say, Vendor
from tests.studio.test_working import actions, finished, wait_for

STYLE = {"question": "Which style?", "options": ["Chunky, like a toy", "Thin"]}
PARTS = {"question": "What must move?", "options": ["Tail", "Wings"], "many": True}
ASKS = ("ask_user", {"questions": [STYLE, PARTS]})


async def ask(window: Window, to: str = "claude", mode: str = "talk") -> tuple[str, str]:
    """Send a message whose answer begins with questions; the conversation and the question."""
    id_: str = (await window.post("/api/conversations"))["id"]
    await window.post(f"/api/conversations/{id_}/messages", text="A dragon", to=to, mode=mode)
    asked = await wait_for(lambda: next(iter(window.studio.toolbox._asked), None))
    return id_, asked


async def test_an_agent_waits_for_the_answers(window: Window, program: ClaudeProgram) -> None:
    program.steps({"text": "First a few questions.", "calls": [ASKS]}, {"text": "Good."})
    id_, asked = await ask(window)
    waiting = actions((await window.get(f"/api/conversations/{id_}"))["messages"][1])[0]
    assert (waiting["id"], waiting["state"]) == (asked, "waiting")
    assert waiting["questions"] == [{**STYLE, "many": False}, PARTS]

    few = await window.send("POST", f"/api/questions/{asked}", answers=["Thin"])
    assert few.status_code >= 400  # one is missing, so it still waits
    await window.post(f"/api/questions/{asked}", answers=["  Thin; but strong ", ""])
    messages = await finished(window, id_)
    assert messages[1]["status"] == "done"
    assert actions(messages[1])[0]["answers"] == ["Thin; but strong", ""]
    heard = program.saw("results")[0]
    assert not heard["error"]
    assert "Which style?\n  Thin; but strong" in heard["text"]
    assert "What must move?\n  (Left to you." in heard["text"]
    late = await window.send("POST", f"/api/questions/{asked}", answers=["a", "b"])
    assert late.status_code == 404

    program.steps({"text": "Yes."})  # and it is remembered in the conversation
    await window.talk("Go on", "claude", id_)
    assert "[asked the user, who answered:" in program.saw("last")["prompt"]
    assert "Thin; but strong" in program.saw("last")["prompt"]


async def test_a_question_ends_when_the_run_is_stopped(
    window: Window, program: ClaudeProgram
) -> None:
    program.steps({"calls": [ASKS]})
    id_, asked = await ask(window)
    await window.post("/api/run/stop")
    messages = await finished(window, id_)
    question = actions(messages[1])[0]
    assert (question["state"], question["answers"]) == ("refused", [])
    late = await window.send("POST", f"/api/questions/{asked}", answers=["a", "b"])
    assert late.status_code == 404


@pytest.mark.parametrize("asked", [
    {"questions": []}, {"questions": [STYLE] * 5},
    {"questions": [{"question": "Which?", "options": ["x"] * 7}]},
])  # fmt: skip
async def test_a_form_that_nobody_would_fill_in_is_refused(
    window: Window, program: ClaudeProgram, asked: dict[str, Any]
) -> None:
    program.steps({"calls": [("ask_user", asked)]}, {"text": "Then not."})
    found = await window.talk("A dragon", "claude")
    assert program.saw("results")[0]["error"]
    assert found["messages"][1]["status"] == "done"


async def test_ask_first_gives_the_way_to_ask_to_the_first_one(
    window: Window, vendor: Vendor, program: ClaudeProgram
) -> None:
    program.steps({"text": "The plan.", "calls": [ASKS]})
    id_, asked = await ask(window, mode="ask")
    told = program.saw("last")["prompt"]
    assert "The user chose 'Ask first'" in told and "Ask, show, confirm, then build" in told
    await window.post(f"/api/questions/{asked}", answers=["Thin", "Tail"])
    messages = await finished(window, id_)
    assert messages[0]["ask_first"] is True

    program.steps({"text": "A hat."})
    await window.talk("And a hat", "claude", id_)  # chosen again for each message
    assert "The user chose 'Ask first'" not in program.saw("last")["prompt"]

    await window.sign_in_chatgpt()
    heard: list[str] = []
    vendor.brain = lambda i, r, _n: heard.append(i + str(r)) or Say("VERDICT: APPROVED")
    await window.prefer(
        team={"planner": "chatgpt", "builder": "chatgpt", "reviewer": "chatgpt"},
        skills_off=["forge-ask-first"],  # the button means it, whatever the shelf says
    )
    new = (await window.post("/api/conversations"))["id"]
    path = f"/api/conversations/{new}/messages"
    await window.post(path, text="A castle", to="team", mode="ask")
    await finished(window, new)
    assert ["The user chose 'Ask first'" in words for words in heard] == [True, False, False]


async def test_who_may_ask(window: Window) -> None:
    def may(role: Any) -> bool:
        return "ask_user" in {t.name for t in window.studio.toolbox.tools_for(role)}

    assert [may(r) for r in (None, "planner", "builder", "lead")] == [True] * 4
    assert [may(r) for r in ("reviewer", "tester")] == [False] * 2


async def test_nobody_is_asked_in_a_persistent_run(window: Window, program: ClaudeProgram) -> None:
    program.steps({"text": "1. It stands."})
    id_ = (await window.post("/api/conversations"))["id"]
    path = f"/api/conversations/{id_}/messages"
    await window.post(path, text="A table", to="claude", mode="goal")
    await finished(window, id_)
    assert "ask_user" not in program.saw("tools")


ANSWER = """\
<prompt>**Goal:** a pine chair, 0.9 m tall.</prompt>
=== CHANGES ===
- Added a size
2. Named the wood
=== QUESTIONS ===
? Who sits on it? | A child | A giant |
- Old or new?
"""


async def test_the_improver_asks_and_hears(window: Window, program: ClaudeProgram) -> None:
    program.steps({"text": ANSWER})
    first = await window.post("/api/improve", text="a chair", agent="claude")
    assert first == {
        "text": "**Goal:** a pine chair, 0.9 m tall.",
        "changes": ["Added a size", "Named the wood"],
        "questions": [
            {"question": "Who sits on it?", "options": ["A child", "A giant"], "many": False},
            {"question": "Old or new?", "options": [], "many": False},
        ],
    }
    assert f"up to {LONG} words" in program.saw("last")["instructions"]

    await window.post(
        "/api/improve", text="a chair", agent="claude", better="A pine chair, blue.",
        answers=[{"question": "Who sits on it?", "answer": "A giant"}], more="with arms",
        longer=True,
    )  # fmt: skip
    asked = program.saw("last")
    for words in ("a chair", "A pine chair, blue.", "Who sits on it?\n  A giant", "with arms",
                  "wants more detail"):  # fmt: skip
        assert words in asked["prompt"], words
    assert f"up to {LONGER} words" in asked["instructions"]
    assert (await window.get("/api/state"))["conversations"] == []


async def test_the_improver_knows_the_kind_of_game(window: Window, program: ClaudeProgram) -> None:
    program.steps({"text": ANSWER})
    await window.post("/api/improve", text="mapa para roube um dragão", agent="claude")
    assert "kind `steal`" in program.saw("last")["instructions"]
    await window.post("/api/improve", text="a chair", agent="claude")
    assert "kind `" not in program.saw("last")["instructions"]
    await window.post("/api/improve", text="um mapa", agent="claude", more="para um obby",
                      answers=[])  # fmt: skip
    assert "kind `obby`" in program.saw("last")["instructions"]


@pytest.mark.parametrize(("text", "title"), [
    ("Goal\n- A pine chair\n- Blue", "A pine chair"), ("# Goal\nA pine chair", "A pine chair"),
    ("A table\nand four chairs", "A table"), ("- A table", "A table"), ("  ", "New conversation"),
])  # fmt: skip
def test_a_heading_is_no_title(text: str, title: str) -> None:
    assert title_from(text) == title


def test_an_improver_that_forgets_the_form_still_helps() -> None:
    assert understood("A chair.") == understood("A chair.\n=== CHANGES ===\n\n")
    only = understood("A chair.\n=== QUESTIONS ===\n? Old? | yes | no")
    assert (only.text, only.changes, only.questions[0].options) == ("A chair.", [], ["yes", "no"])
    options = "|".join("abcdefgh")
    many = understood("A chair.\n=== QUESTIONS ===\n" + f"? Old? | {options}\n" * 9)
    assert len(many.questions) == MOST_QUESTIONS
    assert len(many.questions[0].options) == MOST_OPTIONS
