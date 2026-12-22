# Forge Studio MCP

An open-source [Model Context Protocol](https://modelcontextprotocol.io) server that lets an AI
**model, texture, check, render and export 3D assets with Blender**, plus a desktop app and a `forge`
command for your own terminal. The AI calls validated, tested tools; the tools drive a real headless Blender and
report real results: triangle counts, quality findings, file hashes, a re-import check of every export.

> **Status: alpha.** [`docs/SUPPORT_MATRIX.md`](docs/SUPPORT_MATRIX.md) states, row by row, what is
> verified, what is only implemented, and what is planned. Nothing planned appears in the tool list.

![Forge Studio: a stool built by two agents, with the conversation beside it](docs/images/studio.jpg)

[**Forge Studio**](docs/studio.md) is the app: your 3D scene beside a conversation with Claude and ChatGPT. Connect one
account or both, let one plan and the other build and review, and decide yourself about risky edits.
(Real app and scene; the replies in the picture were scripted.)

## What you can do today

| Capability | Status |
|---|---|
| Create primitives with exact sizes; move, duplicate, join, separate, delete | Verified |
| Model: nine modifiers, booleans, bevel, subdivide, face edits, cleanup, pivots, shading | Verified |
| UV maps: five generation methods, measurement, map management | Verified |
| PBR and 13 procedural materials, textures, previews, a material library, texture baking | Verified |
| Quality control: 44 rules, five profiles, safe auto-fix, JSON and Markdown reports | Verified |
| Snapshots and undo for every edit that rewrites geometry | Verified |
| Render a PNG preview (Cycles CPU; scene left untouched) | Verified |
| Export GLB / glTF / FBX / OBJ / STL / .blend, each re-imported and compared | Verified (STL needs Blender 4.2+) |
| Projects, versioned saves, backups, asset registry, persistent job history | Verified |
| stdio and local HTTP (bearer token) transports | Verified |
| Forge Studio, the desktop app, with Claude and ChatGPT | Works against stand-ins of both services; **not verified** with real accounts ([matrix](docs/SUPPORT_MATRIX.md#forge-studio)) |
| The `forge` command: setup, doctor, config, run any tool, themes, `--json` | Verified on Linux ([docs](docs/cli.md)) |
| `forge connect` for Claude Code and Gemini CLI | Verified with the real programs on Linux |
| `forge connect` for Claude Desktop, Codex CLI, VS Code | Format verified; not used from inside those applications |
| `forge connect` for Cursor, Windsurf | Implemented, **unverified** format; asks for an extra flag |
| Tool definitions for the OpenAI, Gemini and Anthropic APIs, and OpenAPI ([docs](docs/schemas.md)) | Fit the vendors' own SDK types; never sent to a vendor |
| `forge gateway`: MCP and REST over HTTP with tokens, limits and an audit log ([docs](docs/gateway.md)) | Verified on this machine; real tunnels **not verified** |
| ChatGPT, skill pack, executables | Planned ([roadmap](docs/ROADMAP.md)) |
| LODs, game-engine export profiles, animation, AI 3D generation providers | Planned. Everything today is **procedural**, deterministic geometry; no AI generation is involved |
| Blender 4.0, 4.2, 4.5, 5.0 (Ubuntu package, no FBX) and `bpy` 5.3 on Linux | Verified |
| macOS / Windows | Everything that does not need Blender is tested in CI; with a real Blender **not verified** |
| Real Claude Desktop, official Blender 5.x binaries | Written for, **not verified** |

Every tool description says whether the engine is procedural or AI.

## Quick start

Requirements: Python 3.11+ and **either** Blender 4.2+ **or** the `bpy` Python module.

```bash
git clone https://github.com/Mickael-UXI/ForgeGUi.git
cd ForgeGUi
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[bpy]"        # bpy wheels exist for Python 3.11 and 3.13; otherwise use: pip install -e .
forge init                     # data folder, Blender, theme (shows the plan first)
forge doctor                   # checks Python, SDK, storage, Blender and starts a real worker
python scripts/smoke_test.py   # the end-to-end scenario over real stdio
```

Connect your AI client. The server is tested first, the difference is shown, a backup is made and only Forge's
own entry changes:

```bash
forge clients                  # what is installed here, and what is connected
forge connect claude-desktop   # or claude-code, gemini-cli, codex-cli, vscode
```

Or open the app: `pip install -e ".[studio]"`, then `forge studio`.

Details per client: [`docs/clients/`](docs/clients/README.md). HTTP mode and manual setup:
[`docs/mcp-connection.md`](docs/mcp-connection.md). Problems: [`docs/troubleshooting.md`](docs/troubleshooting.md).
Per-OS install notes:
[Linux](docs/installation/linux.md), [macOS](docs/installation/macos.md),
[Windows](docs/installation/windows.md).

Then ask your AI, for example: *"Create a red cube and a blue sphere next to it, render a preview,
then export the scene as GLB."* More prompts in [`examples/`](examples/README.md).

## Tools

81 tools in fourteen categories: discovery, system, project, modeling, uv, materials, animation, world, media, qc,
inspection, rendering, export and jobs. Browse them with `forge tools list` or `forge tools search "cut a hole"`, run one with
`forge call`, or read the generated reference in [`docs/tools/`](docs/tools/README.md).

Every call returns one envelope: `{ok, summary, data, warnings, artifacts, next_steps, job_id,
timing_ms, correlation_id, error}`. Failures set `isError` and carry a stable error code and a hint;
stack traces are never returned.

## How it works

```mermaid
flowchart LR
    C[AI / MCP client] -- stdio or local HTTP --> S[MCP adapter]
    S --> T[Tools: validated input, envelope output]
    T --> V[Services: scene, project, render, export]
    V --> J[(SQLite: projects, assets, jobs, audit)]
    V -- length-prefixed JSON-RPC, 127.0.0.1 + token --> W[Blender worker process]
    W --> B[bpy: 38 fixed commands]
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
