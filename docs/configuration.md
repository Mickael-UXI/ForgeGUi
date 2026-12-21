# Configuration

Configuration is optional: with nothing set the server uses a per-user data directory and finds
Blender itself. To change settings use a TOML file, environment variables
([env-vars.md](env-vars.md)) or CLI flags (`serve --home --blender-path --log-level --transport
--host --port`).

Start from [`forge.example.toml`](../forge.example.toml); every key is documented there and its
values are the real defaults. Put `forge.toml` in the directory the server is started from, or in the
per-user config directory (its exact path is printed by `forge config path`).

`forge config list` shows every value in effect; `forge config set KEY VALUE` validates and saves one
([cli.md](cli.md)).

## Limits worth knowing

| Setting | Default | Effect when exceeded |
|---|---|---|
| `limits.max_objects` | 2000 | `forge_create_3d_object` returns `LIMIT_EXCEEDED` before touching Blender |
| `limits.max_tris` | 5,000,000 | the object is created, measured, then **removed again** and the call fails |
| `limits.max_primitive_segments` | 512 | rejected |
| `limits.max_render_px` / `max_render_samples` | 4096 / 4096 | rejected |
| `limits.max_file_mb` | 512 | an export larger than this fails its check |
| `worker.command_timeout_s` | 300 | `WORKER_TIMEOUT`; the worker is restarted |
| `jobs.default_timeout_s` | 600 | the job ends as `timed_out` |
| `projects.backup_retention` | 10 | oldest backups of a project are pruned |
| `projects.auto_snapshot_retention` | 10 | automatic pre-edit snapshots kept per project (oldest pruned; powers `forge_undo`) |
| `projects.max_snapshots` | 50 | named snapshots allowed per project; creating more is refused |

## Where files go

Everything is created under `FORGE_HOME` (see [architecture](architecture.md#on-disk)). A tool can
only read or write inside `FORGE_HOME` plus `import_dirs` / `export_dirs`.
