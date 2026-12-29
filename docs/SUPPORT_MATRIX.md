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
| Server on Python 3.11 / 3.12 / 3.13 | Verified | full suite on 3.13.18 with both launchers: 1077 passed, 1 skipped (the legacy no-node-tree bake test, which only runs on Blender 4.0); on 3.11.18 with the binary launcher only (no `bpy` wheel there): 705 passed, 5 skipped (the five modules that need `bpy`); on 3.12.3 only the no-Blender run below was repeated for Phase 2 |
| Blender 4.0.2 binary launcher | Verified | `tests/blender/*` parametrised `[binary]`, `scripts/smoke_test.py --mode binary` |
| `bpy` 5.3.1 module launcher | Verified | `tests/blender/*` parametrised `[bpy]`, `scripts/smoke_test.py --mode bpy` |
| Official Blender 4.2.0 and 4.5.0 binaries (Linux) | Verified | [CI run](https://github.com/Mickael-UXI/ForgeGUi/actions/runs/50910232653) of commit `a1559bf`: full suite with the archives from blender.org, 893 passed, 11 skipped on each; `scripts/smoke_test.py --mode binary` passed on each |
| Ubuntu's Blender 5.0.1 package | Verified, except FBX | same run: 891 passed, 13 skipped. That package's FBX add-on is incomplete, so FBX export is refused with `UNSUPPORTED_FORMAT` |
| Blender 4.3, 4.4 and official 5.x binaries | Implemented, unverified | not run |
| Worker on Blender's bundled Python 3.10 / 3.11 | Implemented, unverified | code avoids newer syntax; not run on those interpreters |
| Linux | Verified | everything above |
| macOS, Windows without Blender | Verified on GitHub's runners, Python 3.11 - 3.13 | [CI run](https://github.com/Mickael-UXI/ForgeGUi/actions/runs/50910232653) of commit `a1559bf`: `pytest -m "not blender"`, macOS 664 passed, 11 skipped; Windows 656 passed, 19 skipped |
| Windows with a real Blender 4.5 | Verified on GitHub's runners | `.github/workflows/windows.yml`: `scripts/smoke_test.py` from the source and from the installed program |
| macOS with a real Blender | Implemented, unverified | no machine or CI job with Blender for it |
| Docker image / compose | Implemented, unverified | `Dockerfile`, `docker-compose.yml`: **never built** (no Docker daemon available). The compose server settings were checked against the real config loader |
| Built wheel installs and runs outside the repo | Verified | wheel built with `python -m build`, installed into a clean 3.12 venv, `doctor` and `scripts/smoke_test.py --mode binary` passed from a different directory |
| GitHub Actions workflows | `ci.yml` verified; others not | [CI run](https://github.com/Mickael-UXI/ForgeGUi/actions/runs/50910232653) of commit `a1559bf`: all 16 jobs succeeded |
| Test suite without any Blender (CI's no-Blender job) | Verified | `pytest -m "not blender"` on Python 3.12 with `blender` off `PATH` and no `bpy`: 479 passed, 5 skipped (the modules that need `bpy` skip themselves) |
| `pre-commit` hooks | Verified | `pre-commit run --all-files` (ruff, ruff format, mypy --strict, docs check) |

## MCP surface

| Feature | Status | Proof |
|---|---|---|
| stdio transport, stdout carries only JSON-RPC | Verified | `tests/protocol/test_transports.py::test_stdio_stdout_carries_only_protocol_messages` |
| Official MCP SDK client over stdio | Verified | `test_stdio_server_speaks_to_the_official_sdk_client`, `scripts/smoke_test.py` |
| Streamable HTTP on 127.0.0.1 with bearer token | Verified | `test_http_requires_the_bearer_token`, `test_http_full_session_with_the_sdk_client` |
| Refuses `0.0.0.0` without opt-in and token | Verified | `test_http_refuses_to_listen_on_all_interfaces`, `tests/unit/test_discovery_and_http_security.py` |
| DNS-rebinding protection (foreign Host header) | Verified | `test_http_requires_the_bearer_token` |
| 88 tools: strict schemas, annotations, output schemas | Verified | `tests/protocol/test_inmemory.py` (including a committed schema snapshot); `tests/unit/test_tool_registry.py` pins the exact tool set |
| Characters with a skeleton, ready-made clips and own keyframes; both survive GLB re-import with the same number of clips | Verified on Blender 4.0.2 and bpy 5.x | `tests/blender/test_creation_tools.py`; **not opened in Unity, Unreal or Roblox Studio** |
| A skeleton for a mesh that has none | Verified on a simple figure of boxes | `test_a_mesh_without_bones_gets_a_skeleton`; the fit is an estimate and depends on the model |
| Props, terrain, scattering, maps that repeat with the same seed | Verified | `test_props_terrain_and_scattering`, `test_a_map_is_the_same_for_the_same_seed` |
| Sound effects, looping music, pixel sprites, effect sheets, all without Blender | Verified as files (length, level, pixels) | `tests/unit/test_media.py`; how they sound and look is a matter of taste that no test measures |
| Tool profiles; hidden tools are found, explained and run with the same checks | Verified | `tests/unit/test_profiles_and_planner.py`, `test_forge_serve_speaks_mcp_on_stdio[core]`; that a short list makes a model choose better was not measured |
| `forge schema export` for `openai`, `openai-chat`, `anthropic`, `gemini` | Verified against the types of openai 3.74.1, anthropic 2.24.0 and google-genai 3.12.0; **never sent to a vendor's API** (no account here) | `tests/nonmcp/test_schemas.py` with the `vendor-check` extra |
| `forge schema export --format openapi` is valid OpenAPI 3.1, one operation per tool | Verified | `tests/nonmcp/test_openapi.py` with `openapi-spec-validator` |
| Rule-based pipeline planner recommends only real tools | Verified | `test_the_planner_only_recommends_real_tools` |
| Progress notifications | Verified | `test_tools_work_through_the_protocol_with_progress` |
| Resources (2 + 2 templates) and prompts (2) | Verified | `test_resources_and_prompts_are_exposed`, `test_resources_reflect_real_state` |
| JSON-string arguments tolerated (client quirk) | Verified | `test_json_string_arguments_are_tolerated` |
| `install-config` merges into Claude Desktop config with backup | Verified on temporary files | `tests/unit/test_install_config.py` |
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

## Phase 2: modeling, UV, materials, bake, quality control

| Feature | Status | Proof |
|---|---|---|
| Snapshots, `forge_undo`, restore; a failed edit leaves no undo point; a damaged or foreign snapshot is refused | Verified | `tests/blender/test_snapshots.py` (`test_undo_walks_back_through_edits_and_failed_edits_leave_no_undo_point`, `test_damaged_snapshot_is_refused_and_live_scene_untouched`, `test_restore_never_loads_a_file_that_is_not_the_snapshots_own`) |
| 9 modifier types (bevel, subdivision, mirror, array, solidify, weld, decimate, triangulate, remesh), live stack management, triangle limit enforced before the edit | Verified | `tests/blender/test_modeling_tools.py` (`test_every_modifier_type_bakes_into_the_mesh`, `test_live_modifier_stack_management`, `test_triangle_limit_refuses_before_changing_anything`) |
| Boolean difference / union / intersect (exact and fast solvers): watertight result, undo, rollback when nothing is left | Verified | `test_boolean_difference_cuts_a_watertight_hole_and_undo_restores`, `test_boolean_union_and_intersect`, `test_boolean_that_leaves_nothing_is_rolled_back` |
| Bevel, subdivide, extrude / inset / move / delete faces, bisect, multi-object edits rolled back on failure | Verified | `test_bevel_and_subdivide`, `test_extrude_inset_move_and_delete_faces`, `test_bisect_plane_cuts_and_caps`, `test_multi_object_edit_rolls_back_when_a_later_object_fails` |
| Cleanup (merge duplicates, loose and degenerate geometry, fill holes, normals) with dry run | Verified | `test_cleanup_*` in `test_modeling_tools.py`; `tests/blender/test_meshstats_inprocess.py` |
| Shading, pivots, apply transforms, duplicate / join / separate | Verified | `test_shading_modes`, `test_set_pivot_moves_origin_but_not_geometry`, `test_apply_transforms_bakes_scale_and_rotation`, `test_duplicate_join_and_separate_round_trip` |
| UV generation (smart project, seam unwrap, box, cylinder, sphere), measurement, map management | Verified | `tests/blender/test_uv_tools.py`; `tests/blender/test_uv_inprocess.py` (expected numbers computed by hand from the construction) |
| PBR and procedural materials (13 presets, deterministic seeds), apply modes, texture assignment, inspection, resizing | Verified | `tests/blender/test_material_tools.py`, `tests/blender/test_material_inprocess.py` |
| Texture colour spaces: sRGB for colour, Non-Color for data maps | Verified | `test_uv_material_and_texture_facts_reflect_the_scene` (`tests/blender/test_qc_inprocess.py`) |
| Material previews: non-blank, versioned, inside the project, scene unchanged | Verified | `test_previews_are_versioned_non_blank_files_inside_the_project`, `test_a_preview_does_not_change_the_scene` |
| Material library shared by all projects; tampered entries refused; survives a restart | Verified | `test_a_material_round_trips_through_the_library_into_another_project`, `test_tampered_library_entries_are_refused_and_leave_no_trace`, `test_library_survives_a_new_server_instance` |
| Bake diffuse, normal, AO, roughness, metallic, emission, curvature (Cycles, CPU), optionally from a high-poly source | Verified | `tests/blender/test_bake_tools.py`, `tests/blender/test_bake_inprocess.py` (map contents are measured on the written files) |
| Bake of a legacy material without a node tree | Verified on Blender 4.0.2 only | the matching test skips itself on 5.x, which is the suite's one skip |
| Bake `height` map | Not possible | Cycles has no height bake; the map is not offered ([ROADMAP](ROADMAP.md)) |
| `forge_inspect_mesh`: topology health of the modifier result or of the raw mesh, sizes consistent with the choice | Verified | `test_inspect_mesh_reports_health_and_the_modifier_result` (`tests/blender/test_qc_tools.py`), `test_inspect_mesh_measures_the_modifier_result_or_the_raw_mesh`, `test_raw_size_includes_object_scale_and_placement` (`tests/blender/test_qc_inprocess.py`) |
| QC engine: 44 rules in six categories, five profiles, PASS / WARN / FAIL, crash-isolated rules, deterministic output | Verified | `tests/unit/test_qc_rules.py` (115 tests on synthetic facts, no Blender needed) |
| What the worker measures parses into what the rules read | Verified | `test_the_worker_payload_matches_the_server_fact_models` |
| QC on real scenes: defects found on the right objects, a finished prop passes, the listing is capped but counts are complete | Verified | `test_real_defects_are_found_on_the_right_objects`, `test_a_finished_prop_passes_and_the_verdict_is_stored`, `test_the_listing_is_capped_but_the_counts_are_complete` |
| `auto_fix`: safe repairs only, one snapshot that `forge_undo` reverts, unsafe repairs listed as skipped, then validated again | Verified | `test_auto_fix_bakes_the_scale_inside_one_snapshot_and_undo_reverts_it`, `test_auto_fix_unwraps_an_object_that_has_no_uv_map`, `test_auto_fix_cleans_geometry_in_a_single_call`, `test_a_repair_that_would_be_unsafe_is_reported_as_skipped` |
| `dry_run` stores nothing, changes nothing and creates no project | Verified | `test_dry_run_stores_and_changes_nothing_even_without_a_project` |
| Stored reports: SQLite migration 2 keeps v1 data, `qc_status` on the asset, pruning keeps reports an export references | Verified | `tests/unit/test_qc_store.py` |
| Report files: identical files reused, a differing file is never overwritten without `overwrite=true`, a report of another project is not readable | Verified | `test_report_files_are_written_reused_and_never_clobbered`, `test_a_report_of_another_project_is_not_readable` |
| An export records the QC report that matches it and warns when the latest report is stale; recorded exports are checked by the export rules | Verified | `test_an_export_records_the_matching_report_and_flags_a_stale_one` |
| `forge_validate_scale`: class ranges in metres, unit-mistake hints, pivot, read-only | Verified | `test_validate_scale_catches_a_unit_mistake_and_stores_nothing`, `test_validate_scale_checks_the_pivot_and_sees_unapplied_scale` |
| QC profile thresholds (`generic`, `game_mobile`, `game_desktop`, `web_gltf`, `print_3d`) | Heuristic starting values | not engine limits; engine-specific profiles are Phase 3 and must cite the engine documentation |
| Self-intersection and UV-overlap checks | Heuristic | bounded by triangle caps and the measuring resolution; a skipped check is reported, never passed silently |
| Mutation checks of the QC service (overwrite guard, path policy, dry run, project isolation, export link, snapshot) | Run by hand, not part of the suite | each deliberate breakage made a named test fail; the files were restored afterwards |
| **Phase 2 gate**: a prop with a boolean cutout, bevelled edges, UVs and a PBR material; QC returns a stored report with saved JSON and Markdown; the GLB round trip passes and the export history records the report | Verified | `scripts/smoke_test.py` over real MCP stdio, run by `tests/e2e/test_smoke_script.py` on both launchers; also run from a wheel installed in a clean venv outside the repo (binary launcher) |

## AI clients

"Real program" means the vendor's own program ran against our entry, on Linux, on 2026-12-21. Details per client:
[clients/README.md](clients/README.md).

| Client | Status | Proof |
|---|---|---|
| Claude Code (user and project files) | Verified, real program 2.1.354 connects | `test_claude_code_connects_updates_and_disconnects` |
| Gemini CLI (user and project files) | Verified, real program 0.74.1 connects | `test_gemini_cli_connects` |
| Codex CLI | Verified: real program 0.179.0 reads the entry; a session starting the server was not tried | `test_codex_cli_reads_the_entry` |
| VS Code | Format verified: real program 1.151.1 writes the same file; starting the server in the editor was not tried | manual run of `code --add-mcp` in an empty profile |
| Claude Desktop | Format verified from documents and programs; **the application was never run** | `docs/clients/README.md`, `test_user_paths_per_system` |
| Cursor, Windsurf | Implemented, **UNVERIFIED**; needs `--allow-unverified` | only a third party's reader was seen |
| ChatGPT | The gateway has the OAuth login it needs; guided steps are planned; **never tried with ChatGPT** | |
| All of them on macOS and Windows | Implemented, unverified | our side (paths, editing, handshake) is tested on GitHub's macOS and Windows runners; the clients themselves ran only on Linux |

| Feature | Status | Proof |
|---|---|---|
| Only our entry changes; comments, layout, line ends, byte-order mark kept; idempotent | Verified | property tests in `tests/clients/test_editors.py`, `test_the_whole_life_of_a_connection` |
| Backup with the same permissions, symlinks kept, restore, refusal of broken files | Verified on Linux and macOS | `test_permissions_and_symlinks_are_kept_and_backups_are_private`, `test_a_file_that_cannot_be_read_is_never_touched` |
| Real `initialize` + `tools/list` before anything is written | Verified | `tests/clients/test_handshake.py`, `test_nothing_is_written_when_the_server_does_not_answer` |
| Other programs' secrets hidden in the difference | Verified for common names and token shapes | `test_the_diff_never_shows_other_programs_secrets` |
| Third-party adapters through entry points | Verified | `test_plugins_can_add_clients_but_not_replace_or_break_ours` |

## Forge Studio

"Stand-in" means a local server or program written for the tests from the vendor's documentation. **No real Claude or ChatGPT
account was ever used**, and no real Supabase project or Discord server.

| Feature | Status | Proof |
|---|---|---|
| The page in Chromium: connect, ask, permission, object list, export, reload | Verified with stand-ins and a real Blender | `tests/studio/test_page.py` |
| Claude, ChatGPT, both and team runs; stop, step and token limits; permission before risky tools | Verified with stand-ins | `tests/studio/test_talking.py`, `tests/studio/test_working.py` |
| Claude through Claude Code | The real program 2.1.354 (Linux) drove our tools against a stand-in of Anthropic's API; **UNVERIFIED** with a real plan | manual run, `tests/studio/test_accounts.py` |
| Sign in with ChatGPT | **UNVERIFIED** with OpenAI; written from its documentation, tested against a stand-in that signs real tokens | `tests/studio/test_accounts.py` |
| Anthropic and OpenAI API keys | **UNVERIFIED** with the vendors; the official SDKs talk to stand-ins | `tests/studio/test_talking.py` |
| Files in a conversation: kinds, limits, names, pictures to all four kinds of connection, models that take no pictures, opening and showing in the folder | Verified with stand-ins; the file window of Windows and macOS itself is **UNVERIFIED** | `tests/studio/test_attachments.py`, `tests/studio/test_page.py` |
| Roblox files (`.rbxm`, `.rbxmx`): tree and scripts | Verified with files that Lune wrote; **no file from Roblox Studio itself** was at hand | `tests/unit/test_roblox_files.py` |
| Into the open game: the plugin, scripts by a Rojo project, screens, maps, parts, models, taking back | The plugin's own code runs in Lune against the real app; **UNVERIFIED** in Roblox Studio | `tests/studio/test_studio_link.py`, `tests/studio/test_roblox_page.py`, `tests/unit/test_into_roblox.py` |
| Uploads to Roblox with a key or a sign-in: limits, moderation, refusals, lost answers | Verified with a stand-in written from Roblox's documentation; **UNVERIFIED** with Roblox | `tests/studio/test_roblox.py` |
| Moments out of a video from outside | Verified on Blender 4.0.2 and bpy 5.x | `tests/blender/test_video_tools.py` |
| Local access control: one-time address, cookie, Host, Origin, content security policy | Verified | `tests/studio/test_server.py` |
| Sign-in with Discord: PKCE, cancelled, expired, five days without internet, banned, joining the server with a role | Verified with stand-ins of Supabase Auth and Discord, a real PostgreSQL and PostgREST, and the real function in Deno; **UNVERIFIED** with the real services | `tests/cloud/test_sign_in.py` |
| The rules of the database: roles, drafts, reports, mute and ban, limits, storage | Verified on a real PostgreSQL 16 with PostgREST; **not yet applied to a real Supabase project** | `tests/cloud/test_rules.py` |
| Marketplace and moderation, also in Chromium: offer, check, publish, take, like, comment, report, hide, mute, ban, log, limits | Verified in the same way; Supabase's storage is a stand-in | `tests/cloud/test_market.py`, `tests/cloud/test_market_page.py` |
| Ending old versions: the page that asks for the update, offline too, what is open goes on, no version that nobody can get | Verified in the same way, with a stand-in of GitHub's answer; **no second version exists yet** to try it with | `tests/cloud/test_sign_in.py`, `tests/cloud/test_market.py`, `tests/cloud/test_market_page.py` |
| The kit of the skill "Roblox: trailers": check, preview, a whole draft with sound | Two of its examples made on Linux by hand; **not run on Windows or macOS** | manual run; `tests/studio/test_folders.py` proves that an agent copies it complete |
| The native window (`pywebview`) | Opens, brings WebView2 and ends the program on GitHub's Windows runners; not tried on macOS and Linux, where the browser is the tested way | `.github/workflows/windows.yml` |

## Remote gateway

| Feature | Status | Proof |
|---|---|---|
| Every path except `/healthz` needs a token; other credentials and tokens in the address are refused | Verified | `tests/gateway/test_security.py` |
| Host and Origin checks, body limit, rate limits, wrong tokens never lock out the right one, invented `X-Forwarded-For` ignored | Verified | same file |
| Tokens stored as digests; a replaced token stops at once; sessions cannot be shared between clients | Verified | same file, `tests/gateway/test_parts.py` |
| Audit log: who, what, outcome; no arguments or tokens; cannot be forged; rotates | Verified | same files |
| MCP through the official SDK client; REST door; served OpenAPI document is valid | Verified | `tests/gateway/test_rest_and_mcp.py` |
| `forge gateway` commands, opt-in for exposure, clean stop by command and signal | Verified on Linux | `tests/cli/test_gateway.py` |
| OAuth login: discovery, registration, PKCE, login page, tokens | Verified with the official MCP SDK client on this machine | `test_the_official_client_finds_its_way_and_logs_in` |
| OAuth abuse: foreign redirects, guessed or reused codes, replayed refresh tokens, other addresses, scripts in names, floods of registrations | Verified | `tests/gateway/test_oauth.py` |
| The login page in a real browser: wrong code, right code, way back to the client | Verified by hand in Chromium on Linux, 2026-12-21 | headers and form also in `tests/gateway/test_oauth.py` |
| Tunnels with `cloudflared`, `tailscale`, `ngrok` | Implemented, **UNVERIFIED** | written from source code (for ngrok: pyngrok's), tested with stand-ins; no real tunnel was opened |
| Behind a real reverse proxy with TLS | **UNVERIFIED** | only the Host header of one was tested |

## The `forge` command

| Feature | Status | Proof |
|---|---|---|
| `init`, `doctor`, `version`, `config`, `tools`, `call`, `theme`, `completion`, bare `forge` | Verified on Linux; without Blender also on macOS and Windows runners | `tests/cli/test_commands.py`; with real Blender on both launchers: `test_calls_build_one_scene_across_processes`, `test_doctor_starts_a_real_worker` |
| `forge serve` answers a real MCP client over stdio | Verified | `test_forge_serve_speaks_mcp_on_stdio` |
| `--json`: one document, stable envelope, on every command; documented exit codes | Verified | `test_json_is_one_document_with_the_stable_envelope`, `test_errors_have_a_code_a_hint_and_an_exit_code`, `test_exit_code_table_is_documented` |
| Colour, `NO_COLOR`, `FORCE_COLOR`, dumb terminals, pipes, ASCII fallback, `--plain` | Verified by rule tests and in a Linux pseudo-terminal | `tests/cli/test_terminal.py`, `test_a_real_terminal_gets_the_banner_colour_and_prompts` |
| Real Windows Terminal, PowerShell, cmd, macOS Terminal, iTerm2 | Implemented, unverified | none of them is available here |
| Theme contrast (4.5:1 text, 7:1 high-contrast) | Verified | `test_every_builtin_theme_is_complete_and_readable` |
| Shell completion in bash | Verified in a real bash | `test_completion_answers_in_a_real_bash` |
| Shell completion in zsh, fish, PowerShell | Generated, unverified | none of these shells is available here |
| `config set` / `init` / `doctor --fix`: validated, backed up, idempotent, secrets refused | Verified | `test_config_set_validates_backs_up_and_is_idempotent`, `test_doctor_fix_repairs_only_stale_settings` |

Start-up time, measured on 2026-12-21 on the 4-core Linux development container from an installed wheel
(15 runs each, median / slowest): `forge --version` 28 / 32 ms, `forge version` 319 / 505 ms, `forge --help`
284 / 348 ms, `forge tools list` 524 / 716 ms, `forge --json config list` 281 / 391 ms. Packaged executables will need their own numbers.

## Not implemented yet (deliberately absent from the tool list)

Optimisation (decimate chains, LOD, `forge_suggest_optimizations`), game-engine export profiles,
AI generation of 3D models, the dashboard in the terminal, and the Phase 2 leftovers listed in [ROADMAP](ROADMAP.md).
