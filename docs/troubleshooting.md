# Troubleshooting

First run `forge-studio-mcp doctor` (add `--json` for machines, `--no-worker` to skip starting
Blender). Then `python scripts/smoke_test.py --verbose` shows the server log while it runs.

## Symptoms

| Symptom | Cause and fix |
|---|---|
| `BLENDER_NOT_FOUND` | No Blender executable and no `bpy`. Install Blender 4.2+ and set `FORGE_BLENDER_PATH`, or `pip install -e ".[bpy]"` (CPython 3.11/3.13 only). With `blender.mode = binary`/`bpy` there is no fallback to the other launcher |
| `WORKER_START_FAILED` | Blender started but did not connect. Run Blender yourself (`blender --background --version`); check `$FORGE_HOME/logs/forge-studio.log` for the worker's stderr. A distribution Blender may lack `python3-numpy` |
| glTF/FBX export fails inside Blender, mentions `numpy` | Debian/Ubuntu Blender needs `sudo apt install python3-numpy` |
| `UNSUPPORTED_FORMAT` for STL | Blender older than 4.2. Use GLB/OBJ or a newer Blender |
| Doctor: `[WARN] opengl` | No display. Cycles CPU previews (default) still work. For Workbench/Eevee: `FORGE_WORKER_LAUNCH_PREFIX="xvfb-run -a"` (slow in software GL) |
| Render returns "running" instead of an image | The render outlived the call's `timeout_s`. Poll `forge_get_job_status`; raise `timeout_s` for big renders |
| Scene has fewer objects after a cancel/crash | The worker was restarted from the last autosave (written after each edit, at most every `worker.autosave_min_interval_s`; flushed before every render/export). Anything after it is lost |
| `PATH_NOT_ALLOWED` | The path is outside `FORGE_HOME`/`import_dirs`/`export_dirs`, has `..`, `~`, a UNC path or a symlink that leaves the roots. Use paths the tools returned |
| `LIMIT_EXCEEDED` | See `[limits]` in [configuration.md](configuration.md); raise it only if you understand the cost |
| `UV_MISSING` | The tool needs a UV map the object does not have (baking, texture assignment). Run `forge_generate_uv` first |
| `MATERIAL_NOT_FOUND` / `MATERIAL_EXISTS` / `TEXTURE_NOT_FOUND` | Names are exact and case-sensitive; creating a material with an existing name needs `overwrite=true`; texture paths must be inside the allowed folders and exist |
| `SNAPSHOT_NOT_FOUND` / `SNAPSHOT_CORRUPT` | Nothing to undo (automatic snapshots are limited in number and each is used once), or the stored scene no longer matches its recorded checksum. Nothing is restored in either case |
| `LIBRARY_ENTRY_NOT_FOUND` / `LIBRARY_ENTRY_INVALID` | The material library has no entry of that name, or its `material.json` or textures are damaged. List entries with `forge_material_library_list` |
| `UNSUPPORTED_FEATURE` | This Blender build cannot do it: no `numpy` (UV and bake measurements; on Debian/Ubuntu `sudo apt install python3-numpy`), no Cycles (baking), or a material with node types the library cannot store (script or group nodes). The message names which |
| `QC_REPORT_NOT_FOUND` | No stored report for that id, asset or project. Create one with `forge_validate_asset` (not with `dry_run`); a report of another project is reported as missing |
| QC says FAIL for a model that looks fine | Read the findings: each names the rule, the object and a fix tool. Profiles are strict on purpose (`game_mobile` limits triangles to 10 000); pick the profile that matches your target or fix what is reported. `forge_validate_asset(auto_fix=true)` applies only the safe repairs |
| `NO_ACTIVE_PROJECT` | Call `forge_create_project` or `forge_open_project` (object tools create a `scratch` project automatically and tell you) |
| `PROJECT_EXISTS` | Slugs are unique; pick another name or `forge_open_project` the existing one |
| Client shows "Error executing tool ..." text instead of our JSON | The arguments broke the tool's input schema (for example an unknown field). The MCP SDK rejects those before our code runs, so you get its plain-text error with `isError: true`, not the envelope. Fix the arguments |
| Claude Desktop does not list the tools | Quit and reopen it after `forge connect claude-desktop`; check with `forge clients --verify`; check its MCP log. Anything printed to stdout by another wrapper breaks stdio, so do not wrap the command in scripts that echo |
| HTTP `401` | Missing/wrong `Authorization: Bearer <FORGE_HTTP_TOKEN>` |
| HTTP `421`/`400` | The `Host` header is not loopback (DNS-rebinding protection). Use `127.0.0.1` or `localhost` |
| Server refuses `--host 0.0.0.0` | By design; needs `http.allow_remote=true` and a token. See [security](security.md) |
| Leftover `blender`/`forge_worker.py` processes after a hard kill | SIGKILL of the server cannot be handled; the worker notices the closed connection and exits by itself. If one survives, kill it by PID |

## Error envelope

Failures return `ok: false` and `error: {code, message, hint, details, correlation_id}` with MCP
`isError: true`. The `correlation_id` also appears on every log line of that call, so search the log
with it. Stable codes: `CONFIG_INVALID`, `VALIDATION_ERROR`, `LIMIT_EXCEEDED`, `PATH_NOT_ALLOWED`,
`FILE_EXISTS`, `NOT_FOUND`, `OBJECT_NOT_FOUND`, `PROJECT_NOT_FOUND`, `ASSET_NOT_FOUND`,
`MATERIAL_NOT_FOUND`, `MATERIAL_EXISTS`, `TEXTURE_NOT_FOUND`, `UV_MISSING`, `QC_REPORT_NOT_FOUND`,
`SNAPSHOT_NOT_FOUND`, `SNAPSHOT_CORRUPT`, `LIBRARY_ENTRY_NOT_FOUND`, `LIBRARY_ENTRY_INVALID`,
`JOB_NOT_FOUND`, `PROJECT_EXISTS`, `NO_ACTIVE_PROJECT`, `BLENDER_NOT_FOUND`, `WORKER_START_FAILED`,
`WORKER_CRASHED`, `WORKER_TIMEOUT`, `UNKNOWN_COMMAND`, `COMMAND_FAILED`, `JOB_CANCELLED`,
`JOB_TIMED_OUT`, `UNSUPPORTED_FORMAT`, `UNSUPPORTED_FEATURE`, `ROUNDTRIP_FAILED`, `INTERNAL_ERROR` (a bug: please report it
with the correlation id).

## Reporting a bug

Include: `forge-studio-mcp version`, OS, Python and Blender versions, `doctor --json` output (secrets
are masked), the tool call, the error envelope and the log lines with its `correlation_id`.
