"""Logging in with OAuth: the whole way once with the official client, then every wrong turn."""

from __future__ import annotations

import base64
import hashlib
import re
import time
from html import unescape
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from mcp.client import Client
from mcp.client.auth import AuthorizationCodeResult, OAuthClientProvider, TokenStorage
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.auth import OAuthClientInformationFull, OAuthClientMetadata, OAuthToken
from pydantic import AnyUrl

from forge_studio.errors import ValidationFailed
from forge_studio.gateway.grants import GrantStore, LoginCodes
from forge_studio.gateway.oauth import MAX_WRONG_CODES
from forge_studio.gateway.server import Exposure
from tests.gateway.conftest import Gateway, Running
from tests.protocol.test_transports import HEADERS, INIT

CHATGPT = "https://chatgpt.com/connector/oauth/abc123"
LOCAL = "http://127.0.0.1:9/callback"
VERIFIER = "v" * 64
CHALLENGE = (
    base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).decode().rstrip("=")
)
OAUTH = Exposure(oauth=True)


async def register(gw: Running, redirect: str = CHATGPT, **more: Any) -> dict[str, Any]:
    body = {
        "client_name": "ChatGPT",
        "redirect_uris": [redirect],
        "token_endpoint_auth_method": "none",
        **more,
    }
    answer = await gw.http.post("/register", json=body)
    assert answer.status_code == 201, answer.text
    return dict(answer.json())


async def open_login(gw: Running, client_id: str, redirect: str = CHATGPT, **more: str) -> str:
    """The address of the login page."""
    query = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect,
        "code_challenge": CHALLENGE,
        "code_challenge_method": "S256",
        "state": "st4te",
        "resource": f"{gw.info.url}/mcp",
        **more,
    }
    answer = await gw.http.get("/authorize", params=query)
    assert answer.status_code == 302, answer.text
    return answer.headers["location"]


async def answer_login(gw: Running, page: str, code: str, answer: str = "allow") -> httpx2.Response:
    request = parse_qs(urlsplit(page).query)["request"][0]
    form = {"request": request, "code": code, "answer": answer}
    # What a browser sends with a form on the gateway's own page.
    return await gw.http.post("/login", data=form, headers={"Origin": gw.info.url})


def back(answer: httpx2.Response) -> dict[str, str]:
    assert answer.status_code in (302, 303), answer.text
    return {k: v[0] for k, v in parse_qs(urlsplit(answer.headers["location"]).query).items()}


async def exchange(gw: Running, client_id: str, code: str, **more: str) -> httpx2.Response:
    form = {
        "grant_type": "authorization_code", "client_id": client_id, "code": code,
        "redirect_uri": CHATGPT, "code_verifier": VERIFIER, **more,
    }  # fmt: skip
    return await gw.http.post("/token", data=form)


async def refresh(gw: Running, client_id: str, token: str) -> httpx2.Response:
    form = {"grant_type": "refresh_token", "client_id": client_id, "refresh_token": token}
    return await gw.http.post("/token", data=form)


async def log_in(gw: Running) -> tuple[str, dict[str, Any]]:
    client_id = (await register(gw))["client_id"]
    page = await open_login(gw, client_id)
    answer = back(await answer_login(gw, page, LoginCodes(gw.home).create()))
    tokens = await exchange(gw, client_id, answer["code"])
    assert tokens.status_code == 200, tokens.text
    return client_id, tokens.json()


async def initialize(gw: Running, token: str) -> int:
    headers = {**HEADERS, "Authorization": f"Bearer {token}"}
    return (await gw.http.post("/mcp", json=INIT, headers=headers)).status_code


# ---- the way it should go ----------------------------------------------------------------


class Memory(TokenStorage):
    tokens: OAuthToken | None = None
    client: OAuthClientInformationFull | None = None

    async def get_tokens(self) -> OAuthToken | None:
        return self.tokens

    async def set_tokens(self, tokens: OAuthToken) -> None:
        self.tokens = tokens

    async def get_client_info(self) -> OAuthClientInformationFull | None:
        return self.client

    async def set_client_info(self, client_info: OAuthClientInformationFull) -> None:
        self.client = client_info


