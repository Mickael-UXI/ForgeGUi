# ADR 0007: remote gateway authentication

- Status: accepted (hub Phase 0, 2026-12-18); decisions 3 and 6 revised in hub Phase 3 (2026-12-21)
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
   a separate, lower limit for refused requests. *Revised:* there is no lockout. Behind a tunnel
   all callers share one address, so a lockout would let a stranger shut out the owner, and 256 random bits
   cannot be guessed anyway.
4. **Audit log**: one JSON line per remote call (time, token label, tool, outcome, duration). It never
   contains tokens, arguments' secrets or file contents. It is read-only through `forge_get_audit_log`.
5. **Origin and CORS**: browser origins are refused unless listed; DNS-rebinding protection from the
   SDK stays on.
6. **OAuth 2.1 is built, but off unless `--oauth` is given** (*revised*, see below). The first version of
   this decision was: *not built.* The SDK ships the building blocks, but
   which flow each hosted client needs could not be checked against current vendor and specification
   text in this environment, and an authorization server built from guesses would be worse than none.
   It is recorded as `Planned` in the roadmap, and the support matrix says that a client which
   *requires* OAuth cannot use the gateway today.
7. **Tunnels are helpers, never automatic.** `cloudflared`, `tailscale funnel` and `ngrok` wrappers
   are discovered on `PATH` (not bundled), started only by an explicit command, print a warning that
   a public URL plus a token gives full access within the allowed roots, and are stopped by
   `forge gateway stop`. Opening a public tunnel on someone's behalf needs their approval.

## Revision: OAuth (2026-12-21)

ChatGPT's custom connectors accept OAuth or no login at all, but no fixed token, according to OpenAI's
documentation. Without OAuth the hub's main remote client could only connect with no protection, which is
out of the question.

- **The MCP SDK does the protocol** (request parsing, PKCE, client authentication). Ours are the owner's
  approval, token storage and limits. Two SDK behaviours are replaced: error redirects get the `iss`
  parameter, and public clients can revoke.
- **The owner proves who they are with a one-time code from the terminal**, not with a password or the
  gateway's token: there is nothing to reuse, leak into a browser's password store or phish later.
- **Open registration, worthless until approved.** Unapproved registrations live in memory, 100 at most.
- **Redirects only to listed hosts** (`chatgpt.com`) or loopback, so an approval cannot be sent elsewhere.
- **Tokens** are random, stored as digests, last an hour, and are bound to one address and to `/mcp`.
  Refresh tokens rotate; using a replaced one ends the access.
- **No client ID metadata documents**: they need outgoing requests to addresses that strangers choose, and
  the core makes no outgoing requests. Clients fall back to dynamic registration.

## Consequences

- A leaked token is the only way in, so tokens are short-lived by convention (rotate often) and
  revocable; `forge doctor` flags a gateway that is exposed.
- A client that only knows client ID metadata documents cannot connect.
