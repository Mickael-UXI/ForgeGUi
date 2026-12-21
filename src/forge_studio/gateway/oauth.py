"""OAuth for clients that cannot be given a fixed token (ChatGPT is one).

The protocol work (parsing, PKCE, client authentication) is the MCP SDK's. This module decides who
may register, asks the owner, and hands out tokens:

- Anybody may register a client, because the clients do that themselves. A registration is worth
  nothing until the owner types a login code from their own terminal, and it is forgotten if they
  never do.
- A client can only send the owner back to an address on the list, or to this computer.
- Tokens are for ``/mcp`` of this address only. A different address means a new login.
"""

from __future__ import annotations

import re
import secrets
import time
from collections import OrderedDict
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from mcp.server.auth.handlers.authorize import AuthorizationHandler
from mcp.server.auth.handlers.metadata import MetadataHandler
from mcp.server.auth.middleware.client_auth import AuthenticationError, ClientAuthenticator
from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    AuthorizeError,
    OAuthAuthorizationServerProvider,
    RefreshToken,
    RegistrationError,
    TokenError,
    construct_redirect_uri,
)
from mcp.server.auth.routes import (
    AUTHORIZATION_PATH,
    REVOCATION_PATH,
    build_metadata,
    build_resource_metadata_url,
    create_auth_routes,
    create_protected_resource_routes,
)
from mcp.server.auth.settings import ClientRegistrationOptions, RevocationOptions
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from pydantic import AnyHttpUrl, AnyUrl
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse, Response
from starlette.routing import Route

from forge_studio.errors import ValidationFailed
from forge_studio.gateway.audit import AuditLog
from forge_studio.gateway.grants import ACCESS_TTL_S, Grant, GrantStore, LoginCodes
from forge_studio.gateway.login_page import login_page, notice_page
from forge_studio.gateway.ratelimit import RateLimiter
from forge_studio.gateway.tokens import OAUTH_PREFIX, digest_of
from forge_studio.mcp_adapter.http_security import RequestBodyLimitMiddleware, is_loopback
from forge_studio.projects.store import now_iso

SCOPE = "forge"
LOGIN_PATH = "/login"
METADATA_PATH = "/.well-known/oauth-authorization-server"
RESOURCE_PATH = "/.well-known/oauth-protected-resource"
WAIT_FOR_OWNER_S = 600
CODE_TTL_S = 60
MAX_BODY_BYTES = 64 * 1024
MAX_WAITING = 100  # registrations and logins that nobody has approved yet
MAX_WRONG_CODES = 5  # for one login
WRONG_CODES_PER_MINUTE = 10  # for all of them


@dataclass
class _Login:
    client: OAuthClientInformationFull
    params: AuthorizationParams
    ends: float
    wrong: int = 0


@dataclass
class _Code:
    code: AuthorizationCode
    client: OAuthClientInformationFull
    label: str = ""  # set once it was exchanged
    used: bool = field(default=False)


def check_issuer(base_url: str) -> None:
    parts = urlsplit(base_url)
    if parts.scheme != "https" and not is_loopback(parts.hostname or ""):
        raise ValidationFailed(
            "OAuth needs an https address.",
            hint="Use --tunnel, or --public-url with the https address of your proxy.",
        )


