"""How hard a model thinks: the levels, what is really sent, and what the meter says it costs."""

from __future__ import annotations

from typing import Any

import pytest

from forge_studio.studio import reasoning
from forge_studio.studio.engines.chat_completions import _of_openrouter
from forge_studio.studio.reasoning import claude_levels, estimate, nearest, openai_levels
from tests.studio.conftest import Window
from tests.studio.standins import ClaudeProgram, Vendor


@pytest.mark.parametrize(
    ("levels", "most"),
    [
        (claude_levels("claude-opus-5-6"), "max"),
        (claude_levels("claude-opus-4-5"), "high"),
        (claude_levels("claude-haiku-4-5"), None),
        (openai_levels("gpt-6.2-sol"), "max"),
        (openai_levels("gpt-5.5"), "xhigh"),
        (openai_levels("gpt-4o"), None),
        (reasoning.other_levels("groq", "openai/gpt-oss-120b"), "high"),
        (reasoning.other_levels("groq", "llama-3.3-70b"), None),
        (reasoning.other_levels("moonshot", "kimi-k3"), "max"),
    ],
)
def test_the_strongest_level_in_the_providers_words(
    levels: reasoning.Levels, most: str | None
) -> None:
    found = nearest(levels, "max")
    assert (found and found[1]) == most


def test_a_missing_level_becomes_the_next_weaker_one() -> None:
    assert nearest(reasoning.LOW_HIGH_MAX, "medium") == ("low", "low")
    assert nearest({"high": "high"}, "low") == ("high", "high")
    assert nearest({}, "high") is None


def test_every_priced_model_is_known() -> None:
    for model in reasoning.PRICES:
        known = claude_levels(model) or openai_levels(model)
        assert known or model == "claude-haiku-4-5", model


def test_costs_rise_with_the_level_and_follow_the_users_own_turns() -> None:
    price = (2.0, 10.0)
    guessed = [estimate(level, {}, price) for level in reasoning.LEVELS]
    dollars = [g["dollars"] for g in guessed]
    assert dollars == sorted(dollars)
    assert not any(g["measured"] for g in guessed)
    own = {"high": {"turns": 4, "input_tokens": 40_000, "output_tokens": 4_000}}
    mine = estimate("high", own, price)
    assert mine == {"tokens": 11_000, "dollars": pytest.approx(0.03), "measured": True}
    assert estimate("max", own, price)["tokens"] > 11_000
    assert estimate("low", {"low": {**own["high"], "turns": 2}}, None) == {
        "tokens": guessed[0]["tokens"], "dollars": None, "measured": False,
    }  # fmt: skip


def test_openrouter_tells_what_its_models_can() -> None:
    about = {"reasoning": {"supported_efforts": ["low", "high", "xhigh"]},
             "pricing": {"prompt": "0.000002", "completion": "0.00001"}}  # fmt: skip
    found = _of_openrouter("a/b", about)
    assert found.levels == {"low": "low", "high": "high", "max": "xhigh"}
    assert found.price == (pytest.approx(2), pytest.approx(10))
    assert _of_openrouter("a/c", {"supported_parameters": ["tools"]}).levels == {}


async def use_keys(window: Window, **chatgpt: Any) -> None:
    await window.prefer(claude={"via": "key"}, chatgpt={"via": "key", **chatgpt})
    for agent, key in (("claude", "sk-ant-good"), ("chatgpt", "sk-good")):
        assert (await window.send("PUT", f"/api/accounts/{agent}/key", key=key)).status_code == 200


async def test_the_level_is_what_the_providers_get(window: Window, vendor: Vendor) -> None:
    await use_keys(window, model="gpt-5.5")
    await window.prefer(level="max", chatgpt={"via": "key", "model": "gpt-5.5"})
    found = await window.talk("A box", "both")
    sent = {kind: body for kind, body, _ in vendor.requests}
    assert sent["messages"]["output_config"] == {"effort": "max"}
    assert sent["messages"]["thinking"] == {"type": "adaptive"}
    assert sent["responses"]["reasoning"] == {"effort": "xhigh"}
    assert [m["level"] for m in found["messages"]] == [None, "max", "max"]


async def test_nothing_is_sent_to_a_model_that_has_no_levels(
    window: Window, vendor: Vendor
) -> None:
    await use_keys(window)
    await window.prefer(level="high", chatgpt={"via": "key", "model": "gpt-9"})
    found = await window.talk("A box", "chatgpt")
    assert "reasoning" not in vendor.requests[-1][1]
    assert found["messages"][1]["level"] is None
    (about,) = (await window.get("/api/thinking/chatgpt"))["agents"]
    assert (about["model"], about["levels"]) == ("gpt-9", {})


async def test_claude_code_gets_its_own_flag(window: Window, program: ClaudeProgram) -> None:
    await window.prefer(level="low")
    await window.talk("A box", "claude")
    argv = program.saw("last")["argv"]
    assert argv[argv.index("--effort") + 1] == "low"


async def test_the_meter_learns_from_real_answers(window: Window, vendor: Vendor) -> None:
    await use_keys(window)
    path = "/api/thinking/chatgpt"
    before = (await window.get(path))["agents"][0]
    assert before["model"] == "gpt-6.2-sol"
    assert before["plan"] is False
    assert before["levels"]["medium"]["measured"] is False
    for _ in range(reasoning.ENOUGH_TURNS):
        found = await window.talk("A box", "chatgpt")
    usage = found["messages"][1]["usage"]
    after = (await window.get(path))["agents"][0]["levels"]["medium"]
    assert after["measured"] is True
    assert after["tokens"] == usage["input_tokens"] + usage["output_tokens"]
    assert (await window.send("GET", "/api/thinking/nobody")).status_code == 404
