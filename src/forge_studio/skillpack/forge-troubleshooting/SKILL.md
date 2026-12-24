---
name: forge-troubleshooting
description: "Finds out why Forge fails and gives the next step: Blender missing, worker crashed, a call refused, slow or black renders, lost objects. Use when a tool answers with an error code, something hangs, or a person says that it does not work. Do not use for faults of the model such as bad UVs; the quality skill does that."
license: Part of Forge Studio, see its LICENSE
metadata:
  version: "1.0.0"
  area: start
---

# When something fails

Every refusal has a code, a message and a hint. The hint is usually the answer. Read it before you guess.

## Procedure

1. Read `code` and `hint` of the error. Look at the table.
2. Is it the call? Compare your arguments with `forge_explain_tool`. Names are exact, also in upper and lower case.
3. Is it Blender? `forge_check_blender` with `start_worker: true`.
4. Is something still running? `forge_list_jobs`. Cancel with `forge_cancel_job` what nobody waits for.
5. Is something lost? `forge_list_snapshots`, then `forge_restore_snapshot`. The state before it is kept.
6. Try the same call once more at most. A second identical failure means that something has to change.
7. Still stuck: give the person the code, the correlation id and what you tried. Do not go on as if it had worked.

## Codes

| Code | Meaning | Next step |
|---|---|---|
| `BLENDER_NOT_FOUND` | No Blender on this computer | The person installs Blender 4.2 or newer from blender.org |
| `WORKER_START_FAILED` | Blender started and gave up | `forge doctor` in a terminal |
| `WORKER_CRASHED` | Blender ended in the middle | It restarts from the last save; check the scene |
| `OBJECT_NOT_FOUND` | Name does not exist | `forge_inspect_scene`, take the exact name |
| `UV_MISSING` | The tool needs UVs | `forge_generate_uv` |
| `MATERIAL_EXISTS` | Name is taken | Another name, or `overwrite` after asking |
| `FILE_EXISTS` | Nothing is overwritten unasked | Another name |
| `PATH_NOT_ALLOWED` | Outside the allowed folders | Use paths that tools returned |
| `LIMIT_EXCEEDED` | Too many triangles, pixels or objects | Smaller numbers |
| `UNSUPPORTED_FORMAT` | This Blender cannot write it | `glb` |
| `SNAPSHOT_NOT_FOUND` | No undo point; `forge_undo` covers edits, not deletions | `forge_list_snapshots`, then `forge_restore_snapshot`; if there is none, say so |
| `INTERNAL_ERROR` | A fault in Forge | Report it with the correlation id |

## Without a code

| Sign | Cause |
|---|---|
| Render "running" | It takes longer than the call waits; look at the job |
| Black render | Faces turned inside out, or no light reaches it |
| Two objects at one place | The same call was sent twice |
| Object invisible | Scaled to zero, or far from the centre: `forge_inspect_scene` |

## A run that works

These calls run in this order in a new project. Change names and numbers, keep the order.

```json
[
  {"tool": "forge_check_blender", "arguments": {"start_worker": true}},
  {"tool": "forge_create_prop", "arguments": {"kind": "crate", "name": "Crate"}},
  {"tool": "forge_snapshot", "arguments": {"name": "before"}},
  {"tool": "forge_delete_object", "arguments": {"names": ["Crate"]}},
  {"tool": "forge_restore_snapshot", "arguments": {"snapshot": "before"}},
  {"tool": "forge_inspect_scene", "arguments": {}},
  {"tool": "forge_list_snapshots", "arguments": {}},
  {"tool": "forge_list_jobs", "arguments": {}}
]
```

## Done means

- The call that failed works now, or the person knows exactly what is missing.
- Nothing half-made is left in the scene.

## Do not

- Do not repeat a failing call in a loop.
- Do not delete a project to repair it.
- Do not turn a missing feature into "almost done".
- Do not ask the person to switch off a protection.

## Examples

**`OBJECT_NOT_FOUND: crate`.** The scene has `Crate`. Use that name.

**"Everything is gone."** `forge_list_projects`: another project was opened. `forge_open_project` brings it back.

**Two crashes at the same call.** A remesh with 1 mm on a 20 m terrain. Take 10 cm, and say why the first number could not work.

## Changes

- 1.0.0: first version.
