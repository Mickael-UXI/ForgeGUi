# Connecting an MCP client

The server speaks MCP over **stdio** (default) or **streamable HTTP**.

For Claude Desktop, Claude Code, Gemini CLI, Codex CLI, VS Code and others use `forge connect`; what was checked
for each of them is in [clients/README.md](clients/README.md).

```bash
forge connect claude-desktop --dry-run
```

`forge-studio-mcp install-config` (Claude Desktop only) and `export-config` still work, but rewrite the file with
standard formatting; `forge connect` keeps yours.

## By hand

```json
{
  "mcpServers": {
    "forge-studio": {
      "command": "/path/to/.venv/bin/python",
      "args": ["-m", "forge_studio", "serve"],
      "env": { "FORGE_BLENDER_PATH": "/opt/blender/blender" }
    }
  }
}
```

Always use the **absolute path of the virtualenv's Python** so the right environment is used.
`forge connect generic` prints this with your real paths, also as TOML and for HTTP.

## Local HTTP

```bash
export FORGE_HTTP_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
forge-studio-mcp serve --transport http --port 8765
# endpoint: http://127.0.0.1:8765/mcp   header: Authorization: Bearer <token>
```

- Binds to `127.0.0.1` by default; the token is optional on loopback but recommended.
- A request without the right token gets `401`; a request with a foreign `Host` header is rejected
  (DNS-rebinding protection).
- Binding to anything other than loopback requires `http.allow_remote = true` **and** a token;
  `0.0.0.0` is refused otherwise. Exposing the server beyond your machine is your responsibility:
  put TLS and real authentication in front of it.

## Checking that it works

1. `forge-studio-mcp doctor` (all `[ OK ]`; a WARN for OpenGL on a headless box is normal).
2. `python scripts/smoke_test.py` drives the server exactly like a client would.
3. In the client, ask it to call `forge_server_info`, then `forge_check_blender`.

Logs are JSON lines on **stderr** and in `$FORGE_HOME/logs/forge-studio.log`; stdout carries only
protocol messages.
