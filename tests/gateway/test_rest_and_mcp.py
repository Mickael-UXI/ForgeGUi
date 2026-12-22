"""The two doors of the gateway do their work."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import httpx2
import pytest
from mcp.client import Client
from mcp.client.streamable_http import streamable_http_client
from openapi_spec_validator import validate

from forge_studio.errors import GatewayError, TunnelNotFound
from forge_studio.gateway.server import Exposure
from forge_studio.profiles import tools_in
from tests.conftest import LAUNCHERS
from tests.gateway.conftest import Gateway


async def test_the_official_client_works_through_the_gateway(gateway: Gateway) -> None:
    async with gateway() as gw, httpx2.AsyncClient(headers=gw.auth, trust_env=False) as http:
        transport = streamable_http_client(f"{gw.info.url}/mcp", http_client=http)
        async with Client(transport) as client:
            names = {t.name for t in (await client.list_tools()).tools}
            assert names == {t.name for t in tools_in("core")}
            info = await client.call_tool("forge_server_info", {})
            assert not info.is_error


async def test_tools_can_be_listed_described_and_run(gateway: Gateway) -> None:
    async with gateway() as gw:
        listed = (await gw.http.get("/v1/tools", headers=gw.auth)).json()
        assert listed["count"] == len(tools_in("core"))
        full = (await gw.http.get("/v1/tools?profile=full", headers=gw.auth)).json()
        assert full["count"] == len(tools_in("full"))
        one = await gw.http.get("/v1/tools/forge_create_project", headers=gw.auth)
        assert one.json()["name"] == "forge_create_project"
        ran = await gw.http.post("/v1/tools/forge_server_info/invoke", headers=gw.auth)
        assert ran.status_code == 200 and ran.json()["data"]["active_project"] is None


@pytest.mark.blender
async def test_a_tool_that_needs_blender_runs_and_its_result_stays(gateway: Gateway) -> None:
    if not LAUNCHERS:
        pytest.skip("no Blender launcher available (install Blender or `pip install .[bpy]`)")
    async with gateway() as gw:
        made = await gw.http.post(
            "/v1/tools/forge_create_project/invoke", json={"name": "Remote"}, headers=gw.auth
        )
        assert made.status_code == 200 and made.json()["ok"] is True
        after = await gw.http.post("/v1/tools/forge_server_info/invoke", headers=gw.auth)
        assert after.json()["data"]["active_project"] is not None


async def test_the_served_description_is_valid(gateway: Gateway) -> None:
    async with gateway() as gw:
        document = (await gw.http.get("/openapi.json", headers=gw.auth)).json()
        validate(document)
        assert document["servers"][0]["url"] == gw.info.url


@pytest.mark.parametrize(
    ("method", "path", "body", "status", "code"),
    [
        ("GET", "/v1/tools?profile=nope", None, 422, "VALIDATION_ERROR"),
        ("GET", "/v1/tools/nope", None, 404, "TOOL_NOT_FOUND"),
        ("POST", "/v1/tools/nope/invoke", b"{}", 404, "TOOL_NOT_FOUND"),
        ("POST", "/v1/tools/forge_create_project/invoke", b"{}", 422, "VALIDATION_ERROR"),
        ("POST", "/v1/tools/forge_server_info/invoke", b"[1]", 422, "VALIDATION_ERROR"),
        ("POST", "/v1/tools/forge_server_info/invoke", b"{", 422, "VALIDATION_ERROR"),
        ("POST", "/v1/tools/forge_server_info/invoke", b"[" * 99999, 422, "VALIDATION_ERROR"),
        ("POST", "/v1/tools/forge_server_info/invoke", b"\xff", 422, "VALIDATION_ERROR"),
        ("GET", "/v1/jobs/nope", None, 404, "JOB_NOT_FOUND"),
    ],
)  # fmt: skip
async def test_mistakes_get_a_useful_answer(
    gateway: Gateway, method: str, path: str, body: bytes | None, status: int, code: str
) -> None:
    async with gateway() as gw:
        headers = {**gw.auth, "Content-Type": "application/json"}
        answer = await gw.http.request(method, path, content=body, headers=headers)
        assert (answer.status_code, answer.json()["error"]["code"]) == (status, code)


async def test_arguments_must_be_json(gateway: Gateway) -> None:
    """A plain web form cannot send this content type, so it cannot reach a tool."""
    async with gateway() as gw:
        url = "/v1/tools/forge_server_info/invoke"
        answer = await gw.http.post(url, content=b"{}", headers=gw.auth)
        assert answer.status_code == 422


async def test_the_event_stream_ends_when_the_token_is_replaced(
    gateway: Gateway, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("forge_studio.gateway.rest.HEARTBEAT_S", 0.1)
    async with gateway() as gw, gw.http.stream("GET", "/v1/events", headers=gw.auth) as stream:
        assert stream.headers["content-type"].startswith("text/event-stream")
        chunks = stream.aiter_text()
        assert "connected" in await anext(chunks)
        gw.tokens.rotate("default")

        async def rest() -> None:
            async for _ in chunks:
                pass

        await asyncio.wait_for(rest(), 5)


# ---- tunnels, with stand-ins: no test may open a real one ------------------------------

stand_ins = pytest.mark.skipif(sys.platform == "win32", reason="the stand-ins are shell scripts")


def install(folder: Path, monkeypatch: pytest.MonkeyPatch, script: str) -> None:
    """Put a program called cloudflared on PATH, and nothing else that opens tunnels."""
    folder.mkdir()
    program = folder / "cloudflared"
    program.write_text(f"#!{sys.executable}\n{script}", encoding="utf-8")
    program.chmod(0o755)
    monkeypatch.setenv("PATH", str(folder))


TUNNEL = """
import json, os, pathlib, sys, time
here = pathlib.Path(__file__).parent
(here / "seen.json").write_text(json.dumps([sys.argv[1:], sorted(os.environ), os.getpid()]))
print("Your quick Tunnel has been created! Visit it at (it may take some time):", file=sys.stderr)
print("https://blue-sky.trycloudflare.com", file=sys.stderr, flush=True)
time.sleep(LIFE)
"""


@stand_ins
async def test_a_tunnel_opens_after_the_gateway_and_closes_with_it(
    gateway: Gateway, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    install(tmp_path / "bin", monkeypatch, TUNNEL.replace("LIFE", "600"))
    monkeypatch.setenv("FORGE_HTTP_TOKEN", "not-for-the-tunnel")
    async with gateway(Exposure(tunnel="cloudflared")) as gw:
        assert gw.info.public_url == "https://blue-sky.trycloudflare.com" and gw.info.exposed
        arguments, environment, pid = json.loads((tmp_path / "bin" / "seen.json").read_text())
        assert arguments[-1] == gw.info.url
        assert not [name for name in environment if name.startswith("FORGE_")]
        host = {"Host": "blue-sky.trycloudflare.com"}
        assert (await gw.http.get("/v1/tools", headers=host)).status_code == 401
        assert (await gw.http.get("/v1/tools", headers={**host, **gw.auth})).status_code == 200
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


@stand_ins
async def test_the_gateway_stops_when_its_tunnel_does(
    gateway: Gateway, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    install(tmp_path / "bin", monkeypatch, TUNNEL.replace("LIFE", "1"))
    async with gateway(Exposure(tunnel="cloudflared")) as gw:
        with pytest.raises(GatewayError, match="cloudflared stopped"):
            await asyncio.wait_for(asyncio.shield(gw.task), 15)


@stand_ins
async def test_a_tunnel_that_fails_says_why(
    gateway: Gateway, forge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    install(tmp_path / "bin", monkeypatch, "raise SystemExit('no network token=abcdef123456')")
    with pytest.raises(GatewayError, match="before it gave an address") as caught:
        async with gateway(Exposure(tunnel="cloudflared")):
            pass
    assert "no network" in str(caught.value.details)
    assert not (forge_home / "gateway" / "running.json").exists()


async def test_a_missing_tunnel_program_is_never_downloaded(
    gateway: Gateway, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(TunnelNotFound, match="not installed"):
        async with gateway(Exposure(tunnel="cloudflared")):
            pass