async def test_the_official_client_finds_its_way_and_logs_in(gateway: Gateway) -> None:
    """Discovery, registration, PKCE, login page, tokens, tools: nothing is prepared by hand."""
    async with gateway(OAUTH) as gw:
        assert gw.token == ""  # nobody asked for a fixed token
        answers: list[dict[str, str]] = []

        async def browser(url: str) -> None:
            page = (await gw.http.get(url)).headers["location"]
            shown = unescape((await gw.http.get(page)).text)
            assert "Test client" in shown and "http://127.0.0.1:9" in shown
            answers.append(back(await answer_login(gw, page, gw.login_code.lower())))

        async def callback() -> AuthorizationCodeResult:
            answer = answers[-1]
            return AuthorizationCodeResult(
                code=answer["code"], state=answer["state"], iss=answer["iss"]
            )

        provider = OAuthClientProvider(
            server_url=f"{gw.info.url}/mcp",
            client_metadata=OAuthClientMetadata(
                client_name="Test client", redirect_uris=[AnyUrl(LOCAL)]
            ),
            storage=Memory(),
            redirect_handler=browser,
            callback_handler=callback,
        )
        async with httpx2.AsyncClient(auth=provider, trust_env=False) as http:
            transport = streamable_http_client(f"{gw.info.url}/mcp", http_client=http)
            async with Client(transport) as client:
                assert not (await client.call_tool("forge_server_info", {})).is_error
        (grant,) = GrantStore(gw.home).all()
        assert grant.label.startswith("oauth-local-")
        calls = [e["client"] for e in gw.audit() if e["event"] == "tool_call"]
        assert calls == [grant.label]


async def test_the_documents_agree_with_each_other(gateway: Gateway) -> None:
    async with gateway(Exposure(public_url="https://forge.example.com", oauth=True)) as gw:
        host = {"Host": "forge.example.com"}
        denied = await gw.http.post("/mcp", headers=host)
        assert denied.status_code == 401
        found = re.search(r'resource_metadata="https://forge\.example\.com([^"]+)"',
                          denied.headers["www-authenticate"])  # fmt: skip
        assert found is not None
        resource = (await gw.http.get(found[1], headers=host)).json()
        root = await gw.http.get("/.well-known/oauth-protected-resource", headers=host)
        assert root.json() == resource
        assert resource["resource"] == "https://forge.example.com/mcp"
        server = await gw.http.get("/.well-known/oauth-authorization-server", headers=host)
        document = server.json()
        assert resource["authorization_servers"] == [document["issuer"]]
        assert document["code_challenge_methods_supported"] == ["S256"]
        assert document["authorization_response_iss_parameter_supported"] is True
        assert "none" in document["token_endpoint_auth_methods_supported"]
        for name in ("authorization", "token", "registration", "revocation"):
            assert document[f"{name}_endpoint"].startswith("https://forge.example.com/")


async def test_the_answer_carries_state_and_issuer_even_for_errors(gateway: Gateway) -> None:
    async with gateway(OAUTH) as gw:
        document = (await gw.http.get("/.well-known/oauth-authorization-server")).json()
        client_id = (await register(gw))["client_id"]
        cancelled = await answer_login(gw, await open_login(gw, client_id), "", "cancel")
        wrong_place = await open_login(gw, client_id, resource="https://other.example/mcp")
        bad_scope = await open_login(gw, client_id, scope="everything")
        answers = [
            back(cancelled),
            *(
                {k: v[0] for k, v in parse_qs(urlsplit(u).query).items()}
                for u in (wrong_place, bad_scope)
            ),
        ]
        assert [a["error"] for a in answers] == ["access_denied", "invalid_target", "invalid_scope"]
        for answer in answers:
            assert answer["state"] == "st4te" and answer["iss"] == document["issuer"]
        assert not GrantStore(gw.home).all()


# ---- wrong turns ------------------------------------------------------------------------


async def test_without_the_option_there_is_no_oauth_at_all(gateway: Gateway) -> None:
    async with gateway() as gw:
        for path in ("/authorize", "/login", "/.well-known/oauth-authorization-server"):
            assert (await gw.http.get(path)).status_code == 401
        assert (await gw.http.post("/register", json={})).status_code == 401


async def test_oauth_needs_https(gateway: Gateway) -> None:
    for exposure in (Exposure("0.0.0.0", oauth=True), Exposure(public_url="http://a", oauth=True)):
        with pytest.raises(ValidationFailed, match="https"):
            async with gateway(exposure):
                pass


