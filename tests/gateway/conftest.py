"""A real gateway on a loopback port, started and stopped the way ``forge gateway`` does it."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx2
import pytest

from forge_studio.gateway.server import Exposure, serve
from forge_studio.gateway.state import RunInfo, RunState
from forge_studio.gateway.tokens import TokenStore
from tests.conftest import make_settings
from tests.protocol.test_transports import free_port


@dataclass
class Running:
    info: RunInfo
    token: str
    home: Path
    http: httpx2.AsyncClient  # sends no token by itself
    task: asyncio.Task[None]

    @property
    def auth(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    @property
    def tokens(self) -> TokenStore:
        return TokenStore(self.home)

    def audit(self) -> list[dict[str, Any]]:
        lines = (self.home / "gateway" / "audit.jsonl").read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines]


Gateway = Callable[..., AbstractAsyncContextManager[Running]]


@pytest.fixture
def gateway(forge_home: Path) -> Gateway:
    @asynccontextmanager
    async def start(exposure: Exposure | None = None, **options: Any) -> AsyncIterator[Running]:
        settings = make_settings(forge_home, gateway={"port": free_port(), **options})
        ready: asyncio.Future[tuple[RunInfo, str | None]] = asyncio.Future()
        task = asyncio.create_task(
            serve(settings, exposure or Exposure(), lambda *news: ready.set_result(news))
        )
        await asyncio.wait({task, ready}, return_when=asyncio.FIRST_COMPLETED)
        if not ready.done():
            await task  # raises what went wrong
        info, token = ready.result()
        async with httpx2.AsyncClient(base_url=info.url, trust_env=False, timeout=30) as http:
            try:
                yield Running(info, token or "", forge_home, http, task)
            finally:
                if not task.done():
                    await asyncio.to_thread(RunState(forge_home).request_stop, info)
                    await task

    return start
