"""What must never get through the gateway, tried against a real one."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import httpx2
import pytest

from forge_studio.catalog import NEEDS_CONFIRMATION, all_tools, risk_of
from forge_studio.errors import GatewayError
from forge_studio.gateway.guard import REFUSALS_PER_MINUTE
from forge_studio.gateway.server import Exposure
from tests.gateway.conftest import Gateway
from tests.protocol.test_transports import HEADERS, INIT

PATHS = [
    ("GET", "/openapi.json"),
    ("GET", "/v1/tools"),
    ("GET", "/v1/tools/forge_server_info"),
    ("POST", "/v1/tools/forge_server_info/invoke"),
    ("GET", "/v1/jobs/x"),
    ("GET", "/v1/events"),
    ("POST", "/mcp"),
    ("GET", "/mcp"),
    ("DELETE", "/mcp"),
    ("GET", "/no/such/page"),
]


async def test_nothing_but_the_health_check_works_without_a_token(gateway: Gateway) -> None:
    async with gateway() as gw:
        for method, path in PATHS:
            answer = await gw.http.request(method, path)
            assert answer.status_code == 401, (method, path)
            assert answer.headers["www-authenticate"].startswith("Bearer")
        health = await gw.http.get("/healthz")
        assert health.status_code == 200 and health.json() == {"ok": True}
        assert not [e for e in gw.audit() if e["event"] == "tool_call"]


async def test_other_kinds_of_credentials_are_refused(gateway: Gateway) -> None:
    async with gateway() as gw:
        for value in ("", "Bearer", f"Basic {gw.token}", gw.token, "Bearer wrong"):
            answer = await gw.http.get("/v1/tools", headers={"Authorization": value})
            assert answer.status_code == 401, value
        # Addresses end up in histories and logs, so a token in one does not count.
        assert (await gw.http.get(f"/v1/tools?token={gw.token}")).status_code == 401
        assert (await gw.http.get(f"/v1/tools?access_token={gw.token}")).status_code == 401


async def test_unknown_host_names_and_web_pages_are_refused(gateway: Gateway) -> None:
    async with gateway(allowed_origins=["https://good.example"]) as gw:
        for host in ("evil.example", "127.0.0.1", "127.0.0.1:1", "10.0.0.1:8766"):
            answer = await gw.http.get("/healthz", headers={"Host": host})
            assert answer.status_code == 421, host
        for origin in ("https://evil.example", "null", gw.info.url, "https://good.example.evil"):
            answer = await gw.http.get("/v1/tools", headers={**gw.auth, "Origin": origin})
            assert answer.status_code == 403, origin
        good = {**gw.auth, "Origin": "https://good.example"}
        answer = await gw.http.get("/v1/tools", headers=good)
        assert answer.status_code == 200
        assert not [name for name in answer.headers if name.startswith("access-control-")]


async def test_wrong_tokens_are_slowed_down_but_never_lock_out_the_right_one(
    gateway: Gateway,
) -> None:
    async with gateway() as gw:
        wrong = {"Authorization": "Bearer fgw_guess"}
        codes = []
        for number in range(REFUSALS_PER_MINUTE + 15):
            # A made-up address must not count as another caller.
            spoofed = {**wrong, "X-Forwarded-For": f"10.0.0.{number}"}
            codes.append((await gw.http.get("/v1/tools", headers=spoofed)).status_code)
        assert codes[0] == 401 and codes[-1] == 429
        assert (await gw.http.get("/v1/tools", headers=gw.auth)).status_code == 200
        refused = [e for e in gw.audit() if e["event"] == "refused"]
        assert len(refused) <= REFUSALS_PER_MINUTE + 1  # nobody can flood the log
        assert {e["address"] for e in refused} == {"127.0.0.1"}


async def test_one_busy_client_does_not_use_up_the_limit_of_another(gateway: Gateway) -> None:
    async with gateway(requests_per_minute=1, burst=3) as gw:
        other = {"Authorization": f"Bearer {gw.tokens.add('other')}"}
        codes = [(await gw.http.get("/v1/tools", headers=gw.auth)).status_code for _ in range(4)]
        assert codes == [200, 200, 200, 429]
        last = await gw.http.get("/v1/tools", headers=gw.auth)
        assert int(last.headers["retry-after"]) > 0
        assert (await gw.http.get("/v1/tools", headers=other)).status_code == 200


async def test_large_bodies_are_refused_on_every_path(gateway: Gateway) -> None:
    async with gateway(max_body_mb=1) as gw:
        big = b'{"x": "' + b"a" * 1_100_000 + b'"}'

        async def chunks() -> Any:  # without a Content-Length header
            for start in range(0, len(big), 65536):
                yield big[start : start + 65536]

        headers = {**gw.auth, **HEADERS}
        for path in ("/mcp", "/v1/tools/forge_server_info/invoke"):
            for body in (big, chunks()):
                answer = await gw.http.post(path, content=body, headers=headers)
                assert answer.status_code == 413, path


async def test_a_replaced_token_stops_working_at_once(gateway: Gateway) -> None:
    async with gateway() as gw:
        new = gw.tokens.rotate("default")
        assert (await gw.http.get("/v1/tools", headers=gw.auth)).status_code == 401
        fresh = {"Authorization": f"Bearer {new}"}
        assert (await gw.http.get("/v1/tools", headers=fresh)).status_code == 200


async def test_a_client_cannot_use_the_mcp_session_of_another(gateway: Gateway) -> None:
    async with gateway() as gw:
        mine = {**gw.auth, **HEADERS}
        opened = await gw.http.post("/mcp", json=INIT, headers=mine)
        session = {"Mcp-Session-Id": opened.headers["mcp-session-id"]}
        listing = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
        assert (
            await gw.http.post("/mcp", json=listing, headers={**mine, **session})
        ).status_code == 200
        other = {**HEADERS, "Authorization": f"Bearer {gw.tokens.add('other')}"}
        stolen = await gw.http.post("/mcp", json=listing, headers={**other, **session})
        assert stolen.status_code == 404


async def test_risky_tools_need_a_confirmation(gateway: Gateway) -> None:
    risky = [t.name for t in all_tools() if risk_of(t) in NEEDS_CONFIRMATION]
    assert risky
    async with gateway(burst=1000) as gw:  # this test is not about the rate limit
        for name in risky:
            for query in ("", "?confirm=false", "?confirm=1"):
                url = f"/v1/tools/{name}/invoke{query}"
                answer = await gw.http.post(url, json={}, headers=gw.auth)
                assert answer.status_code == 409, name
                assert answer.json()["error"]["code"] == "CONFIRMATION_REQUIRED"
        confirmed = await gw.http.post(
            f"/v1/tools/{risky[0]}/invoke?confirm=true", json={"nope": 1}, headers=gw.auth
        )
        assert confirmed.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_the_audit_log_says_who_did_what_and_holds_no_secrets(gateway: Gateway) -> None:
    async with gateway() as gw:
        secret = "sk-verysecretvalue1234567890"
        await gw.http.post(
            "/v1/tools/forge_search_tools/invoke", json={"query": secret}, headers=gw.auth
        )
        call = {
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {"name": "forge_server_info", "arguments": {}},
        }  # fmt: skip
        mcp = {**HEADERS, "Authorization": f"Bearer {gw.tokens.add('robot')}"}
        opened = await gw.http.post("/mcp", json=INIT, headers=mcp)
        mcp["Mcp-Session-Id"] = opened.headers["mcp-session-id"]
        assert (await gw.http.post("/mcp", json=call, headers=mcp)).status_code == 200
        calls = [e for e in gw.audit() if e["event"] == "tool_call"]
        assert [(e["client"], e["tool"], e["outcome"]) for e in calls] == [
            ("default", "forge_search_tools", "ok"),
            ("robot", "forge_server_info", "ok"),
        ]
        text = json.dumps(gw.audit())
        assert secret not in text and gw.token not in text


async def test_a_caller_cannot_choose_the_name_in_the_audit_log(gateway: Gateway) -> None:
    async with gateway() as gw:
        headers = {**gw.auth, "forge.client": "somebody", "X-Forge-Client": "somebody"}
        await gw.http.post("/v1/tools/forge_server_info/invoke", json={}, headers=headers)
        assert gw.audit()[-1]["client"] == "default"


async def test_a_public_address_is_answered_only_when_it_was_given(gateway: Gateway) -> None:
    async with gateway(Exposure(public_url="https://forge.example.com")) as gw:
        assert gw.info.exposed
        for host in ("forge.example.com", "Forge.Example.com:443"):
            assert (await gw.http.get("/healthz", headers={"Host": host})).status_code == 200
        wrong = await gw.http.get("/healthz", headers={"Host": "forge.example.com:8443"})
        assert wrong.status_code == 421
        document = (await gw.http.get("/openapi.json", headers=gw.auth)).json()
        assert document["servers"][0]["url"] == "https://forge.example.com"


async def test_only_one_gateway_runs_for_a_home(gateway: Gateway, forge_home: Path) -> None:
    async with gateway() as first:
        with pytest.raises(GatewayError, match="already running"):
            async with gateway():
                pass
        assert (await first.http.get("/healthz")).status_code == 200


async def test_a_port_in_use_is_a_clear_error(gateway: Gateway) -> None:
    server = await asyncio.start_server(lambda r, w: None, "127.0.0.1", 0)
    try:
        port = server.sockets[0].getsockname()[1]
        with pytest.raises(GatewayError, match="Cannot listen"):
            async with gateway(port=port):
                pass
    finally:
        server.close()


async def test_stopping_closes_the_door_and_forgets_nothing(gateway: Gateway) -> None:
    async with gateway() as gw:
        url = gw.info.url
    with pytest.raises(httpx2.ConnectError):
        async with httpx2.AsyncClient(trust_env=False) as http:
            await http.get(f"{url}/healthz")
    assert not (gw.home / "gateway" / "running.json").exists()
    assert gw.audit()[-1]["event"] == "stopped"
    async with gateway() as again:
        assert again.token == ""  # the first token still works, so none is made
        assert (await again.http.get("/v1/tools", headers=gw.auth)).status_code == 200
