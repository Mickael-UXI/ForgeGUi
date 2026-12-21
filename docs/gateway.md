# The remote gateway

Most AI clients start Forge themselves ([forge connect](clients/README.md)); they do not need this.
The gateway is for clients that can only use a **URL**: it serves MCP over HTTP and a REST door, both
behind a token.

```bash
forge gateway start
```

It listens on `http://127.0.0.1:8766`, prints the addresses and, the first time, a token. The token is
shown **once**; only its SHA-256 digest is stored. Stop it with Ctrl-C or `forge gateway stop`.

| Address | What it is |
|---|---|
| `/mcp` | MCP (Streamable HTTP). Answers are plain JSON, so clients see no progress messages |
| `/v1/tools` | list of tools; `?profile=full` for all of them |
| `/v1/tools/{name}` | one tool with its argument schema |
| `/v1/tools/{name}/invoke` | `POST` the arguments as JSON to run it |
| `/v1/jobs/{id}` | state of a background job |
| `/v1/events` | server-sent events: one `job` event whenever a job changes |
| `/openapi.json` | the OpenAPI 3.1 description of all this |
| `/healthz` | `{"ok": true}`; the only address that needs no token |

```bash
curl -H "Authorization: Bearer $FORGE_GATEWAY_TOKEN" http://127.0.0.1:8766/v1/tools
```

Over REST, tools marked `destructive`, `network` or `costly` answer 409 until the request has
`?confirm=true`. Over MCP the client sees the same mark and asks the user itself.

## Clients and tokens

| Command | What it does |
|---|---|
| `forge gateway list-clients` | who has access, and their last call |
| `forge gateway add-client NAME` | a separate token, so one client can be removed without the others |
| `forge gateway rotate-token NAME` | a new token; the old one stops working at once |
| `forge gateway remove-client NAME` | no more access, at once |
| `forge gateway status` | is it running, where, and can other machines reach it |

## Clients that must log in (OAuth)

Some hosted clients accept no fixed token, only an OAuth login. `--oauth` adds that. It needs an `https`
address (a tunnel or `--public-url`), or this machine for a test:

```bash
forge gateway start --expose --oauth --public-url https://forge.example.com
```

1. Give the client the address that ends in `/mcp`. It finds everything else itself and registers.
2. Your browser opens Forge's own page. It names the client and the site you go back to.
3. Type the **login code** from the terminal and choose Allow. A code works once, for ten minutes;
   `forge gateway login-code` makes a new one. Nobody gets in without it.

- A login may only send you back to `chatgpt.com` or this computer. Add other sites to
  `gateway.oauth_redirect_hosts`.
- Access lasts one hour and renews itself for up to 30 days without use. OAuth tokens open `/mcp` only, not `/v1`.
- They belong to one address. With a new address (cloudflared's quick tunnels get one at every start) the
  client has to be connected again; a fixed name avoids that.
- `forge gateway list-clients` shows logins as `oauth`; `forge gateway remove-client NAME` ends one at once.

Supported: OAuth 2.1 authorization code with PKCE (S256), dynamic client registration, rotating refresh
tokens, revocation, resource indicators and the `iss` parameter. Not supported: client ID metadata documents,
because the gateway would have to fetch addresses that strangers choose.

## Reaching it from other machines

> **Anyone who has the address and a token can run Forge's tools**: change and delete your projects, and
> read and write files in the folders Forge may use. There is no narrower permission; a tool profile
> only decides which tools are *listed*.

Nothing is reachable from outside until you ask for it with `--expose` and confirm. There are three ways:

```bash
forge gateway start --expose --tunnel cloudflared
```

`--tunnel` takes `cloudflared`, `tailscale` (Funnel) or `ngrok`. Forge finds the program on your PATH; it
never downloads one or touches your account there. The tunnel closes when the gateway stops, and the
gateway stops when the tunnel does. The company behind the tunnel handles the encryption, so it can
technically see the traffic. *These helpers follow the source code of cloudflared and Tailscale, and
pyngrok's for ngrok. They were tested with stand-ins; no real tunnel has been opened yet (UNVERIFIED).*

```bash
forge gateway start --expose --public-url https://forge.example.com
```

Use `--public-url` when your own reverse proxy does TLS and forwards to `127.0.0.1:8766`. It must keep the
`Host` header, forward the whole host name without a path prefix, and not buffer `/v1/events`.

```bash
forge gateway start --expose --host 0.0.0.0
```

`--host` listens on your network **without encryption**: anyone on that network can read the token. Prefer
one of the other two.

## What protects it

- Every request needs a token, on loopback too (with `--oauth`, the login pages do not). Tokens in the address are ignored.
- The `Host` header must be one of the gateway's own names (protects against DNS rebinding), and requests
  with an unknown `Origin` are refused. There are no CORS headers, so no web page can read an answer.
- 120 requests a minute for each client, 40 at once; larger bodies than 4 MB are refused. Refused requests
  have their own limit, and wrong tokens never lock out a right one.
- An MCP session belongs to the client that opened it.
- `FORGE_HOME/gateway/audit.jsonl` has one line for every tool call (client, tool, outcome, duration) and every
  refused request. It never contains arguments, results or tokens. Four files of 5 MB are kept.
- `forge doctor` warns while a gateway can be reached from outside.

`X-Forwarded-For` is not believed, so behind a tunnel or proxy the address in the audit log is `127.0.0.1`.

Settings are in the `[gateway]` table of the [configuration](configuration.md).
