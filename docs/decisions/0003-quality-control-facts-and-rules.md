# ADR 0003: quality control measures in Blender and judges in Python

- Status: accepted (Phase 2)

## Context

Phase 2 needs a QC engine: rules with an id, a severity and a description, findings with indices and
suggested fixes, a PASS / WARN / FAIL status stored with the asset, profile-aware thresholds, and safe
automatic repairs. The rules must be testable without Blender (CI has a job with no Blender at all),
and a threshold change must not require a new worker command.

## Decision

1. **The worker only measures.** `qc.collect` (per object: topology health of the evaluated mesh,
   transforms, pivot offsets, UV metrics, material and texture references) and `inspect.mesh` return
   numbers and never a verdict. Missing measurements are `null`, not zero, so a rule whose input
   was not measured is skipped instead of passing by accident.
2. **The server judges.** `forge_studio/qc/` holds 44 rules registered with
   `@rule(id, category, severity, description, fix_tools, autofix)`. They are plain functions over
   Pydantic fact models, unit-tested on synthetic facts (`tests/unit/test_qc_rules.py`). A
   `contract` test parses real worker output into the same models (`tests/blender/test_qc_inprocess.py`).
3. **Profiles pin severities, they do not change measurements.** A profile can raise, lower or
   switch off a rule and set budgets (triangles, texture size, UV margin). `generic`, `game_mobile`,
   `game_desktop`, `web_gltf` and `print_3d` are heuristic starting points. They are not
   engine limits; Roblox, Unity and Unreal profiles belong to Phase 3, where each value must cite the
   engine's documentation.
4. **Status** is FAIL with any error or blocker, WARN with any warning, PASS otherwise; `info` never
   fails an asset. A rule that crashes becomes an error finding (a bug is never silently dropped).
5. **Repairs are a short, ordered plan.** `auto_fix` can bake transforms, merge duplicate vertices,
   delete loose and zero-area geometry, recalculate normals and unwrap objects that have no UV map.
   It never decimates, fills holes, renames or re-unwraps an existing map, and refuses (with a
   reason) when a modifier, shape key or inherited negative scale makes a repair unsafe. The steps
   run through the same modeling tools as a manual edit, inside one snapshot, so one `forge_undo`
   reverts the whole run. The scene is measured again and the stored report describes the repaired
   scene.
6. **Storage.** Reports are rows in `qc_reports` (migration 2), capped at 500 findings each, with the
   newest 100 per project kept (a report an export points at is never pruned). Files under
   `<project>/reports/` are written only by `forge_qc_report`, never overwritten unless asked.

## Consequences

- Adding or tuning a rule is a Python change with a unit test; the worker does not change.
- Measuring is paid once per call; heavy checks (self-intersections, UV overlap) are bounded by caps
  and reported as "not measured" when skipped.
- QC output is a measurement, not a guarantee: nothing here claims an engine will accept the asset.
