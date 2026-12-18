"""Quality control: measure in Blender, judge in Python, optionally repair, store the verdict.

The Blender worker only *measures* (``qc.collect`` / ``inspect.mesh``); every rule lives in the
pure-Python ``forge_studio.qc`` package. That keeps the rules unit-testable without Blender and
means a rule change never needs a new worker command.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from forge_studio.backends.base import BlenderBackend
from forge_studio.errors import ForgeError, QcReportNotFound, ValidationFailed
from forge_studio.models.common import Artifact
from forge_studio.models.modeling import ApplyTransformsInput, CleanupInput
from forge_studio.models.project import AssetRecord, ExportRecord, ProjectRecord, QcReportRecord
from forge_studio.models.qc import (
    AutoFixResult,
    FixApplied,
    FixFailed,
    FixSkipped,
    InspectMeshData,
    InspectMeshInput,
    MeshInspection,
    QcReportData,
    QcReportInput,
    ReportFormat,
    ScaleObject,
    ValidateAssetData,
    ValidateAssetInput,
    ValidateScaleData,
    ValidateScaleInput,
)
from forge_studio.models.uv import GenerateUVInput
from forge_studio.projects.store import Store
from forge_studio.qc import AssetFacts, QcOptions, QcProfile, QcReport, get_profile, run_qc
from forge_studio.qc.autofix import MERGE_DISTANCE_M, FixStep, plan_fixes
from forge_studio.qc.facts import ExportFacts
from forge_studio.qc.report import Category, FixKind, render_markdown
from forge_studio.qc.rules import union_extent
from forge_studio.qc.scale import class_range
from forge_studio.security.paths import (
    PathPolicy,
    atomic_write_text,
    sanitize_filename,
    sha256_file,
    versioned_path,
)
from forge_studio.services.modeling_service import ModelingService
from forge_studio.services.project_service import ProjectService
from forge_studio.services.uv_service import UVService

EXPORTS_CHECKED = 5  # newest exports of the asset that the export rules look at
REPORTS_DIR = "reports"


def _export_facts(policy: PathPolicy, records: list[ExportRecord]) -> list[ExportFacts]:
    """What the database says about each export, plus what the disk says right now.

    Blocking file access, so callers run it in a thread. A recorded path that the path policy no
    longer allows is neither reported missing nor hashed: the rules make no claim about a file we
    must not look at.
    """
    facts: list[ExportFacts] = []
    for record in records:
        exists, current, size = True, None, record.size_bytes
        try:
            resolved = policy.resolve(record.path)
        except ForgeError:
            resolved = None
        if resolved is not None:
            exists = resolved.is_file()
            if exists:
                current = sha256_file(resolved)
                size = resolved.stat().st_size
        facts.append(
            ExportFacts(
                id=record.id,
                path=record.path,
                format=record.format,
                size_bytes=size,
                sha256=record.sha256,
                exists=exists,
                current_sha256=current,
                roundtrip=record.roundtrip,
                created_at=record.created_at,
            )
        )
    return facts


def _write_report_file(path: Path, text: str, *, overwrite: bool) -> Path:
    """Write ``text`` to ``path`` (or a numbered sibling), reusing an identical existing file."""
    data = text.encode("utf-8")
    if path.exists():
        if path.is_file() and path.stat().st_size == len(data) and path.read_bytes() == data:
            return path
        if not overwrite:
            path = versioned_path(path)
    atomic_write_text(path, text, overwrite=overwrite)
    return path


def _artifact(path: Path, kind: str) -> Artifact:
    return Artifact(
        path=str(path), kind=kind, size_bytes=path.stat().st_size, sha256=sha256_file(path)
    )


def _step_objects(step: FixStep) -> list[str]:
    return list(step.objects)


class QcService:
    def __init__(
        self,
        backend: BlenderBackend,
        projects: ProjectService,
        modeling: ModelingService,
        uv: UVService,
        store: Store,
        policy: PathPolicy,
    ) -> None:
        self.backend = backend
        self.projects = projects
        self.modeling = modeling
        self.uv = uv
        self.store = store
        self.policy = policy

    # --- forge_inspect_mesh -----------------------------------------------------------------

    async def inspect_mesh(self, params: InspectMeshInput) -> tuple[InspectMeshData, list[str]]:
        result = await self.backend.execute(
            "inspect.mesh",
            {
                "objects": params.objects,
                "evaluated": params.evaluated,
                "check_intersections": params.check_self_intersections,
            },
        )
        data = InspectMeshData(
            results=[MeshInspection.model_validate(r) for r in result.data["results"]]
        )
        return data, list(result.warnings)

    # --- measuring --------------------------------------------------------------------------

    async def _collect(
        self,
        objects: list[str] | None,
        *,
        profile: QcProfile,
        texture_size: int,
        check_intersections: bool,
        timeout_s: float,
        asset_name: str | None,
        exports: list[ExportFacts],
    ) -> AssetFacts:
        result = await self.backend.execute(
            "qc.collect",
            {
                "objects": objects,
                "texture_size": texture_size,
                "margin_px": profile.uv_margin_px,
                "check_intersections": check_intersections,
            },
            timeout_s=timeout_s,
        )
        facts = AssetFacts.model_validate(
            {**result.data, "asset_name": asset_name, "exports": exports}
        )
        if not facts.objects:
            raise ValidationFailed(
                "There is nothing to validate: the scene has no mesh objects.",
                hint="Create objects with forge_create_3d_object, or import a model first.",
            )
        return facts

    # --- forge_validate_asset ---------------------------------------------------------------

    async def validate(self, params: ValidateAssetInput) -> tuple[ValidateAssetData, list[str]]:
        warnings: list[str] = []
        project: ProjectRecord | None
        if params.dry_run:
            project = self.projects.active  # a dry run must not create a project
        else:
            project, auto_created = await self.projects.ensure_active()
            if auto_created:
                warnings.append(
                    f"No project was active, so '{project.slug}' was created automatically."
                )
        profile = get_profile(params.profile.value)
        options = QcOptions(
            asset_class=params.asset_class.value if params.asset_class else None,
            expected_pivot=params.expected_pivot.value if params.expected_pivot else None,
        )
        asset_name = (
            sanitize_filename(params.asset, fallback="asset") if params.asset is not None else None
        )
        existing = (
            self.store.find_asset(project.id, asset_name)
            if project is not None and asset_name
            else None
        )
        exports: list[ExportFacts] = []
        if existing is not None:
            recent = self.store.list_exports(existing.id)[-EXPORTS_CHECKED:]
            exports = await asyncio.to_thread(_export_facts, self.policy, recent)

        async def measure() -> tuple[AssetFacts, QcReport]:
            facts = await self._collect(
                params.objects,
                profile=profile,
                texture_size=params.texture_size,
                check_intersections=params.check_self_intersections,
                timeout_s=params.timeout_s,
                asset_name=asset_name,
                exports=exports,
            )
            return facts, run_qc(facts, profile, options)

        facts, report = await measure()
        fixes: AutoFixResult | None = None
        if params.auto_fix:
            fixes, fix_warnings = await self._auto_fix(params, profile, report)
            warnings += fix_warnings
            if fixes.changed:
                facts, report = await measure()  # the verdict describes the repaired scene

        stored = False
        asset_id: str | None = existing.id if existing else None
        if not params.dry_run and project is not None:
            if asset_name is not None:
                asset_id = self._register_asset(project, asset_name, report, facts, existing)
            self.store.add_qc_report(
                report_id=report.id,
                project_id=project.id,
                asset_id=asset_id,
                profile=report.profile,
                status=report.status.value,
                objects=report.objects,
                counts=report.counts.model_dump(),
                report=report.model_dump(mode="json"),
                created_at=report.created_at,
            )
            self.store.audit(
                "qc.validate",
                project_id=project.id,
                target=asset_name or ",".join(report.objects[:5]),
                details={
                    "report_id": report.id,
                    "status": report.status.value,
                    "profile": report.profile,
                    "auto_fix": params.auto_fix,
                },
            )
            stored = True

        listed = report.findings[: params.max_findings]
        total = len(report.findings) + report.omitted_findings
        data = ValidateAssetData(
            report_id=report.id if stored else None,
            status=report.status,
            profile=report.profile,
            asset_class=report.asset_class,
            asset_id=asset_id,
            asset_name=asset_name,
            counts=report.counts,
            stats=report.stats,
            rules_run=report.rules_run,
            rules_skipped=report.rules_skipped,
            per_object=report.per_object,
            findings=listed,
            findings_total=total,
            omitted_findings=total - len(listed),
            fixes=fixes,
            stored=stored,
        )
        if params.dry_run:
            warnings.append("Dry run: nothing was stored and no asset status was updated.")
        return data, warnings

    def _register_asset(
        self,
        project: ProjectRecord,
        name: str,
        report: QcReport,
        facts: AssetFacts,
        existing: AssetRecord | None,
    ) -> str:
        """Create or refresh the project asset the verdict belongs to; returns its id."""
        extent = union_extent(facts.objects)
        asset = self.store.upsert_asset(
            project.id,
            name,
            verts=report.stats.verts,
            tris=report.stats.triangles,
            bbox_m=extent[1] if extent else [0.0, 0.0, 0.0],
            params={**(existing.params if existing else {}), "objects": report.objects},
        )
        return asset.id

    # --- automatic repairs ------------------------------------------------------------------

    async def _auto_fix(
        self, params: ValidateAssetInput, profile: QcProfile, report: QcReport
    ) -> tuple[AutoFixResult, list[str]]:
        plan = plan_fixes(report)
        result = AutoFixResult(
            dry_run=params.dry_run,
            before_status=report.status,
            before_counts=report.counts,
            skipped=[FixSkipped(**s) for s in plan.skipped],
        )
        if params.dry_run:
            result.planned = [self._describe(step) for step in plan.steps]
            return result, []
        if plan.empty:
            return result, []

        warnings: list[str] = []
        # One snapshot for the whole repair run, so a single forge_undo reverts all of it.
        # rollback=True: an unexpected failure half-way restores the scene from the snapshot.
        async with self.modeling.snapshots.guard(
            "forge_validate_asset", enabled=params.snapshot, rollback=True
        ) as snapshot_id:
            for step in plan.steps:
                try:
                    applied, step_warnings = await self._apply_step(step, params, profile)
                except ForgeError as exc:
                    result.failed.append(
                        FixFailed(step=step.kind, objects=_step_objects(step), error=exc.message)
                    )
                    continue
                result.applied.append(applied)
                warnings += step_warnings
        result.changed = bool(result.applied)
        # An auto snapshot of a run that changed nothing would only mislead forge_undo.
        result.snapshot_id = snapshot_id if result.changed else None
        if result.failed:
            warnings.append(
                f"{len(result.failed)} repair step(s) failed; the others were applied. "
                "forge_undo reverts everything that was applied."
            )
        return result, warnings

    @staticmethod
    def _describe(step: FixStep) -> FixApplied:
        return FixApplied(
            step=step.kind, objects=_step_objects(step), options=[k.value for k in step.options]
        )

    async def _apply_step(
        self, step: FixStep, params: ValidateAssetInput, profile: QcProfile
    ) -> tuple[FixApplied, list[str]]:
        objects = _step_objects(step)
        applied = self._describe(step)
        if step.kind == "apply_transforms":
            transforms, warnings = await self.modeling.apply_transforms(
                ApplyTransformsInput(
                    objects=objects, location=False, rotation=True, scale=True, snapshot=False
                )
            )
            applied.detail = {"applied": transforms.applied}
            return applied, warnings
        if step.kind == "cleanup":
            wanted = set(step.options)
            cleaned, warnings = await self.modeling.cleanup(
                CleanupInput(
                    objects=objects,
                    merge_distance=MERGE_DISTANCE_M if FixKind.merge_duplicates in wanted else 0.0,
                    delete_loose=FixKind.delete_loose in wanted,
                    dissolve_degenerate=FixKind.dissolve_degenerate in wanted,
                    fill_holes=False,
                    max_hole_sides=0,
                    recalc_normals=FixKind.recalc_normals in wanted,
                    dry_run=False,
                    snapshot=False,
                )
            )
            applied.detail = {r.object: r.steps for r in cleaned.reports}
            return applied, warnings
        if step.kind == "generate_uv":
            unwrapped, warnings = await self.uv.generate(
                GenerateUVInput(
                    objects=objects,
                    snapshot=False,
                    texture_size=params.texture_size,
                    margin_px=profile.uv_margin_px,
                )
            )
            applied.detail = {
                r.object: {"islands": r.metrics.islands} for r in unwrapped.reports if r.metrics
            }
            return applied, warnings
        raise ValidationFailed(f"Unknown repair step '{step.kind}'.")  # pragma: no cover

    # --- forge_qc_report --------------------------------------------------------------------

    def _find_record(self, project: ProjectRecord, params: QcReportInput) -> QcReportRecord:
        if params.report_id is not None:
            record = self.store.get_qc_report(params.report_id)
            # A report of another project is reported as missing, never revealed.
            if record is None or record.project_id != project.id:
                raise QcReportNotFound(
                    f"No QC report '{params.report_id}' exists in project '{project.slug}'.",
                    details={"report_id": params.report_id},
                )
            return record
        asset_id: str | None = None
        if params.asset is not None:
            asset = self.store.find_asset(
                project.id, sanitize_filename(params.asset, fallback="asset")
            )
            if asset is None:
                raise QcReportNotFound(
                    f"The project has no asset named '{params.asset}'.",
                    details={"asset": params.asset},
                )
            asset_id = asset.id
        record = self.store.latest_qc_report(project.id, asset_id=asset_id)
        if record is None:
            raise QcReportNotFound(
                "No QC report exists yet"
                + (f" for asset '{params.asset}'." if params.asset else " in this project."),
                details={"asset": params.asset},
            )
        return record

    async def report(self, params: QcReportInput) -> tuple[QcReportData, list[Artifact], list[str]]:
        project = self.projects.require_active()
        record = self._find_record(project, params)
        full = QcReport.model_validate(record.report)
        warnings: list[str] = []
        artifacts: list[Artifact] = []
        files: list[str] = []

        if params.save:
            directory = self.projects.policy.resolve(
                self.projects.manager.directory(project) / REPORTS_DIR,
                within=self.projects.manager.directory(project),
            )
            want_json = params.format in (ReportFormat.json, ReportFormat.both)
            want_md = params.format in (ReportFormat.markdown, ReportFormat.both)
            outputs: list[tuple[str, str, str]] = []
            if want_json:
                text = json.dumps(full.model_dump(mode="json"), indent=2, sort_keys=True) + "\n"
                outputs.append((f"qc_{full.id}.json", text, "qc_report_json"))
            if want_md:
                outputs.append((f"qc_{full.id}.md", render_markdown(full), "qc_report_markdown"))
            for name, text, kind in outputs:
                target = self.projects.policy.resolve(
                    directory / name, within=self.projects.manager.directory(project)
                )
                written = await asyncio.to_thread(
                    _write_report_file, target, text, overwrite=params.overwrite
                )
                if written.name != name:
                    warnings.append(
                        f"{name} already exists with different content; wrote {written.name} "
                        "instead (pass overwrite=true to replace it)."
                    )
                artifacts.append(await asyncio.to_thread(_artifact, written, kind))
                files.append(str(written))

        listed = full.findings[: params.max_findings]
        trimmed = len(full.findings) - len(listed)
        inline = full.model_copy(
            update={"findings": listed, "omitted_findings": full.omitted_findings + trimmed}
        )
        data = QcReportData(
            report_id=full.id,
            status=full.status,
            created_at=full.created_at,
            profile=full.profile,
            counts=full.counts,
            findings_total=len(full.findings) + full.omitted_findings,
            findings_inline=len(listed),
            report=inline if params.format in (ReportFormat.json, ReportFormat.both) else None,
            markdown=render_markdown(inline)
            if params.format in (ReportFormat.markdown, ReportFormat.both)
            else None,
            files=files,
        )
        if full.omitted_findings:
            warnings.append(
                f"{full.omitted_findings} findings beyond the storage cap are counted but not kept."
            )
        return data, artifacts, warnings

    # --- forge_validate_scale ---------------------------------------------------------------

    async def validate_scale(
        self, params: ValidateScaleInput
    ) -> tuple[ValidateScaleData, list[str]]:
        result = await self.backend.execute(
            "qc.collect",
            {
                "objects": params.objects,
                "texture_size": 1024,
                "margin_px": 4.0,
                "check_intersections": False,
                "transform_only": True,
            },
        )
        facts = AssetFacts.model_validate(result.data)
        if not facts.objects:
            raise ValidationFailed(
                "There is nothing to measure: the scene has no mesh objects.",
                hint="Create objects with forge_create_3d_object, or import a model first.",
            )
        options = QcOptions(
            asset_class=params.asset_class.value,
            expected_pivot=params.expected_pivot.value if params.expected_pivot else None,
        )
        report = run_qc(facts, get_profile("generic"), options, categories=[Category.scale])
        rng = class_range(params.asset_class.value)
        extent = union_extent(facts.objects)
        largest = extent[0] if extent else None
        data = ValidateScaleData(
            asset_class=params.asset_class.value,
            expected_range_m=[rng.min_m, rng.max_m],
            largest_extent_m=largest,
            size_m=extent[1] if extent else None,
            within_range=(rng.min_m <= largest <= rng.max_m) if largest is not None else None,
            status=report.status,
            counts=report.counts,
            objects=[
                ScaleObject(
                    object=o.name,
                    dimensions_m=o.dimensions_m,
                    scale=o.scale,
                    rotation_deg=o.rotation_deg,
                    origin_offset_m=o.origin_offset_m,
                )
                for o in facts.objects
            ],
            findings=report.findings,
        )
        return data, list(result.warnings)
