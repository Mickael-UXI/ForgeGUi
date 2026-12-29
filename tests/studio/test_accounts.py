"""Signing in with ChatGPT, API keys, and the status of Claude Code."""

from __future__ import annotations

import asyncio
import json
import os
import stat
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest

from forge_studio.errors import AccountError
from forge_studio.studio.accounts.claude_code import ClaudeCode
from tests.studio.conftest import Window
from tests.studio.standins import ClaudeProgram, Vendor


def record(home: Path) -> dict[str, object]:
    book = json.loads((home / "studio" / "chatgpt.json").read_text())
    found: dict[str, object] = book["accounts"][book["active"]]
    return found


async def test_the_first_sign_in(window: Window, vendor: Vendor, forge_home: Path) -> None:
    await window.sign_in_chatgpt()
    asked = {k: v[0] for k, v in parse_qs(urlsplit(window.opened[0]).query).items()}
    assert asked["client_id"] == "dynamic_agent_client"
    assert asked["agent_name_hint"] == "Forge Studio"
    assert asked["ext_agent_host_id"].startswith("urn:uuid:")
    assert asked["redirect_uri"] == f"http://127.0.0.1:{window.studio.port}/auth/callback"
    assert asked["code_challenge_method"] == "S256"
    assert "chatgpt.tokens.use.direct" in asked["scope"]
    account = (await window.get("/api/state"))["accounts"]["chatgpt"]
    assert account["ready"] is True
    assert account["account"]["email"] == "someone@example.com"
    saved = record(forge_home)
    assert str(saved["client_id"]).startswith("oaiapp_")
    if os.name == "posix":
        mode = (forge_home / "studio" / "chatgpt.json").stat().st_mode
        assert stat.S_IMODE(mode) == 0o600


async def test_nothing_secret_reaches_the_page(window: Window, forge_home: Path) -> None:
    await window.sign_in_chatgpt()
    await window.send("PUT", "/api/accounts/claude/key", key="sk-ant-good-1234567")
    page = json.dumps(await window.get("/api/state"))
    saved = record(forge_home)
    for name in ("access_token", "refresh_token", "id_token", "client_id"):
        assert str(saved[name]) not in page
    assert "sk-ant-good" not in page
    events = json.dumps([event.data for event in window.studio.hub._events])
    assert str(saved["access_token"]) not in events


async def test_signing_in_again_uses_the_same_client(
    window: Window, vendor: Vendor, forge_home: Path
) -> None:
    await window.sign_in_chatgpt()
    first = record(forge_home)
    assert (await window.post("/api/accounts/chatgpt/sign-out"))["confirmed"] is True
    assert vendor.revoked == [first["refresh_token"]]
    after = record(forge_home)
    assert "access_token" not in after
    assert "refresh_token" not in after
    assert "id_token" not in after
    await window.sign_in_chatgpt()
    asked = parse_qs(urlsplit(window.opened[1]).query)
    assert asked["client_id"] == [first["client_id"]]
    assert asked["login_hint"] == ["someone@example.com"]
    assert "agent_name_hint" not in asked
    assert record(forge_home)["client_id"] == first["client_id"]


async def test_another_account_does_not_replace_the_first(
    window: Window, vendor: Vendor, forge_home: Path
) -> None:
    await window.sign_in_chatgpt()
    first = record(forge_home)
    vendor.subject, vendor.email = "user-2", "other@example.com"
    address = (await window.post("/api/accounts/chatgpt/sign-in", account="new"))["address"]
    async with httpx2.AsyncClient(follow_redirects=True) as browser:
        assert "ChatGPT is connected" in (await browser.get(address)).text
    status = window.studio.chatgpt.status()
    assert status["email"] == "other@example.com"
    assert status["others"] == [{"id": first["client_id"], "email": "someone@example.com"}]
    # The first registration only takes its own person back.
    address = (await window.post("/api/accounts/chatgpt/sign-in", account=first["client_id"]))[
        "address"
    ]
    async with httpx2.AsyncClient(follow_redirects=True) as browser:
        assert "different ChatGPT account" in (await browser.get(address)).text
    assert window.studio.chatgpt.status()["email"] == "other@example.com"


@pytest.mark.parametrize("trick", ["denied", "nonce", "state", "twice"])
async def test_a_bad_return_saves_nothing(
    window: Window, vendor: Vendor, forge_home: Path, trick: str
) -> None:
    address = (await window.post("/api/accounts/chatgpt/sign-in"))["address"]
    vendor.denies = trick == "denied"
    vendor.nonce_override = "other" if trick == "nonce" else None
    async with httpx2.AsyncClient() as browser:
        back = (await browser.get(address)).headers["location"]
        if trick == "state":
            back = back.replace("state=", "state=x")
        page = (await browser.get(back)).text
        if trick == "twice":
            assert "connected" in page
            assert "no longer valid" in (await browser.get(back)).text
            return
    assert "connected" not in page
    assert not (forge_home / "studio" / "chatgpt.json").exists()


async def test_tokens_are_renewed_once_and_kept(
    window: Window, vendor: Vendor, forge_home: Path
) -> None:
    vendor.token_life = 60  # ends soon, so it is renewed at once
    await window.sign_in_chatgpt()
    old = record(forge_home)
    vendor.token_life = 3600
    token = await window.studio.chatgpt.access_token()
    assert token == await window.studio.chatgpt.access_token()
    assert token != old["access_token"]
    assert record(forge_home)["refresh_token"] != old["refresh_token"]
    asked = [form for kind, form, _ in vendor.requests if kind == "token"]
    assert [form["grant_type"] for form in asked] == ["authorization_code", "refresh_token"]
    assert "scope" not in asked[1]


