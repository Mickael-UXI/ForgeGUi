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
      SV[services<br/>scene, project, render, export]
      JB[jobs<br/>state machine, progress, cancel, timeout]
      ST[(projects/db.py<br/>SQLite WAL + migrations)]
      PM[projects/manager.py<br/>folders, versioned names, backups]
      SC[security<br/>PathPolicy, secrets redaction]
      BE[backends/headless.py<br/>worker supervisor + RPC client]
    end
    subgraph worker[blender_runtime - inside Blender's Python]
      RG[registry: 13 named commands]
      FG[fsguard: path re-check]
      BP[bpy]
    end
    CL --> AD --> TL --> SV
    SV --> JB --> ST
    SV --> PM --> ST
    SV --> SC
    SV --> BE -- "127.0.0.1, token, length-prefixed JSON-RPC" --> RG --> FG --> BP
```

Dependency rule: tools -> services -> models/jobs/projects -> backends -> `blender_runtime`.
`blender_runtime` never imports `forge_studio` (it runs in Blender's interpreter). The only code that
imports the MCP SDK is `mcp_adapter/`.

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

`export.asset`, `export.verify_roundtrip`, `inspect.objects`, `inspect.scene`,
`modeling.create_primitive`, `modeling.delete_objects`, `modeling.object_counts`,
`modeling.transform_objects`, `render.preview`, `scene.info`, `scene.open_blend`, `scene.reset`,
`scene.save_blend`.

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
  forge.db                      projects, assets, exports, jobs, audit_log, schema_migrations
  logs/forge-studio.log         rotating, JSON lines, secrets redacted
  projects/<slug>/
    project.json
    blend/main.blend, main_v002.blend ...      saves are versioned, never overwritten
    assets/<asset_id>/exports/car.glb, car_v002.glb ...
    renders/preview.png, preview_v002.png ...
    backups/<timestamp>_<reason>/scene.blend   taken before deletes and project switches
    tmp/autosave.blend                         crash recovery (kept), other tmp files expire
```

`FORGE_HOME` defaults to the platform user-data directory (never inside the repository).

## Extension points

- New tool: one module in `forge_studio/tools/` using `@forge_tool`; see [writing-a-tool](writing-a-tool.md).
- New Blender command: a function registered in `blender_runtime/commands/` (no generic eval).
- New SDK: change `mcp_adapter/` only.
