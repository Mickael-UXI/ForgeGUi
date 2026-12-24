"""What is in the way of a connection, with real sockets on this computer."""

from __future__ import annotations

import asyncio
import json
import os
import socket
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path

import pytest

from forge_studio.studio.accounts import reach
from forge_studio.studio.accounts.reach import (
    Detour,
    Set,
    Way,
    look,
    way_of_app,
    way_of_claude_code,
)
from tests.protocol.test_transports import free_port
from tests.studio.conftest import Window
from tests.studio.standins import ClaudeProgram, Vendor

REFUSED = "API Error: Connection refused — a firewall or proxy may be blocking it (ECONNREFUSED)"


@pytest.fixture
def nobody() -> str:
    """An address of this computer where no program listens. The port must be free, not taken without
    listening: macOS does not refuse such a connection, it says nothing at all."""
    return f"http://127.0.0.1:{free_port()}"


def settings(**values: str) -> Path:
    file = reach._claude_settings()[0]
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({"env": values}), encoding="utf-8")
    return file


# --- which way ------------------------------------------------------------------------------------


def test_the_usual_way_of_claude_code() -> None:
    way = way_of_claude_code()
    assert way is not None and way.proxy is None and way.unusual == []
    assert (way.to.host, way.to.port, way.to.shown) == (
        "api.anthropic.com",
        443,
        "api.anthropic.com",
    )


def test_its_settings_file_wins_over_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:1111")
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:2222")
    way = way_of_claude_code()
    assert way and way.proxy and (way.to.port, way.proxy.port) == (1111, 2222)
    assert way.to.whose() == "The variable ANTHROPIC_BASE_URL of this computer sets it."
    file = settings(ANTHROPIC_BASE_URL="http://127.0.0.1:3333", HTTPS_PROXY="127.0.0.1:4444")
    way = way_of_claude_code()
    assert way and way.proxy and (way.to.port, way.proxy.port) == (3333, 4444)
    assert str(file) in way.to.whose() and str(file) in way.proxy.whose()


