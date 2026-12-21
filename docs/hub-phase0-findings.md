# Hub extension: Phase 0 findings (2026-12-18)

Scope: the "multi-AI hub" extension (a `forge` CLI, client adapters, a remote gateway, a skill pack
and executables). This page records what the build environment can and cannot do, so every later
claim in `SUPPORT_MATRIX.md` can be read against it.

## Environment

| Item | Finding |
|---|---|
| OS | Linux container only. **No Windows and no macOS machine**, so nothing for those platforms can be run here |
| Python | venv on CPython 3.13.18 (`bpy` 5.3.1 installed); scratch venvs for 3.11 and 3.12 |
| Tools present | `uv`, `git`, `gh`, `node` 22, `gcc`, `ffmpeg`, `dpkg-deb`, Blender 4.0.2 at `/usr/bin/blender` |
| Tools absent | PyInstaller, Nuitka, Inno Setup, WiX, NSIS, `appimagetool`, FUSE, `cloudflared`, `tailscale`, `ngrok`, `gitleaks`, `pip-audit` |
| Terminal | not a TTY, `TERM=linux`, no `COLORTERM`: only the non-interactive paths of the CLI can be exercised for real. Interactive behaviour is tested through Textual's pilot and Typer's `CliRunner` |
| Repository | `main`, Phase 2 complete (52 tools, 44 QC rules, 1078 tests collected on 3.13) |
| MCP SDK | `mcp` 2.3.0 is installed and pinned `>=2.3,<3`. Its `mcp.server.auth` package offers `TokenVerifier`, an OAuth authorization-server provider interface and route helpers |
| GitHub | `gh api repos/...` works for this repository only; `gh auth status` reports the token as invalid even though API calls succeed (the agent proxy injects credentials) |

> Update, 2026-12-21: the vendors' own programs turned out to be available from allowed package registries, so Gemini
> CLI, Codex CLI, VS Code and Claude Code were checked by running them. See ADR 0006 and `docs/clients/README.md`.

## Network and what it means for "verify against official docs"

The agent proxy allows package registries, GitHub and a short list of hosts. Probing the vendor
documentation hosts gave:

| Host | Result |
|---|---|
| `code.claude.com` (and its `docs.claude.com` redirect) | reachable |
| `pypi.org` | reachable |
| `agentskills.io`, `ai.google.dev`, `geminicli.com`, `code.visualstudio.com`, `cursor.com` | refused by the proxy (HTTP 403) |
| `modelcontextprotocol.io`, `platform.openai.com`, `docs.anthropic.com` | no response (status 000) |

Consequence, applied everywhere below: **only Claude Code's MCP and skills documentation could be
read from the official source** during this work (retrieved 2026-12-18 from
`https://code.claude.com/docs/en/mcp.md`, `.../skills.md` and `.../desktop.md`). Every other client
(Claude Desktop's config *directory*, Gemini CLI, Cursor, VS Code, ChatGPT, Windsurf, Zed, ...) is
implemented from general knowledge of its documented format, flagged `UNVERIFIED` in the support
matrix and in the adapter's own output, and refuses to write without `--allow-unverified`. If you
allow those hosts for the session, the adapters can be re-checked and promoted (see
`docs/clients/README.md`).

### Facts taken from the official Claude Code docs (retrieved 2026-12-18)

- `claude mcp add --transport http <name> <url>`; stdio is `claude mcp add [options] <name> -- <command> [args...]`
  (`--` separates Claude's flags from the server command).
- Scopes are selected with `--scope` (`local`, `project`, `user`); a project-scoped server lives in
  `.mcp.json` at the project root under `mcpServers`.
- `claude mcp list`, `claude mcp get <name>` and `claude mcp remove <name>` exist; a project-scoped
  `.mcp.json` server shows "Pending approval" until the user trusts the workspace.
- `.mcp.json` entries accept `type` (`http` with `streamable-http` as an alias) and `${VAR}` / `${VAR:-default}` expansion.
- Desktop reads MCP servers from a file named `claude_desktop_config.json`. The documentation read
  here names the file but not its per-OS directory, so the directory stays `UNVERIFIED`.
- Agent Skills frontmatter fields shared across Claude surfaces are `name`, `description`,
  `license`, `compatibility` (at most 500 characters), `metadata` and `allowed-tools`; the listing
  truncates `description` plus `when_to_use` at 1,536 characters. Claude Code ignores unknown
  frontmatter fields without reporting them, while other surfaces reject unexpected keys.

## Executables: what can be built and tested here

- PyInstaller can be installed from PyPI and a **Linux** executable can be built and smoke-tested here.
- Windows, macOS, AppImage, Inno Setup / WiX, signing and notarization steps can only be written as
  scripts and CI jobs. They cannot run in this environment, so they are `Implemented-unverified`
  until a GitHub Actions run proves them.
- Pushing a tag, creating a release, or opening a public tunnel needs explicit approval in the
  conversation and is not done by this work.

## Blocked or limited items

| Item | Status | Why |
|---|---|---|
| Verifying Gemini CLI / Cursor / VS Code / ChatGPT / Windsurf / Zed formats against current vendor docs | blocked | vendor hosts are not reachable from this environment |
| OAuth 2.1 for remote connectors | not built (see ADR 0007) | the current requirements of each client could not be read |
| Windows / macOS executables, installers, signing | CI only, unrun | no such machine here |
| Real GitHub Actions run | blocked | would need a tag or workflow dispatch, which needs your approval |
| Real ChatGPT / Gemini / Cursor handshake | blocked | those products are not available here; the `verify` step does a real MCP handshake against the exact command the client would run, which is the part that can be tested |

ADR numbering continues the repository's own sequence: the hub spec's "0001, 0002, 0003" are ADRs
0005, 0006 and 0007 here.
