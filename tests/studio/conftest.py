from __future__ import annotations

import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Any

import httpx2
import pytest

from forge_studio.studio import support
from forge_studio.studio.accounts.reach import ANTHROPIC_VARIABLE, PROXY_VARIABLES
from forge_studio.studio.preferences import Preferences
from forge_studio.studio.providers import PROVIDERS
from forge_studio.studio.server import RunningStudio
from tests.conftest import LAUNCHERS, make_settings
from tests.protocol.test_transports import free_port
from tests.studio.roblox_standin import CLIENT, Roblox, roblox_running
from tests.studio.standins import ClaudeProgram, Vendor, vendor_running


@pytest.fixture
def vendor() -> Iterator[Vendor]:
    with vendor_running(free_port()) as running:
        yield running


@pytest.fixture
def roblox(monkeypatch: pytest.MonkeyPatch) -> Iterator[Roblox]:
    monkeypatch.setattr("forge_studio.roblox.open_cloud.WAITS_S", (0, 0, 0, 0))
    with roblox_running(free_port()) as running:
        yield running


@pytest.fixture
def program(tmp_path: Path) -> ClaudeProgram:
    return ClaudeProgram(tmp_path / "program")


@pytest.fixture(autouse=True)
def no_real_accounts(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Never touch the developer's keys, password store or vendor settings."""
    keys = [p.variable for p in PROVIDERS.values() if p.variable]
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_BASE_URL",
                 "ROBLOX_API_KEY", *keys):  # fmt: skip
        monkeypatch.delenv(name, raising=False)
    for name in (*PROXY_VARIABLES, "NO_PROXY", ANTHROPIC_VARIABLE):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.lower(), raising=False)
    monkeypatch.setattr("forge_studio.studio.cloud.BUILT_IN", tmp_path / "online.json")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude-settings"))
    monkeypatch.setattr("forge_studio.studio.vault.obsidian_file", lambda: tmp_path / "none.json")
    kept: dict[tuple[str, str], str] = {}
    monkeypatch.setattr("keyring.get_password", lambda s, n: kept.get((s, n)))
    monkeypatch.setattr("keyring.set_password", lambda s, n, v: kept.__setitem__((s, n), v))
    monkeypatch.setattr("keyring.delete_password", lambda s, n: kept.pop((s, n)))


class Window:
    """What the page does, without a page."""

    def __init__(self, running: RunningStudio, http: httpx2.AsyncClient, opened: list[str]) -> None:
        self.running = running
        self.studio = running.studio
        self.http = http
        self.opened = opened

    async def get(self, path: str) -> Any:
        return (await self.http.get(path)).json()

    async def send(self, method: str, path: str, /, **body: Any) -> httpx2.Response:
        return await self.http.request(method, path, json=body)

    async def post(self, path: str, /, **body: Any) -> Any:
        answer = await self.send("POST", path, **body)
        assert answer.status_code == 200, answer.text
        return answer.json()

    async def prefer(self, **changes: Any) -> None:
        value = self.studio.preferences.value.model_dump()
        for name, change in changes.items():
            value[name] = {**value[name], **change} if isinstance(change, dict) else change
        self.studio.choose(Preferences.model_validate(value))

    async def settled(self) -> None:
        """The app looks at the accounts by itself when it starts. Wait for that before you change
        what it can find."""
        await self.studio._checking[0]

    async def sign_in_chatgpt(self) -> None:
        await self.post("/api/accounts/chatgpt/sign-in")
        async with httpx2.AsyncClient(follow_redirects=True) as browser:
            answer = await browser.get(self.opened[-1])
        assert "ChatGPT is connected" in answer.text, answer.text

    async def talk(self, text: str, to: str, conversation: str | None = None) -> dict[str, Any]:
        """Send a message and wait for the run to end."""
        if conversation is None:
            conversation = (await self.post("/api/conversations"))["id"]
        await self.post(f"/api/conversations/{conversation}/messages", text=text, to=to)
        run = self.studio.runs.current
        if run is not None and run.task is not None:
            await run.task
        found: dict[str, Any] = await self.get(f"/api/conversations/{conversation}")
        return found


@pytest.fixture
async def window(
    forge_home: Path,
    vendor: Vendor,
    roblox: Roblox,
    program: ClaudeProgram,
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncIterator[Window]:
    monkeypatch.setattr(support, "LATEST", f"{vendor.url}/releases/latest")
    monkeypatch.setenv(ANTHROPIC_VARIABLE, vendor.url)  # never knock at the real one
    opened: list[str] = []
    settings = make_settings(
        forge_home, LAUNCHERS[0] if LAUNCHERS else "auto",
        studio={"claude_path": program.path, "max_steps": 6, "roblox_client": CLIENT},
    )  # fmt: skip
    async with RunningStudio(
        settings, openai=vendor.endpoints, anthropic_url=f"{vendor.url}/anthropic",
        open_browser=lambda url: opened.append(url) or True, roblox_url=roblox.url,
        bridge_ports=(free_port(),),
    ) as running:  # fmt: skip
        base = running.address.split("/?")[0]
        async with httpx2.AsyncClient(
            base_url=base, headers={"Origin": base}, follow_redirects=True, timeout=30
        ) as http:
            await http.get(running.address)
            found = Window(running, http, opened)
            await found.prefer(toured=True)
            yield found


async def shot(page: Any, name: str) -> None:
    """Pictures to look at, only when somebody asks for them."""
    if folder := os.environ.get("FORGE_TEST_SHOTS"):
        await page.screenshot(path=f"{folder}/{name}.png")


@pytest.fixture
def let_in(window: Window, monkeypatch: pytest.MonkeyPatch) -> Window:
    """What an administrator does for somebody."""
    monkeypatch.setattr(type(window.studio.cloud), "infinity", True)
    return window


@pytest.fixture
async def chain(let_in: Window, vendor: Vendor) -> Window:
    """The own server first, then the plan of ChatGPT, then Claude Code."""
    address = f"{vendor.url}/chat/v1"
    await let_in.studio.claude_code.check()  # the start asks it too, but waits for nobody
    await let_in.sign_in_chatgpt()
    await let_in.prefer(
        providers={"own": {"address": address, "model": "big"}},
        infinity={"order": ["own", "chatgpt", "claude"], "use": {}},
    )
    return let_in