@pytest.mark.parametrize("name", ["HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY", "https_proxy"])
def test_every_proxy_variable_counts(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    monkeypatch.setenv(name, "http://127.0.0.1:9")
    way = way_of_claude_code()
    assert way and way.proxy and way.proxy.name.upper() == name.upper()
    monkeypatch.setenv("NO_PROXY", "example.org, .anthropic.com")
    way = way_of_claude_code()
    assert way and way.proxy is None


def test_another_cloud_is_not_ours_to_try(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDE_CODE_USE_BEDROCK", "0")
    assert way_of_claude_code() is not None
    monkeypatch.setenv("CLAUDE_CODE_USE_BEDROCK", "1")
    assert way_of_claude_code() is None


def test_a_broken_settings_file_is_no_reason_to_stop() -> None:
    settings().write_text("{ not json", encoding="utf-8")
    assert way_of_claude_code() == Way("Claude", Set(reach.ANTHROPIC))


def test_the_way_of_the_app_follows_the_system(monkeypatch: pytest.MonkeyPatch) -> None:
    found = {"https": "http://127.0.0.1:9"}
    monkeypatch.setattr("urllib.request.getproxies", lambda: found)
    way = way_of_app("ChatGPT", "https://api.openai.com/v1")
    assert way.proxy and way.proxy.whose() == "The proxy settings of this computer set it."
    monkeypatch.setenv("https_proxy", "http://127.0.0.1:9")
    way = way_of_app("ChatGPT", "https://api.openai.com/v1")
    assert way.proxy and "https_proxy" in way.proxy.whose().lower()  # Windows writes it large
    assert way_of_app("Ollama", "http://127.0.0.1:11434/v1").proxy is None
    found["no"] = "openai.com"
    assert way_of_app("ChatGPT", "https://api.openai.com/v1").proxy is None


# --- what is there --------------------------------------------------------------------------------


async def test_any_answer_is_an_answer(vendor: Vendor) -> None:
    found = await look(Way("Claude", Set(vendor.url)))
    assert found.ok and found.notes == [] and found.message == ""


async def test_a_program_that_is_off_is_named_with_who_wants_it(nobody: str) -> None:
    door = nobody.removeprefix("http://")
    found = await look(Way("Claude", Set(nobody, "ANTHROPIC_BASE_URL", "C:\\s.json")))
    assert not found.ok
    assert found.message == f"Claude should use the address {door}, but nothing answers there."
    assert found.hint.startswith("ANTHROPIC_BASE_URL in the file C:\\s.json sets it.")
    found = await look(Way("Claude", Set("https://api.anthropic.com"), Set(nobody, "HTTPS_PROXY")))
    assert found.message == (
        f"Claude should go through the proxy {door}, but nothing answers there."
    )
    found = await look(Way("Claude", Set(nobody)))
    assert found.message == f"The connection to {door} is refused." and "firewall" in found.hint


async def test_a_name_that_does_not_exist(monkeypatch: pytest.MonkeyPatch) -> None:
    async def unknown(*_a: object) -> OSError:
        return socket.gaierror(-2, "Name or service not known")

    monkeypatch.setattr(reach, "_knock", unknown)
    found = await look(Way("ChatGPT", Set("https://api.openai.com/v1")))
    assert found.message == "The address api.openai.com was not found." and "DNS" in found.hint
    found = await look(Way("ChatGPT", Set("https://nowhere.invalid", "X")))
    assert found.message == "The address nowhere.invalid does not exist."


async def test_nothing_secret_of_an_address_is_shown(nobody: str) -> None:
    port = nobody.rsplit(":", 1)[1]
    way = Way("Claude", Set(f"http://127.0.0.1:{port}/v1?token=hush"),
              Set(f"http://ann:hush@127.0.0.1:{port}", "HTTPS_PROXY"))  # fmt: skip
    found = await look(way)
    assert "hush" not in json.dumps([found.shown(), way.unusual]) and port in found.message


async def test_an_address_that_is_none() -> None:
    assert "cannot be read" in (await look(Way("Claude", Set("http://", "X")))).message
    nonsense = Set("http://127.0.0.1:nonsense", "X")
    for way in (Way("Claude", nonsense), Way("Claude", Set("https://a.example"), nonsense)):
        found = await look(way)
        assert "cannot be read" in found.message and found.setting and "X" in found.hint


Speaking = Callable[[bytes], Awaitable[str]]


@pytest.fixture
async def speaking() -> AsyncIterator[Speaking]:
    """A program that says the same to everyone."""
    servers = []

    async def start(words: bytes) -> str:
        async def say(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
            await reader.read(100)
            writer.write(words)
            await writer.drain()
            writer.close()

        servers.append(await asyncio.start_server(say, "127.0.0.1", 0))
        return f"127.0.0.1:{servers[-1].sockets[0].getsockname()[1]}"

    yield start
    for server in servers:
        server.close()


async def test_a_proxy_that_says_no(speaking: Speaking) -> None:
    for answer in (b"HTTP/1.1 407 Who are you\r\ncontent-length: 0\r\n\r\n",
                   b"HTTP/1.1 403 No\r\ncontent-length: 0\r\n\r\n"):  # fmt: skip
        proxy = Set(await speaking(answer), "HTTPS_PROXY")
        found = await look(Way("Claude", Set("https://api.anthropic.com"), proxy))
        assert found.message == (f"The proxy {proxy.shown} does not let api.anthropic.com through.")


async def test_a_door_that_opens_and_closes(speaking: Speaking) -> None:
    door = await speaking(b"")
    found = await look(Way("Claude", Set(f"http://{door}")))
    assert found.message == f"The connection to {door} breaks off."
    found = await look(Way("Claude", Set(f"https://{door}")))
    assert not found.ok


# --- in the app -----------------------------------------------------------------------------------


async def test_each_account_is_tried_on_its_own(
    window: Window, monkeypatch: pytest.MonkeyPatch, nobody: str
) -> None:
    await window.settled()
    await window.sign_in_chatgpt()
    monkeypatch.setenv("ANTHROPIC_BASE_URL", nobody)
    claude = await window.post("/api/accounts/claude/check")
    chatgpt = await window.post("/api/accounts/chatgpt/check")
    assert not claude["ok"] and chatgpt["ok"]
    accounts = (await window.get("/api/state"))["accounts"]
    assert accounts["claude"]["ready"]  # signed in is still true; the connection is not
    assert accounts["claude"]["reach"]["message"] == claude["message"]
    assert accounts["chatgpt"]["reach"]["ok"]


async def test_a_real_word_from_the_model(window: Window, program: ClaudeProgram) -> None:
    found = await window.post("/api/accounts/claude/check", answer=True)
    assert found["ok"] and found["answered"] == "claude-stand-in"
    assert program.saw("last")["prompt"] == "Say: ready"
    program.steps(error="authentication_failed")
    found = await window.post("/api/accounts/claude/check", answer=True)
    assert not found["ok"] and found["message"] == "Claude Code is not signed in."


async def test_a_broken_chat_says_the_cause_and_can_try_again(
    window: Window, program: ClaudeProgram, monkeypatch: pytest.MonkeyPatch, nobody: str,
    vendor: Vendor,
) -> None:  # fmt: skip
    await window.settled()
    program.steps(error="server_error", text=REFUSED)
    await window.post("/api/accounts/claude/check")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", nobody)  # it breaks after the last look
    talk = await window.talk("A box", "claude")
    problem = talk["messages"][1]["problem"]
    assert (problem["code"], problem["action"]) == ("NO_CONNECTION", "retry")
    assert "should use the address 127.0.0.1" in problem["message"]
    assert "ANTHROPIC_BASE_URL" in problem["hint"]
    # Still broken: said at once, and the text stays in the page.
    answer = await window.send(
        "POST", f"/api/conversations/{talk['id']}/messages", text="A box", to="claude"
    )
    assert answer.status_code == 409 and answer.json()["error"]["action"] == "retry"
    # Repaired outside of the app: the next try works without opening it again.
    monkeypatch.setenv("ANTHROPIC_BASE_URL", vendor.url)
    program.steps({"text": "Hello again."})
    assert (await window.talk("A box", "claude"))["messages"][1]["status"] == "done"


async def test_a_firewall_against_the_program_alone_is_told_apart(
    window: Window, program: ClaudeProgram
) -> None:
    program.steps(error="server_error", text=REFUSED)
    problem = (await window.talk("A box", "claude"))["messages"][1]["problem"]
    assert REFUSED in problem["message"] and "Allow the program Claude Code" in problem["hint"]


async def test_chatgpt_that_cannot_be_reached(
    window: Window, monkeypatch: pytest.MonkeyPatch, nobody: str
) -> None:
    await window.settled()
    monkeypatch.setenv("HTTP_PROXY", nobody)
    await window.post("/api/accounts/chatgpt/sign-in")
    found = await window.post("/api/accounts/chatgpt/check")
    assert "ChatGPT should go through the proxy 127.0.0.1" in found["message"]
    monkeypatch.delenv("HTTP_PROXY")
    await window.sign_in_chatgpt()  # a new sign-in forgets what was found before
    await window.post("/api/accounts/chatgpt/check")
    monkeypatch.setenv("HTTP_PROXY", nobody)
    problem = (await window.talk("A box", "chatgpt"))["messages"][1]["problem"]
    assert problem["code"] == "NO_CONNECTION" and "HTTP_PROXY" in problem["hint"]


async def test_a_new_choice_forgets_what_was_found(window: Window) -> None:
    await window.post("/api/accounts/claude/check")
    await window.prefer(claude={"via": "key"})
    assert window.studio.accounts()["claude"]["reach"] is None


async def test_a_late_look_at_the_old_way_says_nothing_about_the_new_one(
    window: Window, monkeypatch: pytest.MonkeyPatch
) -> None:
    await window.settled()
    looking, go_on = asyncio.Event(), asyncio.Event()

    async def slowly(way: Way) -> reach.Finding:
        looking.set()
        await go_on.wait()
        return reach.Finding(False, "The old way is closed.")

    monkeypatch.setattr("forge_studio.studio.app.look", slowly)
    late = asyncio.create_task(window.studio.check("claude"))
    await looking.wait()
    await window.prefer(claude={"via": "key"})
    go_on.set()
    await late
    assert window.studio.accounts()["claude"]["reach"] is None


async def test_a_setting_that_is_in_the_way_can_be_ignored(
    window: Window, program: ClaudeProgram, monkeypatch: pytest.MonkeyPatch, nobody: str
) -> None:
    await window.settled()
    monkeypatch.setenv("https_proxy", nobody)
    monkeypatch.setenv("HTTP_PROXY", nobody)
    settings(ANTHROPIC_BASE_URL=nobody, ANTHROPIC_AUTH_TOKEN="for that address")
    for agent in ("claude", "chatgpt"):
        found = await window.post(f"/api/accounts/{agent}/check")
        assert not found["ok"] and found["setting"]
    await window.prefer(direct=True)
    assert window.studio.accounts()["claude"]["reach"] is None
    for agent in ("claude", "chatgpt"):
        assert (await window.post(f"/api/accounts/{agent}/check"))["ok"]
    program.steps({"text": "Hello."})
    await window.talk("A box", "claude")
    given = program.saw("last")["settings"]["env"]
    assert given["ANTHROPIC_BASE_URL"] == reach.ANTHROPIC
    assert given["HTTPS_PROXY"] == given["HTTP_PROXY"] == given["ANTHROPIC_AUTH_TOKEN"] == ""
    await window.prefer(direct=False)
    assert (os.environ["https_proxy"], os.environ["HTTP_PROXY"]) == (nobody, nobody)
    assert not (await window.post("/api/accounts/claude/check"))["ok"]


def test_a_token_stays_when_no_other_address_was_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9")
    detour = Detour()
    assert detour.settings_of_claude_code() is None
    detour.ignore(True)
    try:
        given = detour.settings_of_claude_code()
        assert given and "ANTHROPIC_API_KEY" not in given["env"]
        assert way_of_app("ChatGPT", "https://api.openai.com").proxy is None
    finally:
        detour.ignore(False)
    assert os.environ["HTTPS_PROXY"] == "http://127.0.0.1:9" and "NO_PROXY" not in os.environ
