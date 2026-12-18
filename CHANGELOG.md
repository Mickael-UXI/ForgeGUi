# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning: [SemVer](https://semver.org/);
while the version is 0.x the tool contract may still change (breaking changes are listed here).

## [Unreleased]

### Added
- MCP server (official SDK `mcp>=2.3,<3`) over stdio and local streamable HTTP with optional bearer
  token, DNS-rebinding protection and a refusal to bind non-loopback addresses without opt-in.
- 18 tools: server info, Blender check, project management, asset registry, primitive creation
  (11 types), transform, delete (dry run + backup), scene/asset inspection, render preview,
  export (GLB, glTF, FBX, OBJ, STL, .blend) with re-import verification, job status/list/cancel.
- Headless Blender worker supervisor with two launchers (`blender` binary, `bpy` module), a
  loopback token-authenticated RPC channel, 13 fixed commands, crash recovery from autosave.
- SQLite persistence (WAL, forward-only migrations): projects, assets, exports, jobs, audit log.
- Security: path policy (traversal, symlink, UNC/device rejection, allowed roots), atomic writes,
  versioned file names, secret redaction, configurable limits.
- CLI: `serve`, `doctor`, `install-config` (timestamped backup), `export-config`, `version`.
- `scripts/smoke_test.py`, `scripts/gen_tool_docs.py`, generated `docs/tools/`.
- Documentation, ADRs, support matrix, roadmap, CI workflows (written, not executed at release time).

### Known limitations
- Verified on Linux with Blender 4.0.2 (binary) and `bpy` 5.3.1 only; macOS, Windows, Blender 4.2-4.5
  and official 5.x binaries are untested. See `docs/SUPPORT_MATRIX.md`.
- Procedural generation only; no AI providers yet.