async def test_a_renewed_sign_in_survives_a_full_disk(
    window: Window, vendor: Vendor, monkeypatch: pytest.MonkeyPatch
) -> None:
    vendor.token_life = 60  # each one ends soon, and a refresh token works once
    await window.sign_in_chatgpt()

    def full(*_: Any) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("forge_studio.studio.accounts.chatgpt.write_private_json", full)
    first = await window.studio.chatgpt.access_token()
    assert await window.studio.chatgpt.access_token() != first


async def test_a_renewal_does_not_bring_the_account_before_back(
    window: Window, vendor: Vendor, monkeypatch: pytest.MonkeyPatch
) -> None:
    vendor.token_life = 60
    await window.sign_in_chatgpt()
    plan = window.studio.chatgpt
    post, asked, go = plan._post_token, asyncio.Event(), asyncio.Event()

    async def slow(http: httpx2.AsyncClient, form: dict[str, str]) -> dict[str, Any]:
        found = await post(http, form)
        if form["grant_type"] == "refresh_token":
            asked.set()
            await go.wait()
        return found

    monkeypatch.setattr(plan, "_post_token", slow)
    renewing = asyncio.create_task(plan.access_token())
    await asked.wait()
    vendor.subject, vendor.email = "user-2", "other@example.com"
    address = (await window.post("/api/accounts/chatgpt/sign-in", account="new"))["address"]
    async with httpx2.AsyncClient(follow_redirects=True) as browser:
        coming_back = asyncio.create_task(browser.get(address))
        await asyncio.sleep(0.5)
        go.set()
        assert "ChatGPT is connected" in (await coming_back).text
    await renewing
    assert plan.status()["email"] == "other@example.com"


async def test_an_ended_session_asks_for_a_new_sign_in(window: Window, vendor: Vendor) -> None:
    vendor.token_life = 60
    await window.sign_in_chatgpt()
    vendor.refresh_error = "refresh_token_expired"
    with pytest.raises(AccountError) as caught:
        await window.studio.chatgpt.access_token()
    assert caught.value.action == "connect"
    assert window.studio.chatgpt.status()["signed_in"] is False


async def test_a_sign_in_without_the_plan_is_said(window: Window, vendor: Vendor) -> None:
    vendor.scope = "openid profile email"
    await window.sign_in_chatgpt()
    accounts = (await window.get("/api/state"))["accounts"]["chatgpt"]
    assert accounts["account"]["signed_in"] is True
    assert accounts["ready"] is False


async def test_models_of_each_connection(window: Window) -> None:
    await window.sign_in_chatgpt()
    plan = await window.get("/api/accounts/chatgpt/models")
    assert plan == {"models": [{"id": "plan-a", "name": "Plan A"}]}
    await window.prefer(claude={"via": "key"}, chatgpt={"via": "key"})
    await window.send("PUT", "/api/accounts/claude/key", key="sk-ant-good")
    await window.send("PUT", "/api/accounts/chatgpt/key", key="sk-good")
    claude = await window.get("/api/accounts/claude/models")
    assert claude == {"models": [{"id": "claude-x", "name": "Claude X"}]}
    assert await window.get("/api/accounts/chatgpt/models") == {
        "models": [{"id": "gpt-9", "name": "gpt-9"}]
    }


async def test_keys_are_saved_and_forgotten(window: Window) -> None:
    async def key() -> object:
        return (await window.get("/api/state"))["accounts"]["claude"]["key"]["source"]

    assert await key() is None
    refused = await window.send("PUT", "/api/accounts/claude/key", key="two words")
    assert refused.status_code == 409
    await window.send("PUT", "/api/accounts/claude/key", key=" sk-ant-good\n")
    assert await key() == "keyring"
    await window.send("DELETE", "/api/accounts/claude/key")
    assert await key() is None


async def test_a_key_from_the_environment_is_not_ours_to_remove(
    window: Window, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-good")
    assert (await window.get("/api/state"))["accounts"]["chatgpt"]["key"]["source"] == "environment"
    answer = await window.send("DELETE", "/api/accounts/chatgpt/key")
    assert "OPENAI_API_KEY" in answer.json()["error"]["message"]


async def test_claude_code_status_follows_the_program(
    window: Window, program: ClaudeProgram
) -> None:
    async def look() -> dict[str, Any]:
        await window.post("/api/accounts/claude/check")
        status: dict[str, Any] = (await window.get("/api/state"))["accounts"]["claude"]
        return status

    program.sign_in(False)
    status = await look()
    assert (status["ready"], status["account"]["installed"]) == (False, True)
    assert status["account"]["sign_in_command"] == "claude auth login"
    program.sign_in()
    status = await look()
    assert (status["ready"], status["account"]["version"]) == (True, "2.1.354")
    program.path.unlink()
    status = await look()
    assert status["account"]["installed"] is False


@pytest.mark.skipif(sys.platform == "win32", reason="needs a script that runs by itself")
async def test_closing_the_app_ends_a_check_of_the_program(tmp_path: Path) -> None:
    program = tmp_path / "claude"
    program.write_text("#!/bin/sh\necho $$ > " + str(tmp_path / "pid") + "\nexec sleep 60\n")
    program.chmod(0o755)
    check = asyncio.create_task(ClaudeCode(program).check())
    for _ in range(500):
        if (tmp_path / "pid").exists() and (tmp_path / "pid").read_text().strip():
            break
        await asyncio.sleep(0.02)
    check.cancel()
    await asyncio.gather(check, return_exceptions=True)
    with pytest.raises(ProcessLookupError):
        os.kill(int((tmp_path / "pid").read_text()), 0)
