# ADR 0007: remote gateway authentication

- Status: accepted (hub Phase 0, 2026-12-18)
- Deciders: project maintainers

## Context

Some clients (ChatGPT's connectors are the usual example) can only reach an MCP server through an
HTTPS URL. Anyone who can call that URL can drive the user's Blender and write files inside the
allowed roots, so the gateway is the most security-sensitive part of the hub.

## Decisions

1. **Loopback by default.** `forge gateway start` binds `127.0.0.1`. Exposing it needs `--expose`
   *and* a token, and the command prints a loud warning. The existing bind policy
   (`mcp_adapter/http_security.py`) is reused, not rewritten.
2. **Bearer tokens**: 256 random bits (`secrets.token_urlsafe(32)`), shown once at creation, stored
   only as a SHA-256 digest with a label and creation time, compared in constant time. Tokens can be
   listed, rotated and revoked (`forge gateway rotate-token`, `list-clients`). Several tokens can
   exist so one client can be revoked without breaking the others.
3. **Rate limiting** is per token and per source address (token bucket), with request-size caps and
   a short lockout after repeated bad tokens, so a token cannot be guessed by brute force at network speed.
4. **Audit log**: one JSON line per remote call (time, token label, tool, outcome, duration). It never
   contains tokens, arguments' secrets or file contents. It is read-only through `forge_get_audit_log`.
5. **Origin and CORS**: browser origins are refused unless listed; DNS-rebinding protection from the
   SDK stays on.
6. **OAuth 2.1 / the MCP authorization flow is not built.** The SDK ships the building blocks, but
   which flow each hosted client needs could not be checked against current vendor and specification
   text in this environment, and an authorization server built from guesses would be worse than none.
   It is recorded as `Planned` in the roadmap, and the support matrix says that a client which
   *requires* OAuth cannot use the gateway today.
7. **Tunnels are helpers, never automatic.** `cloudflared`, `tailscale funnel` and `ngrok` wrappers
   are discovered on `PATH` (not bundled), started only by an explicit command, print a warning that
   a public URL plus a token gives full access within the allowed roots, and are stopped by
   `forge gateway stop`. Opening a public tunnel on someone's behalf needs their approval.

## Consequences

- A leaked token is the only way in, so tokens are short-lived by convention (rotate often) and
  revocable; `forge doctor` flags a gateway that is exposed.
- Clients that insist on OAuth are unsupported until decision 6 is revisited.
