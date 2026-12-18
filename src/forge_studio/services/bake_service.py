"""Texture baking: maps of one object written into a fresh folder inside the project."""

from __future__ import annotations

from typing import Any

from forge_studio.backends.base import BlenderBackend
from forge_studio.jobs import JobHandle, JobManager, JobOutcome
from forge_studio.models.bake import BakedMap, BakeTexturesData, BakeTexturesInput
from forge_studio.models.common import Artifact
from forge_studio.models.jobs import JobRecord, JobState
from forge_studio.security import Limits, PathPolicy
from forge_studio.security.paths import sanitize_filename, versioned_path
from forge_studio.services.job_helpers import ReportFn, submit_and_wait
from forge_studio.services.project_service import ProjectService
from forge_studio.services.render_service import raise_for_failed_job


def _data(result: dict[str, Any], state: str) -> BakeTexturesData:
    fields = {k: v for k, v in result.items() if k in BakeTexturesData.model_fields and k != "maps"}
    maps = [BakedMap.model_validate(m) for m in result.get("maps", [])]
    return BakeTexturesData(**fields, maps=maps, job_state=state)


class BakeService:
    def __init__(
        self,
        backend: BlenderBackend,
        projects: ProjectService,
        jobs: JobManager,
        limits: Limits,
        policy: PathPolicy,
    ) -> None:
        self.backend = backend
        self.projects = projects
        self.jobs = jobs
        self.limits = limits
        self.policy = policy

    async def bake(
        self, params: BakeTexturesInput, report: ReportFn | None
    ) -> tuple[BakeTexturesData, JobRecord | None, list[Artifact], list[str]]:
        project, auto_created = await self.projects.ensure_active()
        max_px = self.limits.s.max_texture_px
        stem = sanitize_filename(params.name or params.object, max_len=60, fallback="bake")
        root = self.projects.manager.directory(project)
        # A new numbered folder per call: an earlier bake is never overwritten.
        target = versioned_path(root / "textures" / "baked" / stem)
        directory = self.policy.resolve(target, within=root)
        payload = {
            "object": params.object,
            "sources": params.sources,
            "maps": [m.value for m in params.maps],
            "directory": str(directory),
            "prefix": stem,
            "resolution": params.resolution,
            "max_resolution": max_px,
            "margin_px": params.margin_px,
            "samples": params.samples,
            "format": params.format.value,
            "normal_convention": params.normal_convention.value,
            "uv_map": params.uv_map,
            "curvature_gain": params.curvature_gain,
            "cage_extrusion": params.cage_extrusion,
            "max_ray_distance": params.max_ray_distance,
            "dry_run": params.dry_run,
        }
        warnings = (
            [f"No project was active, so the project '{project.slug}' was created automatically."]
            if auto_created
            else []
        )

        if params.dry_run:
            result = await self.backend.execute("bake.run", payload, timeout_s=params.timeout_s)
            return (
                _data(result.data, JobState.succeeded.value),
                None,
                [],
                warnings + result.warnings,
            )

        async def runner(handle: JobHandle) -> JobOutcome:
            await self.projects.flush_autosave()
            result = await self.backend.execute(
                "bake.run", payload, timeout_s=params.timeout_s * 4, on_progress=handle.progress
            )
            artifacts = [Artifact.model_validate(a) for a in result.artifacts]
            return JobOutcome({**result.data, "warnings": result.warnings}, artifacts)

        record = await submit_and_wait(
            self.jobs, "forge_bake_textures", payload, runner,
            wait=params.wait, timeout_s=params.timeout_s,
            job_timeout_s=max(params.timeout_s * 4, 600.0),
            project_id=project.id, report=report,
        )  # fmt: skip
        if record.state is JobState.succeeded and record.result is not None:
            warnings += list(record.result.get("warnings", []))
            return _data(record.result, record.state.value), record, record.artifacts, warnings
        raise_for_failed_job(record)
        return BakeTexturesData(job_state=record.state.value), record, [], warnings
