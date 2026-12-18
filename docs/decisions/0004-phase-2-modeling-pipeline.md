# ADR 0004: Phase 2 modeling pipeline decisions

- Status: accepted (Phase 2)

## Snapshots and undo

Edits that rewrite geometry take an automatic snapshot first (`snapshots/<id>/scene.blend` plus
metadata); `forge_undo` restores the newest one. A snapshot of an edit that failed is dropped, because
keeping it would make undo restore a scene that never changed. Edits that touch several objects one
after another (cleanup, UV generation, auto-fix) run with rollback: a failure half-way restores the
scene from the snapshot. Automatic snapshots are pruned; manual ones are not.

## Materials

Materials created by the tools carry a fake user so they survive in the file while no object uses
them; "users" in reports counts real users only. Texture colour spaces follow the spec: sRGB for colour
and emission, Non-Color for data maps (roughness, metallic, normal, AO). The material library lives
under `$FORGE_HOME/library/materials/<name>/` as `material.json` plus its texture files; a
material graph containing group or script nodes cannot be stored and is refused with a reason.

## Baking

Cycles on the CPU only. Maps Blender cannot bake directly (diffuse colour, metallic, curvature) are
baked through a temporary Emission shader that shows the value; the temporary nodes, slots and render
settings are restored afterwards, also when the bake fails. Blender's own *Diffuse* and *Roughness* passes are not used: they
do not return the Principled inputs on the versions tested. The numbers of every written map are
measured from the file, never assumed. A `height` map is **not** offered because Cycles has no
height bake; it is listed in the roadmap.

## Export link

An export records the QC report of its asset when that report covers the same objects and the same
triangle count; otherwise the export succeeds with a warning that the latest report is out of date.
