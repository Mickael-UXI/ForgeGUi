# Connecting an AI client

```bash
forge clients
```

```bash
forge connect claude-desktop
```

`forge connect` starts the server once to see that it answers, shows the exact difference, asks, makes
a backup and then writes. Run it again at any time: when nothing has to change, nothing is written.

A new connection shows the short `core` list of tools; `--profile game` or `--profile full` shows more, and the AI can
reach the hidden ones either way ([tool profiles](../tool-profiles.md)).

## Clients

| Client | Name to use | File it uses | `--project` | Format |
|---|---|---|---|---|
| Claude Desktop | `claude-desktop` | `claude_desktop_config.json` in `~/Library/Application Support/Claude` (macOS), `%APPDATA%\Claude` (Windows), `~/.config/Claude` (Linux) | - | verified |
| Claude Code | `claude-code` | `~/.claude.json`, changed through `claude mcp` | `.mcp.json` | verified |
| Gemini CLI | `gemini-cli` | `~/.gemini/settings.json` | `.gemini/settings.json` | verified |
| Codex CLI | `codex-cli` | `~/.codex/config.toml` | - | verified |
| VS Code | `vscode` | `mcp.json` in the user settings folder | `.vscode/mcp.json` | verified |
| Cursor | `cursor` | `~/.cursor/mcp.json` | `.cursor/mcp.json` | **UNVERIFIED** |
| Windsurf | `windsurf` | `~/.codeium/windsurf/mcp_config.json` | - | **UNVERIFIED** |
| Anything else | `generic` | prints JSON and TOML to paste | - | - |

`CLAUDE_CONFIG_DIR`, `GEMINI_CLI_HOME` and `CODEX_HOME` are respected. ChatGPT needs a public HTTPS address
and cannot be connected yet; see the [roadmap](../ROADMAP.md).

### How each format was checked

All checks ran on Linux on 2026-12-21, in empty home folders.

| Client | What was done | What was not |
|---|---|---|
| Claude Desktop | The vendor's documentation names the file; its macOS folder appears in the vendor's own program; VS Code 1.151.1 reads the file from the same three folders | The application itself was never started |
| Claude Code | Documentation read; version 2.1.354 added, updated and removed the entry and reported "Connected" | macOS, Windows |
| Gemini CLI | Documentation inside the official 0.74.1 package read; that version reported "Connected" for both scopes | macOS, Windows, a chat with a model |
| Codex CLI | Version 0.179.0 wrote the same format itself and reads our entry back | Starting the server from a Codex session |
| VS Code | Version 1.151.1 wrote the same format itself (`code --add-mcp`) and its built-in schema matches | Starting the server inside the editor |
| Cursor, Windsurf | VS Code contains a reader for these files with these paths | The vendors' own documentation or programs |

An unverified format needs `--allow-unverified`. The backup and `forge disconnect` work the same.

## What is guaranteed about your file

- Only the `forge-studio` entry is added, changed or removed. Comments, order, indentation, line ends and all
  other servers stay as they are. If that is not possible, the file is refused and left untouched.
- Extra fields you add to the entry (a timeout, a trust flag, more variables) survive an update.
  Claude Code's user file is the exception: its own program writes the entry and only knows the standard fields.
- The version from before is copied to `<name>.bak-<time>` with the same permissions. Backups are never deleted
  for you; they can contain other programs' secrets, just like the original.
- Values that look like secrets are hidden in the difference that is shown.
- The entry holds absolute paths and at most `FORGE_HOME`, `FORGE_BLENDER_PATH`, `FORGE_BPY_PYTHON` and
  `FORGE_LOG_LEVEL`. Secrets are never written.

## Undo

```bash
forge disconnect claude-desktop
```

```bash
forge connect claude-desktop --restore-backup
```

The first removes the entry. The second puts the newest backup back, which also undoes anything else that
changed in the file since; the difference is shown first.

## When it does not work

- `forge clients --verify` starts the command of every connected client and counts the tools. This proves the
  server side; it cannot see inside the client.
- After moving or recreating the Python environment, run `forge connect CLIENT` again: the entry holds the old
  path. `forge doctor` notices this.
- Gemini CLI and Claude Code only start servers in folders you have marked as trusted.
- By hand: `forge connect CLIENT --print` prints the entry to paste.

## Adding a client

Subclass `forge_studio.clients.base.FileClient` and register it from your own package:

```toml
[project.entry-points."forge_studio.clients"]
my-client = "my_package:MyClient"
```

A class needs `id`, `display_name`, `docs_url`, `evidence` and `config_path()`; `section` and `syntax` when they
differ from `mcpServers` in JSON. Set `docs_verified_on` only after reading the vendor's own documentation or
watching the vendor's program accept the entry. Built-in names cannot be replaced.
