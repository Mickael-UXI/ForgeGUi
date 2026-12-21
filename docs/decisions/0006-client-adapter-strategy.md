# ADR 0006: client adapters and what "supported" means

- Status: accepted (hub Phase 0, 2026-12-18)
- Deciders: project maintainers

## Context

Every AI client stores MCP configuration differently, in different formats and places, and vendors
change them often. The environment this was built in could read the official documentation of
only one vendor (see `hub-phase0-findings.md`).

## Decisions

1. **One adapter per client** in `forge_studio/clients/adapters/`, each a small class over a shared
   base (`ClientAdapter`). Third parties add adapters through the `forge_studio.clients` entry-point
   group; no core file changes.
2. **Every adapter follows the same lifecycle**: `detect` -> `plan` (a diff, no side effects) ->
   `apply` (merge, timestamped backup, atomic write) -> `verify` -> `remove`. `plan` and `apply`
   share one code path, so a dry run shows exactly what a real run writes.
3. **Merge, never clobber.** Only the `forge-studio` entry is added, changed or removed. Everything
   else in the file is kept as parsed. A file that does not parse is refused untouched.
4. **JSON with comments is not rewritten silently.** Where a client's file may be JSONC, the
   adapter refuses to rewrite a file whose comments it cannot preserve and prints the snippet to paste.
5. **`verify` is a real handshake**: it starts the exact command (and environment) written into the
   client's config and performs MCP `initialize` + `tools/list`, then reports the tool count. It
   proves the server side of the configuration; it does not prove that the client application reads it.
6. **Trust levels.** Each adapter declares `docs_verified_on` (a date) or `None`.
   - Verified: the format was read from the vendor's official documentation on that date and the
     URL is recorded in `docs/clients/<id>.md` and in the adapter source.
   - **Unverified**: implemented from general knowledge. `plan` works, but `apply` needs
     `--allow-unverified`, and every output is labelled. They are listed `Implemented-unverified`
     in the support matrix.
7. **Clients that cannot be configured by a file** (ChatGPT, anything that needs a public HTTPS URL)
   get a `manual` adapter: `detect` is "unknown", `apply` does nothing, and `instructions()` prints
   the steps. No API to configure them is claimed.
8. **Tool profiles** (`core`, `modeling`, `game`, `character`, `scene`, `full`) are passed to the
   server as `--profile` in the written command, so a client with a small tool budget sees a small list.

## Amendments (2026-12-21)

- **A vendor's own program counts as evidence.** The official packages of Gemini CLI, Codex CLI and VS Code are on
  registries this environment can reach, and Claude Code is installed in it. Each was run in an empty home to see
  what it writes and whether it accepts our entry. That is stronger than reading a page, so those four are verified.
  A third party's reader (VS Code reads Cursor's and Windsurf's files) is not enough.
- **Decision 4 is replaced.** Files are edited by position, so comments and layout are kept. The result is parsed and
  compared with the intended data; a mismatch is refused.
- **The handshake runs before writing**, so a server that cannot start is never connected.
- **Claude Code's user file is changed only through `claude mcp`**, because a running session rewrites that file.
- One page, `docs/clients/README.md`, replaces a page per client. Adapters live in `clients/builtin.py`.
- Decisions 7 (manual adapter for ChatGPT) and 8 (profiles) are built with the gateway in hub Phase 3.

## Consequences

- Promoting an adapter from unverified to verified is a documentation edit plus a date, once its
  vendor docs can be read.
- A client config written by an unverified adapter is still safe to undo: backups and `forge disconnect`
  work the same for every adapter.
