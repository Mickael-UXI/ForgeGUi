"""Quality-control tools: mesh inspection, asset validation, stored reports, scale checks."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.qc import (
    InspectMeshData,
    InspectMeshInput,
    QcReportData,
    QcReportInput,
    ValidateAssetData,
    ValidateAssetInput,
    ValidateScaleData,
    ValidateScaleInput,
)
from forge_studio.qc.report import Status
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool

_MAX_FIX_HINTS = 3


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _counts_text(data: ValidateAssetData) -> str:
    c = data.counts
    parts = [
        _plural(n, label)
        for n, label in ((c.blocker, "blocker"), (c.error, "error"), (c.warning, "warning"))
        if n
    ]
    if c.info:
        parts.append(f"{c.info} info")
    return ", ".join(parts) or "no findings"


@forge_tool(
    name="forge_inspect_mesh",
    title="Inspect mesh health",
    group="inspection",
    what=(
        "Measures the geometry health of mesh objects without changing anything: vertex, edge, "
        "face, triangle, quad and n-gon counts, open (boundary) edges, non-manifold edges and "
        "vertices, loose vertices and edges, duplicate vertices, zero-area faces, faces with "
        "inconsistent or inverted normals, whether the mesh is closed, and (heuristic) faces that "
        "pass through each other. By default it measures the modifier result, which is what an "
        "exporter writes. Procedural measurement, no AI."
    ),
    when="To diagnose a model before editing or exporting, or to see exactly which faces and edges are wrong (capped index lists). Use forge_validate_asset instead for a pass/fail verdict against a profile.",
    returns="Per object: modifier count, dimensions and world bounds in metres, and a health block with counts and capped lists of the offending vertex, edge and face indices.",
    input_model=InspectMeshInput,
    data_model=InspectMeshData,
    hints=ToolHints(read_only=True, idempotent=True),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"objects": ["Crate"], "evaluated": True, "check_self_intersections": True},
)  # fmt: skip
async def inspect_mesh(
    app: AppContext, params: InspectMeshInput, ctx: ToolCallContext
) -> ToolOutput[InspectMeshData]:
    data, warnings = await app.qc.inspect_mesh(params)
    open_borders = [r.object for r in data.results if r.health.boundary_edges]
    non_manifold = [r.object for r in data.results if r.health.non_manifold_edges]
    summary = f"Measured {_plural(len(data.results), 'mesh object')}"
    if open_borders or non_manifold:
        bad = sorted(set(open_borders) | set(non_manifold))
        summary += f"; open or non-manifold geometry on {', '.join(bad[:5])}."
    else:
        summary += "; no open or non-manifold edges."
    return ToolOutput(
        summary=summary,
        data=data,
        warnings=warnings,
        next_steps=["forge_validate_asset", "forge_cleanup_mesh", "forge_inspect_uv"],
    )


@forge_tool(
    name="forge_validate_asset",
    title="Validate asset (QC)",
    group="qc",
    what=(
        "Runs the quality-control rules over mesh objects and returns a PASS / WARN / FAIL "
        "verdict with severity counts and findings (blocker, error, warning, info). Rules cover "
        "geometry (non-manifold and open edges, loose and duplicate vertices, zero-area faces, "
        "flipped normals, n-gons, triangle budget, self-intersections, unapplied modifiers), "
        "scale and pivot, UVs (missing, overlap, stretch, texel density, margins), materials and "
        "textures (missing files, colour spaces, sizes), naming, and the recorded exports of the "
        "asset. A profile sets the thresholds: generic, game_mobile, game_desktop, web_gltf or "
        "print_3d; these are heuristic starting points, not engine limits. With auto_fix=true "
        "only safe repairs are applied (bake scale and rotation, merge duplicate vertices, "
        "delete loose and zero-area geometry, recalculate normals, unwrap objects without UVs) "
        "and the scene is validated again. The verdict is stored with the project (and as the "
        "asset's qc_status when `asset` is given). Procedural rules, no AI."
    ),
    when="After modeling, UV-mapping and texturing, and before forge_export_asset. Use dry_run=true to preview what auto_fix would change. Rules that need data an object lacks (for example UV metrics on an object without UVs) are skipped and listed, never silently passed.",
    returns="Overall status, severity counts, per-object status, the most serious findings (each with message, measured details, capped indices and suggested fix tools), the stored report id, and with auto_fix what was applied, skipped and failed plus a snapshot id for forge_undo.",
    input_model=ValidateAssetInput,
    data_model=ValidateAssetData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={
        "objects": ["Crate"],
        "asset": "Crate",
        "profile": "game_mobile",
        "asset_class": "prop_medium",
        "expected_pivot": "bottom",
        "auto_fix": False,
    },
)  # fmt: skip
async def validate_asset(
    app: AppContext, params: ValidateAssetInput, ctx: ToolCallContext
) -> ToolOutput[ValidateAssetData]:
    data, warnings = await app.qc.validate(params)
    summary = (
        f"QC {data.status.value} ({data.profile} profile): {_counts_text(data)} "
        f"across {_plural(data.stats.objects, 'object')}, {data.stats.triangles} triangles."
    )
    fixes = data.fixes
    if fixes is not None:
        if fixes.dry_run:
            summary += f" Auto-fix would run {_plural(len(fixes.planned), 'step')}."
        elif fixes.changed:
            summary += (
                f" Auto-fix applied {_plural(len(fixes.applied), 'step')}"
                f" (was {fixes.before_status.value}, now {data.status.value})."
            )
        elif fixes.failed:
            summary += " Auto-fix failed; nothing was changed."
        else:
            summary += " Auto-fix found nothing it can repair safely."
    elif data.status is not Status.PASS and any(f.autofix for f in data.findings):
        summary += " Some findings are auto-fixable: run again with auto_fix=true."

    steps: list[str] = []
    for finding in data.findings:
        for tool in finding.suggested_fix_tools:
            if tool not in steps and len(steps) < _MAX_FIX_HINTS:
                steps.append(tool)
    if data.stored:
        steps.append("forge_qc_report")
    if fixes is not None and fixes.snapshot_id:
        steps.append("forge_undo")
    if data.status is not Status.FAIL:
        steps.append("forge_export_asset")
    return ToolOutput(summary=summary, data=data, warnings=warnings, next_steps=steps)


@forge_tool(
    name="forge_qc_report",
    title="Get QC report",
    group="qc",
    what=(
        "Returns a stored quality-control report as JSON, Markdown or both, and writes the full "
        "report to <project>/reports/qc_<id>.json and .md. An identical existing file is reused; "
        "a different file with the same name is kept and the new report gets a numbered name "
        "unless overwrite=true. The response lists up to max_findings findings; the files hold "
        "every stored finding. Reads the project database, no AI."
    ),
    when="To hand a verdict to a person or a pipeline, attach it to a review, or re-read an earlier report. Run forge_validate_asset first (without dry_run) to create a report.",
    returns="Report id, status, counts, the JSON report and/or Markdown text (findings capped), and the written file paths as artifacts.",
    input_model=QcReportInput,
    data_model=QcReportData,
    hints=ToolHints(idempotent=True),
    engine="procedural",
    requires_blender=False,
    example={"asset": "Crate", "format": "both", "save": True},
)  # fmt: skip
async def qc_report(
    app: AppContext, params: QcReportInput, ctx: ToolCallContext
) -> ToolOutput[QcReportData]:
    data, artifacts, warnings = await app.qc.report(params)
    where = f" Saved {', '.join(data.files)}." if data.files else ""
    return ToolOutput(
        summary=(
            f"QC report {data.report_id}: {data.status.value}, "
            f"{_plural(data.findings_total, 'finding')} ({data.profile} profile).{where}"
        ),
        data=data,
        warnings=warnings,
        artifacts=artifacts,
        next_steps=["forge_validate_asset", "forge_export_asset"],
    )


@forge_tool(
    name="forge_validate_scale",
    title="Validate scale and pivot",
    group="qc",
    what=(
        "Checks the real-world size of mesh objects against the usual range of an asset class "
        "(prop_small, furniture, character_humanoid, vehicle_car, building, tree, rock and more), "
        "in metres. It reports the combined size, flags likely unit mistakes (centimetres, "
        "millimetres or inches exported as metres, and the reverse) and checks unapplied scale or "
        "rotation, negative scale, tiny or huge dimensions, and optionally where the pivot sits. "
        "The class ranges are deliberately wide sanity ranges, not design targets. Nothing is "
        "stored and nothing is changed. Procedural, no AI."
    ),
    when="Right after importing or generating a model, to catch a wrong unit scale before textures, UVs and export; or to confirm a character or prop will be the expected size in an engine.",
    returns="The expected [min, max] metres for the class, the measured combined size, whether it is within range, per-object dimensions, scale and rotation, and scale findings with suggested fix tools.",
    input_model=ValidateScaleInput,
    data_model=ValidateScaleData,
    hints=ToolHints(read_only=True, idempotent=True),
    engine="procedural",
    requires_blender=True,
    units=True,
    example={"objects": ["Crate"], "asset_class": "prop_medium", "expected_pivot": "bottom"},
)  # fmt: skip
async def validate_scale(
    app: AppContext, params: ValidateScaleInput, ctx: ToolCallContext
) -> ToolOutput[ValidateScaleData]:
    data, warnings = await app.qc.validate_scale(params)
    if data.largest_extent_m is None:
        size = "could not be measured"
    else:
        lo, hi = data.expected_range_m
        verdict = "within" if data.within_range else "outside"
        size = f"is {data.largest_extent_m:.3g} m, {verdict} the {lo:g} to {hi:g} m range"
    return ToolOutput(
        summary=(
            f"Largest extent {size} for {data.asset_class}; scale check {data.status.value} "
            f"({_plural(len(data.findings), 'finding')})."
        ),
        data=data,
        warnings=warnings,
        next_steps=["forge_apply_transforms", "forge_set_pivot", "forge_validate_asset"],
    )
