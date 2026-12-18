# Connecting an MCP client

The server speaks MCP over **stdio** (default) or **streamable HTTP**. Only the official MCP Python
SDK client was available during development, so the steps for specific products below follow their
public documentation and are **not verified against the real applications**.

## Claude Desktop (stdio)

```bash
forge-studio-mcp install-config            # dry run: prints the resulting config
forge-studio-mcp install-config --write    # backs up the file, then merges
```

It adds one `mcpServers.forge-studio` entry and keeps everything else (other servers and unrelated
keys). A timestamped copy `claude_desktop_config.json.bak-YYYYmmddTHHMMSSZ` is written first; invalid
JSON in the existing file aborts without touching it. Restart Claude Desktop afterwards.

To do it by hand, print the snippet and paste it into the config:

```bash
forge-studio-mcp export-config
```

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
Only `FORGE_HOME`, `FORGE_BLENDER_PATH`, `FORGE_BPY_PYTHON` and `FORGE_LOG_LEVEL` are ever written
to that file (never secrets).

## Claude Code (stdio)

```bash
claude mcp add forge-studio -- /path/to/.venv/bin/python -m forge_studio serve
```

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
