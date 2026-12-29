# Environment variables

Settings layer in this order (later wins): built-in defaults, `forge.toml` in the working
directory, the per-user config file, `FORGE_*` environment variables, command-line flags. Print the
resolved result (secrets masked) with `forge-studio-mcp doctor`.

| Variable | Setting | Meaning |
|---|---|---|
| `FORGE_HOME` | `home` | Root for projects, `forge.db` and logs. Default: platform user-data directory |
| `FORGE_BLENDER_PATH` | `blender.path` | Blender executable (`blender`, `blender.exe`, `Blender.app/Contents/MacOS/Blender`) |
| `FORGE_BLENDER_MODE` | `blender.mode` | `auto` (default), `binary` or `bpy`; the last two never fall back |
| `FORGE_BPY_PYTHON` | `blender.bpy_python` | Interpreter that can `import bpy` (used when no executable is chosen) |
| `FORGE_IMPORT_DIRS` | `import_dirs` | Extra readable roots, separated by the OS path separator |
| `FORGE_EXPORT_DIRS` | `export_dirs` | Extra writable roots, same format |
| `FORGE_TOOL_PROFILE` | `tools.profile` | Which tools clients are shown: `core`, `modeling`, `game`, `scene`, `full` (default). See [tool profiles](tool-profiles.md) |
| `FORGE_LOG_LEVEL` | `logging.level` | `DEBUG`, `INFO` (default), `WARNING`, `ERROR`, `CRITICAL` |
| `FORGE_HTTP_HOST` | `http.host` | HTTP bind address, default `127.0.0.1` |
| `FORGE_HTTP_PORT` | `http.port` | HTTP port, default `8765` |
| `FORGE_HTTP_TOKEN` | `http.token` | Bearer token for HTTP; masked in `doctor` and never logged |
| `FORGE_GATEWAY__HOST`, `FORGE_GATEWAY__PORT`, ... | `gateway.*` | The [remote gateway](gateway.md); every key of `[gateway]` works this way |
| `FORGE_STUDIO__PORT`, `FORGE_STUDIO__MAX_STEPS`, ... | `studio.*` | The [desktop app](studio.md); every key of `[studio]` works this way |
| `ROBLOX_API_KEY` | | Your own key for [uploads to Roblox](roblox.md#your-account), instead of the one kept by the app |
| `FORGE_WORKER_LAUNCH_PREFIX` | `worker.launch_prefix` | Command prefix for the worker, split like a shell would, e.g. `xvfb-run -a` |

Any setting can also be set as `FORGE_<SECTION>__<KEY>` (double underscore), for example
`FORGE_LIMITS__MAX_RENDER_PX=2048` or `FORGE_WORKER__AUTOSAVE=false`. All keys and defaults are in
[`forge.example.toml`](../forge.example.toml), which a test keeps identical to the real defaults.

Set by the server for its own Blender worker (not for users): `FORGE_ALLOWED_ROOTS`,
`FORGE_WORKER_MAX_FRAME` and a one-time RPC token.

The server does not read `.env` files; see [`.env.example`](../.env.example).
