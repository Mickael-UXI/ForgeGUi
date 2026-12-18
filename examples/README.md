# Example prompts

Things you can ask Claude today (Phase 1). Each prompt lists the tools Claude is expected to call.

> **Honesty note.** These prompts were **not** run through a real Claude model during development.
> What *was* run, for real, is the equivalent tool-call sequence: prompt 1 is exactly
> `scripts/smoke_test.py` (verified on both launchers), and every tool used below is covered by
> `tests/blender`. How well a given client/model chains the calls is not something this repository
> can promise. More prompts will be added as the roadmap phases land; none will describe a tool that
> does not exist.

| # | Prompt | Tools |
|---|---|---|
| 1 | "Create a red cube and a blue sphere next to it, render a preview, then export the scene as GLB." | `forge_create_3d_object` x2, `forge_render_preview`, `forge_export_asset` |
| 2 | "Check that Blender works on this machine and tell me which version and launcher is used." | `forge_server_info`, `forge_check_blender` |
| 3 | "Start a project called 'Garden props' and add a 2 m tall cylinder with its base on the ground." | `forge_create_project`, `forge_create_3d_object` (`pivot: bottom`) |
| 4 | "Make a torus 1 m wide, color it metallic gold-ish, and render it from the top." | `forge_create_3d_object` (`metallic`, `color`), `forge_render_preview` (`view: top`) |
| 5 | "Put the sphere 3 m to the right and rotate the cube 45 degrees around Z, then show me the scene." | `forge_transform_object`, `forge_render_preview` |
| 6 | "How many triangles does my scene have, and how big is each object?" | `forge_inspect_scene` |
| 7 | "Delete the sphere, but show me what would be removed first." | `forge_delete_object` (`dry_run: true`, then real) |
| 8 | "Export just the cube as OBJ and FBX." | `forge_export_asset` (`objects: [...]`, `format` twice) |
| 9 | "Export the scene as GLB, then tell me the file path, size, hash and whether the re-import matched." | `forge_export_asset` |
| 10 | "Save the project, then list my projects and assets." | `forge_save_project`, `forge_list_projects`, `forge_list_assets` |
| 11 | "Render a 2048x2048 preview with lots of samples, and let me check progress." | `forge_render_preview` (`wait: false`), `forge_get_job_status` |
| 12 | "That render is taking too long, cancel it." | `forge_list_jobs`, `forge_cancel_job` |
| 13 | "Make a 3-turn helix and a ring and arrange them as a simple spring toy." | `forge_create_3d_object` (`curve_helix`, `curve_ring`), `forge_transform_object` |
| 14 | "Write the word 'FORGE' as 3D text, 0.2 m deep, and export it as GLB." | `forge_create_3d_object` (`text`), `forge_export_asset` |

## Client config

[`claude_desktop_config.example.json`](claude_desktop_config.example.json) is what
`forge-studio-mcp install-config` produces (with your own absolute paths). Prefer the command: it merges
into the existing file and makes a backup.
