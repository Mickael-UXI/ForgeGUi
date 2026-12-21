# Architecture

## Layers

```mermaid
flowchart TB
    subgraph client[MCP client]
      CL[Claude Desktop / Claude Code / any MCP client]
    end
    subgraph server[forge_studio - plain Python, never imports bpy]
      AD[mcp_adapter<br/>SDK binding, stdio, HTTP + bearer auth]
      TL[tools<br/>one module per group, auto-discovered]
      SV[services<br/>scene, project, modeling, uv, materials, bake, qc, render, export]
      QC[qc<br/>pure-Python rules, profiles, repair plans]
      JB[jobs<br/>state machine, progress, cancel, timeout]
      ST[(projects/db.py<br/>SQLite WAL + migrations)]
      PM[projects/manager.py<br/>folders, versioned names, backups]
      SC[security<br/>PathPolicy, secrets redaction]
      BE[backends/headless.py<br/>worker supervisor + RPC client]
    end
    subgraph worker[blender_runtime - inside Blender's Python]
      RG[registry: fixed, reviewed command list]
      FG[fsguard: path re-check]
      BP[bpy]
    end
    CL --> AD --> TL --> SV
    SV --> JB --> ST
    SV --> PM --> ST
    SV --> SC
    SV --> QC
    SV --> BE -- "127.0.0.1, token, length-prefixed JSON-RPC" --> RG --> FG --> BP
```

Dependency rule: tools -> services -> models/jobs/projects -> backends -> `blender_runtime`.
`blender_runtime` never imports `forge_studio` (it runs in Blender's interpreter). The only code that
imports the MCP SDK is `mcp_adapter/`.

### The `forge` command

`cli/` is a second front end next to `mcp_adapter/`: `forge call` runs a tool through the same
`run_tool` path an AI uses, so validation, limits, audit and error codes are identical.

- `cli/entry.py` answers `--version` before importing anything heavy; `cli/app.py` builds the Typer app.
- `cli/runner.py` turns every command body into one `Outcome`, printed as themed text or as the `--json`
  envelope, and maps error codes to the exit codes in `cli/exitcodes.py`.
- `cli/ui/` decides colour, symbols and themes once per run. Text from tools and files is printed literally,
  never interpreted as markup.
- `clients/` connects AI clients: `base.py` (the adapter contract, plan and apply), `builtin.py` (one small class per
  client), `jsonc.py` and `tomldoc.py` (edits that keep the rest of the file), `handshake.py` (the real check).
- `profiles.py` lists which tools a client is shown and `planner.py` turns a goal into an ordered list of tools; the
  discovery tools in `tools/meta.py` are built on both ([ADR 0008](decisions/0008-tool-profiles-and-discovery.md)).
- `catalog.py` describes the tools (category, risk, search) for every front end; `fileops.py` writes files
  with a timestamped backup.

## A tool call, end to end

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Adapter
    participant R as run_tool
    participant S as Service
    participant J as JobManager
    participant W as Blender worker
    C->>A: tools/call forge_export_asset {format: glb}
    A->>R: validated input (extra fields rejected)
    R->>S: export(params)
    S->>S: resolve path (PathPolicy), pick versioned name
    S->>J: submit job (persisted: queued)
    J->>W: flush autosave, then export.asset
    W-->>J: progress notifications
    J-->>A: progress -> MCP progress events
    W-->>J: files + metrics
    S->>S: magic-byte check, re-import roundtrip, register asset
    J-->>S: succeeded
    S-->>R: ToolOutput
    R-->>A: envelope {ok, summary, data, artifacts, next_steps, ...}
    A-->>C: CallToolResult (structured + text, isError=false)
```

## Worker protocol

See [ADR 0001](decisions/0001-blender-backend-sdk-and-license.md) (why a separate process) and
[ADR 0002](decisions/0002-worker-protocol-jobs-and-recovery.md) (protocol, jobs, recovery). In short:
the worker connects back to a loopback port with a one-time token, frames are 4-byte big-endian
length + JSON-RPC 2.0, the first message is `rpc.hello`, and only registered commands exist:

`bake.run`, `export.asset`, `export.verify_roundtrip`, `inspect.mesh`, `inspect.objects`,
`inspect.scene`, `materials.apply`, `materials.assign_texture`, `materials.create_pbr`,
`materials.create_procedural`, `materials.export_graph`, `materials.import_graph`,
`materials.inspect`, `materials.preview`, `materials.set_resolution`,
`modeling.apply_transforms`, `modeling.boolean`, `modeling.cleanup`, `modeling.create_primitive`,
`modeling.delete_objects`, `modeling.duplicate`, `modeling.edit_mesh`, `modeling.join`,
`modeling.modifier`, `modeling.object_counts`, `modeling.separate`, `modeling.set_pivot`,
`modeling.shading`, `modeling.transform_objects`, `qc.collect`, `render.preview`, `scene.info`,
`scene.open_blend`, `scene.reset`, `scene.save_blend`, `uv.generate`, `uv.inspect`, `uv.manage`.

The list is an exact-equality allowlist in `tests/blender/test_worker.py`: adding a command is a reviewed change, and none of them executes code the client supplies.

## Quality control

QC is split in two so the rules can be tested without Blender and tuned without touching the worker
(see [ADR 0003](decisions/0003-quality-control-facts-and-rules.md)):

1. **Measure** - the worker commands `qc.collect` and `inspect.mesh` return facts only (topology,
   transforms, UV metrics, material and texture references). They judge nothing.
2. **Judge** - `forge_studio/qc/` runs 44 rules over those facts with a profile (`generic`,
   `game_mobile`, `game_desktop`, `web_gltf`, `print_3d`) and returns findings, a PASS / WARN / FAIL
   status and a repair plan. `forge_validate_asset(auto_fix=true)` applies only the safe repairs through the
   normal modeling tools inside one snapshot, then measures again.

The verdict is stored in the `qc_reports` table and as the asset's `qc_status`; an export records the
report that matches what it wrote.

## Job states

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running
    queued --> cancelled
    queued --> failed
    running --> succeeded
    running --> failed
    running --> cancelled
    running --> timed_out
    succeeded --> [*]
    failed --> [*]
    cancelled --> [*]
    timed_out --> [*]
```

## On disk

```
$FORGE_HOME/
  forge.db                      projects, assets, exports, qc_reports, jobs, audit_log, schema_migrations
  library/materials/<name>/     saved materials (material.json + textures), shared by all projects
  logs/forge-studio.log         rotating, JSON lines, secrets redacted
  projects/<slug>/
    project.json
    blend/main.blend, main_v002.blend ...      saves are versioned, never overwritten
    assets/<asset_id>/exports/car.glb, car_v002.glb ...
    renders/preview.png, preview_v002.png ...
    snapshots/<id>/scene.blend + meta.json     taken before edits that rewrite geometry (forge_undo)
    textures/baked/<name>/..., textures/resized/   bake output and resized copies, never overwritten
    reports/qc_<report_id>.json, .md            written by forge_qc_report (identical files reused)
    backups/<timestamp>_<reason>/scene.blend   taken before deletes and project switches
    tmp/autosave.blend                         crash recovery (kept), other tmp files expire
```

`FORGE_HOME` defaults to the platform user-data directory (never inside the repository).

## Extension points

- New tool: one module in `forge_studio/tools/` using `@forge_tool`; see [writing-a-tool](writing-a-tool.md).
- New Blender command: a function registered in `blender_runtime/commands/` (no generic eval).
- New AI client: see [clients](clients/README.md#adding-a-client).
- New SDK: change `mcp_adapter/` only.
