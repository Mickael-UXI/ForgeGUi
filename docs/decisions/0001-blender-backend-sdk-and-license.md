# ADR 0001: Blender backend strategy, MCP SDK pin, license and repository layout

- Status: accepted (Phase 0, 2026-12-18)
- Deciders: project maintainers

## Context

Forge Studio MCP must let Claude create, inspect, render and export 3D assets through MCP tools
that really run Blender. The development environment this was built in is a headless Linux
container: no GPU, no display, Blender from the distribution package (4.0.2), `bpy` from PyPI
(5.3.1), Python 3.11/3.12/3.13 available, outbound network limited to package registries and GitHub
(blender.org is not reachable, so official Blender builds could not be downloaded).

## Decision 1: a separate headless Blender worker process, two launchers

The MCP server (plain Python, no `bpy` import) supervises **one worker process** that runs Blender
and executes a fixed set of registered commands (13 today) over a local RPC channel.

Two launchers produce the same worker:

| Launcher | Command | Used when |
|---|---|---|
| `blender_binary` | `blender --background --factory-startup --disable-autoexec -noaudio --python-exit-code 3 --python forge_worker.py` | a Blender executable is found (config, `FORGE_BLENDER_PATH`, PATH, standard install locations) |
| `bpy_module` | `<python with bpy> forge_worker.py` | `pip install "forge-studio-mcp[bpy]"` or `FORGE_BPY_PYTHON` |

`blender.mode = auto | binary | bpy` (`FORGE_BLENDER_MODE`) forces one of them and never falls back.

Why a separate process, not `import bpy` in the server:

- A Blender crash (it happens with bad meshes and some importers) must not take the MCP session
  down. The supervisor restarts the worker and restores the scene from the autosave (ADR 0002).
- Cancelling a long render means killing the process; that is impossible in-process.
- `bpy` is not thread-safe and holds global state. One worker serialises access explicitly.
- The worker's Python is Blender's, not ours. `blender_runtime/` therefore never imports
  `forge_studio` and avoids syntax newer than Python 3.10.

Rejected alternatives:

- **`bpy` imported into the server process**: simplest, but loses crash isolation and cancellation.
- **A Blender GUI add-on with a socket** (the approach of several community Blender MCPs): needs a
  running GUI session and a human-owned scene; unusable in CI/Docker and unsafe to share.
- **Spawning `blender --python-expr` per call**: 1 s start-up per tool call and no live scene.

## Decision 2: the worker connects back to the server

The server listens on `127.0.0.1:<ephemeral>`, starts the worker with a one-time random token in
its environment, and the worker connects back and sends `rpc.hello` with that token. A wrong token
closes the connection. Reason: stdio of a Blender process is polluted by Blender's own banner and
Python warnings, which makes a stdin/stdout protocol fragile; a socket is clean and portable.
Details: ADR 0002.

## Decision 3: MCP SDK pin

`mcp>=2.3,<3`. The 2.x SDK renamed `FastMCP` to `mcp.server.mcpserver.MCPServer` and changed the
client/test API; this was checked against the installed mcp 2.3.0 package. All SDK
imports live in `forge_studio/mcp_adapter/`; tools are plain async functions plus metadata
(`forge_studio/tools/registry.py`). A future SDK change touches one package.

Known SDK behaviour we document instead of hiding: arguments that violate a tool's input schema
are rejected by the SDK **before** our code runs and come back as a plain SDK error text with
`isError: true`, not as our envelope. Domain errors always use the envelope.

## Decision 4: license

> Replaced by [ADR 0010](0010-closed-source.md) on 2026-12-24.

MIT. Permissive, compatible with Blender (GPL) because we talk to it only through its public
Python API in a separate process and ship none of its code. No code, asset or branding from any
proprietary product is copied; "ForgeGUI-style tooling" is only the product category.

## Decision 5: repository layout

The spec suggests a `forge-studio-mcp/` folder. The GitHub repository itself is the project, so the
repository root is the project root (`src/`, `blender_runtime/`, `docs/`, ...). Nothing else changes.

## Decision 6: Python and Blender support

- Server: Python >= 3.11. Verified by running the full suite on 3.11.18, 3.12.3 and 3.13.18.
- Worker runtime: must run on Blender's bundled Python (3.10 in Blender 3.x/4.0 official builds,
  3.11 in 4.2-4.5, 3.13 in 5.x). Verified on 3.12.3 (distribution Blender 4.0.2) and 3.13 (bpy
  5.3.1). **Not verified** on 3.10/3.11 Blender builds; no such binary was available.
- Blender: tested range is 4.2+; Blender 4.0.2 works except STL export, which is refused with
  `UNSUPPORTED_FORMAT`. Official Blender 4.2-4.5 and 5.x *binaries* were not available here.

## Consequences

- Two code paths (binary and bpy) must both pass the Blender tests; the test fixtures parametrise
  over every launcher found on the machine.
- A worker restart loses at most the work since the last autosave (see ADR 0002), never the server.