class OAuthDoor(OAuthAuthorizationServerProvider[AuthorizationCode, RefreshToken, AccessToken]):
    """The authorization server of one gateway address, as an ASGI application of its own."""

    def __init__(
        self,
        base_url: str,
        grants: GrantStore,
        codes: LoginCodes,
        audit: AuditLog,
        redirect_hosts: Iterable[str],
    ) -> None:
        check_issuer(base_url)
        self.origin = base_url
        self.resource = f"{base_url}/mcp"
        self._grants = grants
        self._login_codes = codes
        self._audit = audit
        self._redirect_hosts = {host.lower() for host in redirect_hosts}
        self._registered: OrderedDict[str, OAuthClientInformationFull] = OrderedDict()
        self._logins: OrderedDict[str, _Login] = OrderedDict()
        self._codes: OrderedDict[str, _Code] = OrderedDict()
        self._wrong = RateLimiter(WRONG_CODES_PER_MINUTE, WRONG_CODES_PER_MINUTE)
        routes = self._routes()
        self.paths = frozenset(route.path for route in routes)
        self.app = RequestBodyLimitMiddleware(Starlette(routes=routes), MAX_BODY_BYTES)
        self.challenge = (
            f'Bearer realm="forge-gateway", scope="{SCOPE}", '
            f'resource_metadata="{build_resource_metadata_url(AnyHttpUrl(self.resource))}"'
        )

    def _routes(self) -> list[Route]:
        issuer = AnyHttpUrl(self.origin)
        registration = ClientRegistrationOptions(
            enabled=True, valid_scopes=[SCOPE], default_scopes=[SCOPE]
        )
        revocation = RevocationOptions(enabled=True)
        metadata = build_metadata(issuer, None, registration, revocation)
        metadata.token_endpoint_auth_methods_supported = [
            "none", "client_secret_post", "client_secret_basic",
        ]  # fmt: skip
        metadata.authorization_response_iss_parameter_supported = True
        # The issuer that goes into redirects must be the very text clients read here.
        self.issuer = str(metadata.model_dump(mode="json")["issuer"])
        self._authorize_handler = AuthorizationHandler(self)

        ours = {METADATA_PATH, AUTHORIZATION_PATH, REVOCATION_PATH}
        sdk = create_auth_routes(
            self, issuer, client_registration_options=registration, revocation_options=revocation
        )
        resource = create_protected_resource_routes(
            AnyHttpUrl(self.resource), [issuer], [SCOPE], "Forge"
        )
        return [
            *(route for route in sdk if route.path not in ours),
            *resource,
            # Some clients only look at the address without the path of the endpoint.
            Route(RESOURCE_PATH, resource[0].endpoint, methods=["GET"]),
            Route(METADATA_PATH, MetadataHandler(metadata).handle, methods=["GET"]),
            Route(AUTHORIZATION_PATH, self._authorize, methods=["GET"]),
            Route(REVOCATION_PATH, self._revoke, methods=["POST"]),
            Route(LOGIN_PATH, self._show_login, methods=["GET"]),
            Route(LOGIN_PATH, self._answer_login, methods=["POST"]),
        ]

    def verify(self, token: str) -> str | None:
        """The client's name when this token is good for this address."""
        grant = self._grants.with_access(token)
        return grant.label if grant is not None and grant.resource == self.resource else None

    # ---- registration ------------------------------------------------------------------

    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        waiting = self._registered.get(client_id)
        if waiting is not None:
            return waiting
        grant = self._grants.of_client(client_id)
        return grant.client if grant is not None else None

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:
        for uri in client_info.redirect_uris or []:
            if not self._may_redirect_to(uri):
                raise RegistrationError(
                    "invalid_redirect_uri", "This gateway does not send logins to that address."
                )
        _remember(self._registered, client_info.client_id, client_info)

    def _may_redirect_to(self, uri: AnyUrl) -> bool:
        parts = urlsplit(str(uri))
        host = (parts.hostname or "").lower()
        if parts.username or parts.password or parts.fragment:
            return False
        if is_loopback(host):
            return parts.scheme in ("http", "https")
        return (
            parts.scheme == "https" and parts.port in (None, 443) and host in self._redirect_hosts
        )

    # ---- asking the owner --------------------------------------------------------------

    async def _authorize(self, request: Request) -> Response:
        """The SDK checks the request; errors it sends back to the client get our ``iss`` too."""
        response = await self._authorize_handler.handle(request)
        target = response.headers.get("location")
        if target is not None and not target.startswith(f"{LOGIN_PATH}?"):
            response.headers["location"] = construct_redirect_uri(target, iss=self.issuer)
        return response

    async def authorize(
        self, client: OAuthClientInformationFull, params: AuthorizationParams
    ) -> str:
        if params.resource is not None and params.resource.rstrip("/") not in (
            self.resource,
            self.origin,
        ):
            raise AuthorizeError("invalid_target", "This server only gives access to itself.")
        request_id = secrets.token_urlsafe(24)
        ends = time.time() + WAIT_FOR_OWNER_S
        _remember(self._logins, request_id, _Login(client, params, ends))
        return f"{LOGIN_PATH}?request={request_id}"

    def _login(self, request_id: str) -> _Login | None:
        login = self._logins.get(request_id)
        return login if login is not None and login.ends > time.time() else None

    async def _show_login(self, request: Request) -> Response:
        request_id = request.query_params.get("request", "")
        login = self._login(request_id)
        return self._page(request_id, login) if login else _gone()

    async def _answer_login(self, request: Request) -> Response:
        form = await request.form()
        request_id = str(form.get("request", ""))
        login = self._login(request_id)
        if login is None:
            return _gone()
        if form.get("answer") == "cancel":
            del self._logins[request_id]
            self._audit.write("login_cancelled", client=_name(login.client))
            return self._send_back(login, error="access_denied")
        if form.get("answer") != "allow":
            return _gone()
        if self._wrong.wait("all"):
            return self._page(request_id, login, "Too many wrong codes. Wait a minute.")
        if not self._login_codes.use(str(form.get("code", ""))):
            self._wrong.take("all")
            login.wrong += 1
            self._audit.write("login_refused", client=_name(login.client))
            if login.wrong >= MAX_WRONG_CODES:
                del self._logins[request_id]
                return _gone()
            return self._page(request_id, login, "That code is wrong, used or too old.")
        del self._logins[request_id]
        return self._send_back(login, code=self._new_code(login))

    def _page(self, request_id: str, login: _Login, error: str = "") -> Response:
        back = urlsplit(str(login.params.redirect_uri))
        return login_page(
            request_id=request_id,
            client_name=_name(login.client),
            goes_back_to=f"{back.scheme}://{back.netloc}",
            error=error,
        )

    def _send_back(self, login: _Login, **answer: str) -> Response:
        params = login.params
        target = construct_redirect_uri(
            str(params.redirect_uri), **answer, state=params.state, iss=self.issuer
        )
        return RedirectResponse(target, 303, {"Cache-Control": "no-store"})

    def _new_code(self, login: _Login) -> str:
        code, params = secrets.token_urlsafe(32), login.params
        entry = AuthorizationCode(
            code=code,
            scopes=params.scopes or [SCOPE],
            expires_at=time.time() + CODE_TTL_S,
            client_id=login.client.client_id,
            code_challenge=params.code_challenge,
            redirect_uri=params.redirect_uri,
            redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,
            resource=self.resource,
        )
        _remember(self._codes, digest_of(code), _Code(entry, login.client))
        return code

    # ---- tokens ------------------------------------------------------------------------

    async def load_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: str
    ) -> AuthorizationCode | None:
        entry = self._codes.get(digest_of(authorization_code))
        if entry is None or entry.code.client_id != client.client_id:
            return None
        if entry.used:  # somebody else has seen it: take back what it gave
            self._grants.remove(entry.label)
            self._audit.write("login_code_reused", client=entry.label)
            return None
        return entry.code

    async def exchange_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: AuthorizationCode
    ) -> OAuthToken:
        entry = self._codes[digest_of(authorization_code.code)]
        if entry.used:  # two requests at the same time
            raise TokenError("invalid_grant", "authorization code does not exist")
        entry.used = True
        before = self._grants.of_client(client.client_id)
        grant = Grant(
            label=before.label if before else _label_for(authorization_code.redirect_uri),
            client=client,
            resource=self.resource,
            created_at=now_iso(),
        )
        entry.label = grant.label
        tokens = self._tokens(grant, first=True)
        self._registered.pop(client.client_id, None)  # from now on the grant remembers it
        self._audit.write("login_allowed", client=grant.label, name=_name(client))
        return tokens

    async def load_refresh_token(
        self, client: OAuthClientInformationFull, refresh_token: str
    ) -> RefreshToken | None:
        grant = self._grants.with_refresh(client.client_id, refresh_token)
        if grant is None or grant.resource != self.resource:
            return None
        return RefreshToken(token=refresh_token, client_id=client.client_id, scopes=[SCOPE])

    async def exchange_refresh_token(
        self, client: OAuthClientInformationFull, refresh_token: RefreshToken, scopes: list[str]
    ) -> OAuthToken:
        grant = self._grants.with_refresh(client.client_id, refresh_token.token)
        if grant is None:
            raise TokenError("invalid_grant", "refresh token does not exist")
        return self._tokens(grant)

    def _tokens(self, grant: Grant, *, first: bool = False) -> OAuthToken:
        access, refresh = self._grants.issue(grant, first=first)
        may_refresh = "refresh_token" in grant.client.grant_types
        return OAuthToken(
            access_token=access,
            expires_in=ACCESS_TTL_S,
            scope=SCOPE,
            refresh_token=refresh if may_refresh else None,
        )

    async def load_access_token(self, token: str) -> AccessToken | None:
        grant = self._grants.with_access(token)
        if grant is None or grant.resource != self.resource:
            return None
        return AccessToken(
            token=token, client_id=grant.client.client_id, scopes=[SCOPE], resource=grant.resource
        )

    async def _revoke(self, request: Request) -> Response:
        """RFC 7009. The SDK's own handler refuses every client that has no secret."""
        try:
            client = await ClientAuthenticator(self).authenticate_request(request)
        except AuthenticationError as exc:
            error = {"error": "invalid_client", "error_description": exc.message}
            return JSONResponse(error, 401, {"Cache-Control": "no-store"})
        text = str((await request.form()).get("token", ""))
        for token in (
            await self.load_access_token(text),
            await self.load_refresh_token(client, text),
        ):
            if token is not None and token.client_id == client.client_id:
                await self.revoke_token(token)
        return Response(headers={"Cache-Control": "no-store"})  # also for tokens nobody knows

    async def revoke_token(self, token: AccessToken | RefreshToken) -> None:
        """Either token ends the whole grant."""
        grant = self._grants.of_client(token.client_id)
        if grant is not None and self._grants.remove(grant.label):
            self._audit.write("login_ended", client=grant.label)


def _remember(store: OrderedDict[str, Any], key: str, value: Any) -> None:
    store[key] = value
    while len(store) > MAX_WAITING:
        store.popitem(last=False)


def _name(client: OAuthClientInformationFull) -> str:
    """What the client calls itself. Anything could be in there, so only plain characters stay."""
    return re.sub(r"[^\w .,()'-]", "?", client.client_name or "a client without a name")[:60]


def _label_for(redirect: AnyUrl) -> str:
    host = urlsplit(str(redirect)).hostname or ""
    place = "local" if is_loopback(host) else re.sub(r"[^a-z0-9.-]", "", host.lower())[:28]
    return f"{OAUTH_PREFIX}{place}-{secrets.token_hex(2)}"


def _gone() -> Response:
    text = "This login has ended or is not valid. Start again from the AI client."
    return notice_page("This login is over", text, 400)
