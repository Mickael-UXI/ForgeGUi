"""Asset export: write the file, verify it by re-import, register it in the project database."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from forge_studio.backends.base import BlenderBackend
from forge_studio.errors import RoundtripFailed, ValidationFailed
from forge_studio.export.magic import check_magic
from forge_studio.ids import new_ulid
from forge_studio.jobs import JobHandle, JobManager, JobOutcome
from forge_studio.models.common import Artifact
from forge_studio.models.exporting import (
    ExportAssetData,
    ExportAssetInput,
    ExportedFile,
    ExportFormat,
    RoundtripCheck,
    RoundtripReport,
)
from forge_studio.models.jobs import JobRecord, JobState
from forge_studio.projects.store import Store
from forge_studio.security.limits import Limits
from forge_studio.security.paths import sanitize_filename, versioned_path
from forge_studio.services.job_helpers import ReportFn, submit_and_wait
from forge_studio.services.project_service import ProjectService
from forge_studio.services.render_service import raise_for_failed_job

_EXT = {
    ExportFormat.glb: ".glb", ExportFormat.gltf: ".gltf", ExportFormat.fbx: ".fbx",
    ExportFormat.obj: ".obj", ExportFormat.stl: ".stl", ExportFormat.blend: ".blend",
}  # fmt: skip
VERIFIABLE = {
    ExportFormat.glb,
    ExportFormat.gltf,
    ExportFormat.fbx,
    ExportFormat.obj,
    ExportFormat.stl,
}
# Formats that carry no material information, so a material-count comparison would be wrong.
NO_MATERIALS = {ExportFormat.stl}
WITH_CLIPS = {ExportFormat.glb, ExportFormat.gltf}  # FBX files list every clip once per object
DIM_REL_TOL = 0.002  # 0.2 %: float32 storage in glTF/FBX
DIM_ABS_TOL = 1e-4  # metres


def compare_roundtrip(
    exported: dict[str, Any], imported: dict[str, Any], fmt: ExportFormat
) -> RoundtripReport:
    """Compare what we exported with what re-imports. Pure function so it is unit-testable."""
    checks = [
        RoundtripCheck(
            name="triangles", ok=exported["tris"] == imported["tris"],
            expected=exported["tris"], actual=imported["tris"],
        )
    ]  # fmt: skip
    ok_dims = all(
        abs(e - a) <= max(DIM_ABS_TOL, DIM_REL_TOL * max(abs(e), abs(a)))
        for e, a in zip(exported["dimensions_m"], imported["dimensions_m"], strict=True)
    )
    checks.append(
        RoundtripCheck(
            name="dimensions_m", ok=ok_dims,
            expected=exported["dimensions_m"], actual=imported["dimensions_m"],
        )
    )  # fmt: skip
    if fmt not in NO_MATERIALS:
        checks.append(
            RoundtripCheck(
                name="materials", ok=exported["materials"] == imported["materials"],
                expected=exported["materials"], actual=imported["materials"],
            )
        )  # fmt: skip
    if fmt in WITH_CLIPS and exported.get("animations"):
        clips, back = len(exported["animations"]), len(imported.get("animations", []))
        checks.append(
            RoundtripCheck(name="animations", ok=clips == back, expected=clips, actual=back)
        )
    return RoundtripReport(verified=True, ok=all(c.ok for c in checks), checks=checks)


class ExportService:
    def __init__(
        self,
        backend: BlenderBackend,
        projects: ProjectService,
        jobs: JobManager,
        limits: Limits,
        store: Store,
    ) -> None:
        self.backend = backend
        self.projects = projects
        self.jobs = jobs
        self.limits = limits
        self.store = store

    def _link_qc_report(
        self, project_id: str, asset_id: str, object_names: list[str], tris: int
    ) -> tuple[str | None, list[str]]:
        """Point the export at the asset's latest QC report when that report covers what was exported.

        "Covers" means the same objects and the same triangle count: a cheap check that catches
        the usual case (the model was edited after validation), not proof that nothing changed.
        """
        latest = self.store.latest_qc_report(project_id, asset_id=asset_id)
        if latest is None:
            return None, []
        stats = latest.report.get("stats", {})
        if set(latest.objects) != set(object_names) or stats.get("triangles") != tris:
            return None, [
                f"The latest QC report of this asset ({latest.id}, {latest.status}) covers "
                "different objects or a different triangle count than this export; run "
                "forge_validate_asset again to check what was exported."
            ]
        warnings: list[str] = []
        if latest.status == "FAIL":
            warnings.append(
                f"The QC report {latest.id} for this asset is FAIL "
                f"({latest.counts.get('error', 0) + latest.counts.get('blocker', 0)} error(s)); "
                "the file was exported anyway. See forge_qc_report."
            )
        return latest.id, warnings

    async def export(
        self, params: ExportAssetInput, report: ReportFn | None
    ) -> tuple[ExportAssetData, JobRecord, list[Artifact], list[str]]:
        project, auto_created = await self.projects.ensure_active()
        fmt = params.format
        names = params.objects
        if names is None:
            scene = (await self.backend.execute("inspect.scene", {"limit": 2000})).data
            names = [o["name"] for o in scene["objects"] if "tris" in o]
        if not names:
            raise ValidationFailed(
                "There is nothing to export: the scene has no mesh objects.",
                hint="Create objects with forge_create_3d_object first.",
            )
        asset_name = sanitize_filename(params.name or names[0], fallback="asset")
        existing = self.store.find_asset(project.id, asset_name)
        asset_id = existing.id if existing else new_ulid()
        directory = self.projects.manager.asset_dir(project, asset_id, "exports")
        target = directory / f"{asset_name}{_EXT[fmt]}"
        if not params.overwrite:
            target = versioned_path(target)
        path = self.projects.policy.resolve(target, within=self.projects.manager.directory(project))

        payload = {
            "path": str(path), "format": fmt.value, "objects": params.objects,
            "apply_modifiers": params.apply_modifiers, "y_up": params.y_up,
            "overwrite": params.overwrite, "animations": params.animations,
        }  # fmt: skip

        async def runner(handle: JobHandle) -> JobOutcome:
            await self.projects.flush_autosave()
            result = await self.backend.execute(
                "export.asset", payload, timeout_s=params.timeout_s * 2, on_progress=handle.progress
            )
            main = Path(path)  # the planned main file; sidecars (.mtl, .bin) are listed in files
            ok, reason = check_magic(main, fmt.value)
            if not ok:
                raise RoundtripFailed(
                    f"The exported {fmt.value} file failed its sanity check: {reason}.",
                    details={"path": str(main)},
                )
            for art in result.artifacts:
                self.limits.file_size(int(art["size_bytes"]))
            roundtrip = RoundtripReport(
                verified=False,
                note="Verification skipped (verify=false)." if not params.verify
                else f"Re-import verification is not available for {fmt.value}.",
            )  # fmt: skip
            if params.verify and fmt in VERIFIABLE:
                handle.progress(0.7, "verifying by re-import")
                back = await self.backend.execute(
                    "export.verify_roundtrip",
                    {"path": str(main), "format": fmt.value},
                    timeout_s=params.timeout_s,
                )
                roundtrip = compare_roundtrip(
                    {**result.data["exported"], "animations": result.data["animations"]},
                    back.data["imported"],
                    fmt,
                )
            return JobOutcome(
                {
                    "files": result.data["files"], "exported": result.data["exported"],
                    "object_names": result.data["object_names"],
                    "animations": result.data["animations"],
                    "roundtrip": roundtrip.model_dump(), "warnings": result.warnings,
                },
                [Artifact.model_validate(a) for a in result.artifacts],
            )  # fmt: skip

        record = await submit_and_wait(
            self.jobs, "forge_export_asset", payload, runner,
            wait=params.wait, timeout_s=params.timeout_s, job_timeout_s=params.timeout_s * 3,
            project_id=project.id, report=report,
        )  # fmt: skip
        warnings = (
            [f"No project was active, so '{project.slug}' was created automatically."]
            if auto_created
            else []
        )
        if record.state is not JobState.succeeded or record.result is None:
            raise_for_failed_job(record)
            return (
                ExportAssetData(job_state=record.state.value, format=fmt.value),
                record,
                [],
                warnings,
            )

        result = record.result
        warnings += list(result.get("warnings", []))
        roundtrip = RoundtripReport.model_validate(result["roundtrip"])
        if roundtrip.verified and roundtrip.ok is False:
            warnings.append(
                "Re-import did not match the source: "
                + "; ".join(
                    f"{c.name} expected {c.expected} got {c.actual}"
                    for c in roundtrip.checks
                    if not c.ok
                )
            )
        stats = result["exported"]
        asset = self.store.upsert_asset(
            project.id, asset_name, verts=stats["verts"], tris=stats["tris"],
            bbox_m=stats["dimensions_m"], params={"objects": result["object_names"], "format": fmt.value},
            asset_id=asset_id,
        )  # fmt: skip
        main_artifact = next(
            (a for a in record.artifacts if a.path == str(path)), record.artifacts[0]
        )
        qc_report_id, qc_warnings = self._link_qc_report(
            project.id, asset.id, result["object_names"], int(stats["tris"])
        )
        warnings += qc_warnings
        self.store.add_export(
            asset_id=asset.id, project_id=project.id, path=main_artifact.path, fmt=fmt.value,
            size_bytes=main_artifact.size_bytes, sha256=main_artifact.sha256,
            roundtrip=roundtrip.model_dump(), qc_report_id=qc_report_id,
        )  # fmt: skip
        self.store.audit(
            "asset.export", project_id=project.id, target=asset.name, details={"format": fmt.value}
        )
        asset = self.store.get_asset(asset.id) or asset
        data = ExportAssetData(
            asset=asset,
            files=[ExportedFile(path=a.path, size_bytes=a.size_bytes, sha256=a.sha256, kind=a.kind) for a in record.artifacts],
            format=fmt.value, exported=stats, roundtrip=roundtrip,
            job_state=record.state.value, objects=result["object_names"],
            animations=result.get("animations", []),
        )  # fmt: skip
        return data, record, record.artifacts, warnings
