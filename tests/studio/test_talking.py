"""Messages to one or both agents, over each kind of account."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests.studio.conftest import Window
from tests.studio.standins import ClaudeProgram, Say, Vendor


def texts(conversation: dict[str, Any]) -> list[tuple[str, str]]:
    return [
        (m["author"], "".join(p["text"] for p in m["parts"] if p["kind"] == "text"))
        for m in conversation["messages"]
    ]


async def test_claude_code_answers(window: Window, program: ClaudeProgram) -> None:
    found = await window.talk("A red box", "claude")
    assert texts(found) == [("you", "A red box"), ("claude", "Hello from the program.")]
    answer = found["messages"][1]
    assert answer["status"] == "done", answer
    assert answer["model"] == "claude-stand-in"
    assert answer["usage"] == {"input_tokens": 50, "output_tokens": 9}
    assert found["title"] == "A red box"
    seen = program.saw("last")
    assert "A red box" in seen["prompt"]
    assert "You are Claude" in seen["instructions"]
    assert Path(seen["cwd"]).parts[-2:] == ("studio", "claude")
    assert seen["argv"][seen["argv"].index("--tools") + 1] == ""


async def test_chatgpt_answers_with_the_plan(window: Window, vendor: Vendor) -> None:
    await window.sign_in_chatgpt()
    found = await window.talk("A box", "chatgpt")
    assert texts(found)[1] == ("chatgpt", "Hello from the stand-in.")
    kind, body, headers = vendor.requests[-1]
    assert kind == "responses"
    assert headers["authorization"].startswith("Bearer at-")
    assert body["store"] is False
    assert body["stream"] is True
    assert body["model"] == "plan-a"  # the first model that the account lists
    assert [t["type"] for t in body["tools"]] == ["namespace"]
    refused = {"max_output_tokens", "metadata", "temperature", "previous_response_id", "user"}
    assert not refused & set(body)


async def test_api_keys_work_for_both(window: Window, vendor: Vendor) -> None:
    await window.prefer(claude={"via": "key"}, chatgpt={"via": "key", "model": "gpt-9"})
    for agent, key in (("claude", "sk-ant-good"), ("chatgpt", "sk-good")):
        assert (await window.send("PUT", f"/api/accounts/{agent}/key", key=key)).status_code == 200
    found = await window.talk("A box", "both")
    assert [author for author, _ in texts(found)] == ["you", "claude", "chatgpt"]
    claude, chatgpt = (r for r in vendor.requests if r[0] in ("messages", "responses"))
    assert claude[2]["authorization"] == "Bearer sk-ant-good"
    assert claude[1]["fallbacks"] == "default"
    assert chatgpt[1]["model"] == "gpt-9"
    # The second one has read what the first one said.
    assert "### Claude" in json.dumps(chatgpt[1]["input"])


async def test_an_agent_without_an_account_is_said_before_anything_is_sent(window: Window) -> None:
    conversation = (await window.post("/api/conversations"))["id"]
    answer = await window.send(
        "POST", f"/api/conversations/{conversation}/messages", text="A box", to="both"
    )
    assert answer.status_code == 409
    assert answer.json()["error"]["action"] == "connect"
    assert (await window.get(f"/api/conversations/{conversation}"))["messages"] == []
    assert window.studio.runs.current is None


@pytest.mark.parametrize(
    ("category", "code", "action"),
    [("authentication_failed", "ACCOUNT_ERROR", "connect"), ("rate_limit", "USAGE_LIMIT", None)],
)
async def test_problems_of_claude_code_are_explained(
    window: Window, program: ClaudeProgram, category: str, code: str, action: str | None
) -> None:
    program.steps(error=category, text="You've hit your limit")
    answer = (await window.talk("A box", "claude"))["messages"][1]
    assert answer["status"] == "failed"
    assert (answer["problem"]["code"], answer["problem"]["action"]) == (code, action)


async def test_claude_code_that_gets_through_after_a_refusal_has_answered(
    window: Window, program: ClaudeProgram
) -> None:
    program.steps({"error": "rate_limit"}, {"text": "The box is ready."})
    answer = (await window.talk("A box", "claude"))["messages"][1]
    assert answer["status"] == "done", answer["problem"]


async def test_a_usage_limit_in_the_stream_offers_manage_usage(
    window: Window, vendor: Vendor
) -> None:
    await window.sign_in_chatgpt()
    vendor.stream_failure = "subscription_sharing_usage_limit_exceeded"
    problem = (await window.talk("A box", "chatgpt"))["messages"][1]["problem"]
    assert (problem["code"], problem["action"]) == ("USAGE_LIMIT", "manage_usage")


async def test_a_plan_that_is_not_eligible_is_not_retried(window: Window, vendor: Vendor) -> None:
    await window.sign_in_chatgpt()
    error = {"code": "subscription_sharing_user_not_eligible", "message": "no"}
    vendor.fails_with = (403, {"error": error})
    problem = (await window.talk("A box", "chatgpt"))["messages"][1]["problem"]
    assert "does not allow" in problem["message"]
    assert sum(kind == "responses" for kind, _, _ in vendor.requests) == 1


async def test_the_step_limit_ends_a_turn(window: Window, vendor: Vendor) -> None:
    await window.sign_in_chatgpt()
    vendor.brain = lambda _i, _r, _n: Say("again", [("forge_server_info", {})])
    answer = (await window.talk("Loop", "chatgpt"))["messages"][1]
    assert answer["problem"]["code"] == "LIMIT_REACHED"
    assert sum(p["kind"] == "action" for p in answer["parts"]) == 6


async def test_the_token_limit_ends_a_run(window: Window, vendor: Vendor) -> None:
    await window.sign_in_chatgpt()
    window.studio.runs._max_tokens = 200
    vendor.brain = lambda _i, _r, _n: Say("again", [("forge_server_info", {})])
    answer = (await window.talk("Loop", "chatgpt"))["messages"][1]
    assert "200 tokens" in answer["problem"]["message"]


async def test_a_model_name_is_no_command(window: Window, program: ClaudeProgram) -> None:
    await window.prefer(claude={"model": "opus & calc"})
    messages = await window.talk("A box", "claude")
    assert messages["messages"][-1]["problem"]["message"] == "No model has such a name."
    assert not (program.folder / "last.json").exists()
