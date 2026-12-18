# Support matrix

Status values: **Verified** (a named test or command ran and passed in this repository's
development environment), **Implemented, unverified** (code exists; it could not be run here),
**Planned** (not implemented; see [ROADMAP](ROADMAP.md)). Nothing marked Planned appears in the
tool list.

Environment of record: Linux container, no GPU/display; Python 3.11.18, 3.12.3 and 3.13.18;
Blender 4.0.2 (distribution binary) and `bpy` 5.3.1 (PyPI module); mcp 2.3.0.

## Platform and runtime

| Feature | Status | Proof |
|---|---|---|
| Server on Python 3.11 / 3.12 / 3.13 | Verified | full suite: 332 passed on 3.11.18 (binary launcher only; 3.12.3 gave 331 one commit earlier), 413 passed on 3.13.18 (binary and bpy launchers) |
| Blender 4.0.2 binary launcher | Verified | `tests/blender/*` parametrised `[binary]`, `scripts/smoke_test.py --mode binary` |
| `bpy` 5.3.1 module launcher | Verified | `tests/blender/*` parametrised `[bpy]`, `scripts/smoke_test.py --mode bpy` |
| Blender 4.2 - 4.5 and official 5.x binaries | Implemented, unverified | no such binary was available; range is the documented target |
| Worker on Blender's bundled Python 3.10 / 3.11 | Implemented, unverified | code avoids newer syntax; not run on those interpreters |
| Linux | Verified | everything above |
| macOS, Windows | Implemented, unverified | path/launcher code and docs exist; no machine available. CI matrix is written, not executed |
| Docker image / compose | Implemented, unverified | `Dockerfile`, `docker-compose.yml`: **never built** (no Docker daemon available). The compose server settings were checked against the real config loader |
| Built wheel installs and runs outside the repo | Verified | wheel built with `python -m build`, installed into a clean 3.12 venv, `doctor` and `scripts/smoke_test.py --mode binary` passed from a different directory |
| GitHub Actions workflows | Implemented, unverified | `.github/workflows/*.yml` parse as YAML and every command they run was run locally; the workflows themselves have never executed |
| Test suite without any Blender (CI's no-Blender job) | Verified | `pytest -m "not blender"` with Blender hidden: 249 passed, 0 skipped |
| `pre-commit` hooks | Verified | `pre-commit run --all-files` (ruff, ruff format, mypy --strict, docs check) |

## MCP surface

| Feature | Status | Proof |
|---|---|---|
| stdio transport, stdout carries only JSON-RPC | Verified | `tests/protocol/test_transports.py::test_stdio_stdout_carries_only_protocol_messages` |
| Official MCP SDK client over stdio | Verified | `test_stdio_server_speaks_to_the_official_sdk_client`, `scripts/smoke_test.py` |
| Streamable HTTP on 127.0.0.1 with bearer token | Verified | `test_http_requires_the_bearer_token`, `test_http_full_session_with_the_sdk_client` |
| Refuses `0.0.0.0` without opt-in and token | Verified | `test_http_refuses_to_listen_on_all_interfaces`, `tests/unit/test_discovery_and_http_security.py` |
| DNS-rebinding protection (foreign Host header) | Verified | `test_http_requires_the_bearer_token` |
| 18 tools: strict schemas, annotations, output schemas | Verified | `tests/protocol/test_inmemory.py` (including a committed schema snapshot) |
| Progress notifications | Verified | `test_tools_work_through_the_protocol_with_progress` |
| Resources (2 + 2 templates) and prompts (2) | Verified | `test_resources_and_prompts_are_exposed`, `test_resources_reflect_real_state` |
| JSON-string arguments tolerated (client quirk) | Verified | `test_json_string_arguments_are_tolerated` |
| Real Claude Desktop / Claude Code connection | Implemented, unverified | only the official MCP SDK client was available |
| `install-config` merges into Claude Desktop config with backup | Verified on a temp file | `tests/unit/test_install_config.py`; the real Claude Desktop config file was never touched |
| Clean exit on SIGTERM/SIGINT, no orphan Blender | Verified (Linux) | `test_signals_shut_down_cleanly_without_orphan_workers` |
| Graceful exit on SIGKILL | Not possible | the worker exits itself when the server dies (verified); autosave limits the loss |

## Modeling, rendering, export

| Feature | Status | Proof |
|---|---|---|
| 11 primitives (cube, uv/ico sphere, cylinder, cone, torus, plane, capsule, text, ring, helix) with exact dimensions | Verified | `tests/blender/test_modeling.py` |
| Procedural only - no AI generation | By design | tool descriptions state `Engine: Procedural` |
| Transform (absolute/relative, atomic), delete (dry-run, backup, audit) | Verified | `test_modeling.py` |
| Scene/asset inspection with paging | Verified | `test_inspect_scene_paging_and_totals` |
| Limits enforced before Blender sees the request | Verified | `test_configured_limits_are_enforced_before_reaching_blender`, `test_render_limits` |
| Render preview, Cycles CPU, PNG, scene left untouched | Verified | `tests/blender/test_export_render_projects.py` |
| Render preview with Workbench / Eevee | Implemented, unverified | works in this container but depends on OpenGL; not asserted by tests. Needs a display or `FORGE_WORKER_LAUNCH_PREFIX="xvfb-run -a"` |
| Cancel a running render, server keeps working | Verified | `test_cancelling_a_render_stops_it_and_the_server_keeps_working` |
| Export GLB, glTF, FBX, OBJ with re-import verification | Verified | `test_export_roundtrip_is_verified[glb/gltf/fbx/obj]` |
| Export STL | Verified on Blender 5.3.1; refused with `UNSUPPORTED_FORMAT` on 4.0.2 | `test_stl_is_exported_or_cleanly_refused_by_version` |
| Export .blend | Verified (file written; no re-import comparison) | `test_blend_export` |
| Versioned file names, `overwrite=true` | Verified | `test_exports_never_overwrite_unless_asked`, `test_saves_are_versioned_and_never_destroy_the_previous_file` |
| A hostile asset name cannot leave FORGE_HOME | Verified | `test_exported_files_stay_inside_the_project` |
| Projects: create/save/reopen in a new process, backups on switch | Verified | `test_project_save_and_reopen_in_a_new_process`, `test_switching_projects_backs_up_unsaved_work` |
| Job history persists across server restarts | Verified | `test_project_save_and_reopen_in_a_new_process` (a job from the first process is read by the second) |
| Finished jobs do not accumulate in memory (newest 200 cached, older read from SQLite) | Verified | `tests/unit/test_db_and_jobs.py::test_finished_jobs_are_not_kept_in_memory_forever` |
| Example prompts' tool sequences (`examples/README.md`) | Verified (tool calls only; no language model was run) | `tests/blender/test_example_prompts.py` |
| Phase 1 gate: red cube + sphere, render, export GLB | Verified | `tests/e2e/test_smoke_script.py`, `scripts/smoke_test.py` |

## Not implemented yet (deliberately absent from the tool list)

Materials/textures beyond a base colour, modifiers, booleans, QC/validation reports, optimisation
(decimate, LOD), UV unwrap, game-engine export profiles, import of external files, animation and
rigging, AI generation providers, environments, dashboard. See [ROADMAP](ROADMAP.md).