async def test_logins_can_only_go_back_to_listed_places(gateway: Gateway) -> None:
    async with gateway(OAUTH) as gw:
        for bad in (
            "https://evil.example/cb",
            "https://chatgpt.com.evil.example/cb",
            "https://evil.chatgpt.com/cb",
            "https://chatgpt.com@evil.example/cb",
            "https://user:pw@chatgpt.com/cb",
            "https://chatgpt.com:8443/cb",
            "http://chatgpt.com/cb",
            "chatgpt.com:/cb",
            "javascript:alert(1)",
        ):
            answer = await gw.http.post("/register", json={"redirect_uris": [bad]})
            assert answer.status_code == 400, bad
        client_id = (await register(gw))["client_id"]
        other = {"response_type": "code", "client_id": client_id, "code_challenge": CHALLENGE,
                 "redirect_uri": "https://chatgpt.com/connector/oauth/other"}  # fmt: skip
        answer = await gw.http.get("/authorize", params=other)
        assert answer.status_code == 400  # shown here, not sent to the unknown address


async def test_the_login_code_works_once_and_not_forever(
    gateway: Gateway, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with gateway(OAUTH) as gw:
        client_id = (await register(gw))["client_id"]
        first = await answer_login(gw, await open_login(gw, client_id), gw.login_code)
        assert "code" in back(first)
        again = await answer_login(gw, await open_login(gw, client_id), gw.login_code)
        assert again.status_code == 403
        code = LoginCodes(gw.home).create()
        now = time.time()
        monkeypatch.setattr("forge_studio.gateway.grants.clock", lambda: now + 601)
        assert LoginCodes(gw.home).use(code) is False


async def test_login_codes_cannot_be_guessed(gateway: Gateway) -> None:
    async with gateway(OAUTH) as gw:
        client_id = (await register(gw))["client_id"]
        page = await open_login(gw, client_id)
        codes = [(await answer_login(gw, page, "AAAA-AAAA-AAAA")).status_code for _ in range(6)]
        assert codes == [403] * (MAX_WRONG_CODES - 1) + [400, 400]
        for _ in range(3):
            page = await open_login(gw, client_id)
            for _ in range(MAX_WRONG_CODES - 1):
                await answer_login(gw, page, "BBBB-BBBB-BBBB")
        page = await open_login(gw, client_id)
        limited = await answer_login(gw, page, gw.login_code)  # even the right one must wait now
        assert limited.status_code == 403 and "Wait a minute" in limited.text
        refused = [e for e in gw.audit() if e["event"] == "login_refused"]
        assert refused and gw.login_code not in str(gw.audit())


async def test_the_login_page_cannot_be_abused(gateway: Gateway) -> None:
    async with gateway(OAUTH) as gw:
        name = '<script>alert(1)</script>"\u202e'
        client_id = (await register(gw, client_name=name))["client_id"]
        page = await open_login(gw, client_id)
        shown = await gw.http.get(page)
        assert "<script" not in shown.text and "\u202e" not in shown.text
        policy = shown.headers["content-security-policy"]
        assert "default-src 'none'" in policy and "frame-ancestors 'none'" in policy
        assert "form-action 'self' https://chatgpt.com;" in policy
        assert shown.headers["x-frame-options"] == "DENY"
        request = parse_qs(urlsplit(page).query)["request"][0]
        form = {"request": request, "code": gw.login_code, "answer": "allow"}
        for origin in ("https://evil.example", "null"):
            foreign = await gw.http.post("/login", data=form, headers={"Origin": origin})
            assert foreign.status_code == 403
        assert LoginCodes(gw.home).use(gw.login_code)  # it was not even tried


async def test_codes_are_bound_to_client_verifier_and_address(gateway: Gateway) -> None:
    async with gateway(OAUTH) as gw:
        client_id = (await register(gw))["client_id"]
        other_id = (await register(gw))["client_id"]
        page = await open_login(gw, client_id)
        code = back(await answer_login(gw, page, gw.login_code))["code"]
        for answer in (
            await exchange(gw, other_id, code),
            await exchange(gw, client_id, code, code_verifier="w" * 64),
            await exchange(gw, client_id, code, redirect_uri=LOCAL),
            await exchange(gw, client_id, "nonsense"),
        ):
            assert answer.status_code == 400
        assert (await exchange(gw, client_id, code)).status_code == 200


async def test_a_code_used_twice_takes_the_access_back(gateway: Gateway) -> None:
    async with gateway(OAUTH) as gw:
        client_id = (await register(gw))["client_id"]
        page = await open_login(gw, client_id)
        code = back(await answer_login(gw, page, gw.login_code))["code"]
        token = (await exchange(gw, client_id, code)).json()["access_token"]
        assert await initialize(gw, token) == 200
        assert (await exchange(gw, client_id, code)).status_code == 400
        assert await initialize(gw, token) == 401


async def test_tokens_open_only_the_mcp_address(gateway: Gateway) -> None:
    async with gateway(OAUTH) as gw:
        _, tokens = await log_in(gw)
        assert await initialize(gw, tokens["access_token"]) == 200
        assert await initialize(gw, tokens["refresh_token"]) == 401
        header = {"Authorization": f"Bearer {tokens['access_token']}"}
        assert (await gw.http.get("/v1/tools", headers=header)).status_code == 401
        assert (await gw.http.get("/openapi.json", headers=header)).status_code == 401


async def test_tokens_end(gateway: Gateway, monkeypatch: pytest.MonkeyPatch) -> None:
    async with gateway(OAUTH) as gw:
        client_id, tokens = await log_in(gw)
        now = time.time()
        clock = "forge_studio.gateway.grants.clock"
        monkeypatch.setattr(clock, lambda: now + tokens["expires_in"] + 1)
        assert await initialize(gw, tokens["access_token"]) == 401
        renewed = await refresh(gw, client_id, tokens["refresh_token"])
        assert await initialize(gw, renewed.json()["access_token"]) == 200
        monkeypatch.setattr(clock, lambda: now + 40 * 24 * 3600)
        late = await refresh(gw, client_id, renewed.json()["refresh_token"])
        assert late.status_code == 400


async def test_a_stolen_refresh_token_ends_the_access(
    gateway: Gateway, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with gateway(OAUTH) as gw:
        client_id, tokens = await log_in(gw)
        renewed = await refresh(gw, client_id, tokens["refresh_token"])
        assert renewed.status_code == 200
        now = time.time()
        monkeypatch.setattr("forge_studio.gateway.grants.clock", lambda: now + 61)
        assert (await refresh(gw, client_id, tokens["refresh_token"])).status_code == 400
        newest = renewed.json()
        assert await initialize(gw, newest["access_token"]) == 401
        assert (await refresh(gw, client_id, newest["refresh_token"])).status_code in (400, 401)
        assert not GrantStore(gw.home).all()


async def test_a_client_that_lost_the_answer_may_refresh_again(gateway: Gateway) -> None:
    async with gateway(OAUTH) as gw:
        client_id, tokens = await log_in(gw)
        for _ in range(2):
            renewed = await refresh(gw, client_id, tokens["refresh_token"])
            assert await initialize(gw, renewed.json()["access_token"]) == 200


async def test_the_owner_and_the_client_can_end_it(gateway: Gateway) -> None:
    async with gateway(OAUTH) as gw:
        _, tokens = await log_in(gw)
        (grant,) = GrantStore(gw.home).all()
        assert GrantStore(gw.home).remove(grant.label)  # forge gateway remove-client
        assert await initialize(gw, tokens["access_token"]) == 401
        client_id, tokens = await log_in(gw)
        stranger = {"client_id": (await register(gw))["client_id"], "token": tokens["access_token"]}
        assert (await gw.http.post("/revoke", data=stranger)).status_code == 200
        assert await initialize(gw, tokens["access_token"]) == 200  # not theirs to end
        form = {"client_id": client_id, "token": tokens["refresh_token"]}
        assert (await gw.http.post("/revoke", data=form)).status_code == 200
        assert await initialize(gw, tokens["access_token"]) == 401


async def test_nothing_readable_is_stored_and_a_new_address_needs_a_new_login(
    gateway: Gateway,
) -> None:
    async with gateway(OAUTH) as gw:
        client_id, tokens = await log_in(gw)
        stored = (gw.home / "gateway" / "oauth.json").read_text(encoding="utf-8")
        for secret in (tokens["access_token"], tokens["refresh_token"]):
            assert secret not in stored and secret not in str(gw.audit())
        port = int(gw.info.url.rsplit(":", 1)[1])
    async with gateway(OAUTH, port=port) as gw:  # a restart is no reason to log in again
        assert await initialize(gw, tokens["access_token"]) == 200
    async with gateway(OAUTH) as gw:
        assert await initialize(gw, tokens["access_token"]) == 401
        assert (await refresh(gw, client_id, tokens["refresh_token"])).status_code == 400


async def test_registrations_cannot_fill_the_memory_or_the_disk(gateway: Gateway) -> None:
    async with gateway(OAUTH, burst=1000) as gw:
        first = (await register(gw))["client_id"]
        for _ in range(100):
            await register(gw)
        forgotten = await gw.http.get("/authorize", params={
            "response_type": "code", "client_id": first, "code_challenge": CHALLENGE,
        })  # fmt: skip
        assert forgotten.status_code == 400
        assert not (gw.home / "gateway" / "oauth.json").exists()
        big = await gw.http.post("/login", content=b"x" * 100_000)
        assert big.status_code == 413
