# Forge Studio MCP

An open-source [Model Context Protocol](https://modelcontextprotocol.io) server that lets Claude
**create, inspect, render and export 3D assets with Blender**. Claude calls validated, tested tools
("make a red cube and a sphere, render a preview, export GLB"); the tools drive a real headless
Blender and report real results: triangle counts, file hashes, a re-import check of every export.

> **Status: Phase 1 (foundation), alpha.** The core loop works and is tested; most of the planned
> catalogue is not built yet. [`docs/SUPPORT_MATRIX.md`](docs/SUPPORT_MATRIX.md) states, row by row,
> what is verified, what is only implemented, and what is planned. Nothing planned appears in the
> tool list.

## What you can do today

| Capability | Status |
|---|---|
| Create primitives: cube, UV/ico sphere, cylinder, cone, torus, plane, capsule, text, ring, helix, with exact sizes and a base colour | Verified |
| Move/rotate/scale and delete objects (atomic, dry-run, automatic backup) | Verified |
| Inspect scenes and assets (counts, bounds, materials, UVs) | Verified |
| Render a PNG preview (Cycles CPU; scene left untouched) | Verified |
| Export GLB / glTF / FBX / OBJ / STL / .blend, each re-imported and compared | Verified (STL needs Blender 4.2+) |
| Projects, versioned saves, backups, asset registry, persistent job history | Verified |
| Long jobs with progress, polling and cancellation | Verified |
| stdio and local HTTP (bearer token) transports | Verified |
| Materials/textures, modifiers, QC reports, LODs, game-engine export profiles | Planned ([roadmap](docs/ROADMAP.md)) |
| AI 3D generation providers | Planned. Everything today is **procedural**, deterministic geometry; no AI is involved |
| macOS / Windows, official Blender 4.2-5.x binaries, real Claude Desktop | Written for, **not verified** (no such machine here) |

Every tool description says whether the engine is procedural or AI.

## Quick start

Requirements: Python 3.11+ and **either** Blender 4.2+ **or** the `bpy` Python module.

```bash
git clone https://github.com/Mickael-UXI/ForgeGUi.git
cd ForgeGUi
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[bpy]"        # bpy wheels exist for Python 3.11 and 3.13; otherwise use: pip install -e .
forge-studio-mcp doctor        # checks Python, SDK, storage, Blender and starts a real worker
python scripts/smoke_test.py   # the end-to-end scenario over real stdio
```

Connect it to Claude Desktop (a dry run prints the resulting config; nothing changes until you add
`--write`, and a timestamped backup of the existing file is made first):

```bash
forge-studio-mcp install-config            # dry run
forge-studio-mcp install-config --write
```

Claude Code: `claude mcp add forge-studio -- /path/to/.venv/bin/python -m forge_studio serve`.
Details, HTTP mode and troubleshooting: [`docs/mcp-connection.md`](docs/mcp-connection.md),
[`docs/troubleshooting.md`](docs/troubleshooting.md). Per-OS install notes:
[Linux](docs/installation/linux.md), [macOS](docs/installation/macos.md),
[Windows](docs/installation/windows.md).

Then ask Claude, for example: *"Create a red cube and a blue sphere next to it, render a preview,
then export the scene as GLB."* More prompts in [`examples/`](examples/README.md).

## Tools (18)

`forge_server_info`, `forge_check_blender`, `forge_create_project`, `forge_open_project`,
`forge_save_project`, `forge_list_projects`, `forge_list_assets`, `forge_get_asset`,
`forge_create_3d_object`, `forge_transform_object`, `forge_delete_object`, `forge_inspect_scene`,
`forge_inspect_asset`, `forge_render_preview`, `forge_export_asset`, `forge_get_job_status`,
`forge_list_jobs`, `forge_cancel_job`. Full reference, generated from the code:
[`docs/tools/`](docs/tools/README.md).

Every call returns one envelope: `{ok, summary, data, warnings, artifacts, next_steps, job_id,
timing_ms, correlation_id, error}`. Failures set `isError` and carry a stable error code and a hint;
stack traces are never returned.

## How it works

```mermaid
flowchart LR
    C[Claude / MCP client] -- stdio or local HTTP --> S[MCP adapter]
    S --> T[Tools: validated input, envelope output]
    T --> V[Services: scene, project, render, export]
    V --> J[(SQLite: projects, assets, jobs, audit)]
    V -- length-prefixed JSON-RPC, 127.0.0.1 + token --> W[Blender worker process]
    W --> B[bpy: 13 fixed commands]
    V --> F[(Project files: .blend, renders, exports)]
```

The server never imports `bpy`. A separate Blender process (a real `blender --background` or a
Python with the `bpy` module) connects back to it and runs only a fixed set of registered commands,
so a Blender crash or a cancelled render cannot take the MCP session down. See
[`docs/architecture.md`](docs/architecture.md) and the [decision records](docs/decisions/).

## Safety

No tool runs shell commands, arbitrary Python or arbitrary `bpy` code. Every path is validated
against an allow-list (`..`, symlink escapes and UNC/device paths are rejected) and files are never
overwritten unless you pass `overwrite=true` (the default is a new `name_v002.ext`). The core makes
no outbound network calls. HTTP binds to `127.0.0.1` and refuses to listen on other interfaces
without an explicit opt-in and a token. Details and limits: [`docs/security.md`](docs/security.md),
[`SECURITY.md`](SECURITY.md).

## Develop

```bash
pip install -e ".[dev,bpy]"
ruff check . && ruff format --check . && mypy      # lint + strict types
pytest -q                                          # unit, protocol, Blender and e2e tests
pytest -m "not blender"                            # no Blender needed
python scripts/gen_tool_docs.py --check            # generated docs are current
```

Blender-backed tests run once per launcher found on the machine (binary and/or `bpy`) and skip,
with a reason, when none exists. See [`CONTRIBUTING.md`](CONTRIBUTING.md) and
[`docs/writing-a-tool.md`](docs/writing-a-tool.md).

## License

MIT, see [`LICENSE`](LICENSE). Blender is GPL and is only driven through its public Python API in a
separate process. This project copies no code, assets or branding from any proprietary product.
