"""Preview rendering."""

from __future__ import annotations

from forge_studio.backends.base import BlenderBackend
from forge_studio.errors import ForgeError, JobCancelled, JobTimedOut
from forge_studio.jobs import JobHandle, JobManager, JobOutcome
from forge_studio.models.common import Artifact
from forge_studio.models.jobs import JobRecord, JobState
from forge_studio.models.render import RenderPreviewData, RenderPreviewInput
from forge_studio.security.limits import Limits
from forge_studio.services.job_helpers import ReportFn, submit_and_wait
from forge_studio.services.project_service import ProjectService


def raise_for_failed_job(record: JobRecord) -> None:
    """Re-raise a job's stored failure as the original structured error."""
    if record.state in (JobState.failed, JobState.timed_out, JobState.cancelled) and record.error:
        err = record.error
        cls: type[ForgeError] = ForgeError
        if record.state is JobState.timed_out:
            cls = JobTimedOut
        elif record.state is JobState.cancelled:
            cls = JobCancelled
        raise cls(
            str(err.get("message", "job failed")),
            hint=err.get("hint"),
            details=err.get("details"),
            code=str(err["code"]) if err.get("code") else None,
        )


class RenderService:
    def __init__(
        self, backend: BlenderBackend, projects: ProjectService, jobs: JobManager, limits: Limits
    ) -> None:
        self.backend = backend
        self.projects = projects
        self.jobs = jobs
        self.limits = limits

    async def preview(
        self, params: RenderPreviewInput, report: ReportFn | None
    ) -> tuple[RenderPreviewData, JobRecord, list[Artifact], list[str]]:
        project, auto_created = await self.projects.ensure_active()
        self.limits.render_resolution(params.width, params.height)
        self.limits.render_samples(params.samples)
        target = self.projects.manager.render_path(project, params.name or "preview")
        path = self.projects.policy.resolve(target, within=self.projects.manager.directory(project))
        payload = {
            "path": str(path),
            "width": params.width,
            "height": params.height,
            "engine": params.engine.value,
            "samples": params.samples,
            "view": params.view.value,
            "objects": params.objects,
            "transparent": params.transparent,
            **params.model_dump(include={"look", "turn", "rise", "zoom", "lens", "tilt", "floor"}),
        }
        asked = {**payload, "clip": params.clip, "clip_time": params.clip_time}

        async def runner(handle: JobHandle) -> JobOutcome:
            await self.projects.flush_autosave()
            if params.clip:
                await self.backend.execute(
                    "animation.manage",
                    {"clip": params.clip, "action": "show", "time": params.clip_time},
                )
            result = await self.backend.execute(
                "render.preview",
                payload,
                timeout_s=params.timeout_s * 4,
                on_progress=handle.progress,
            )
            artifacts = [Artifact.model_validate(a) for a in result.artifacts]
            return JobOutcome({**result.data, "warnings": result.warnings}, artifacts)

        record = await submit_and_wait(
            self.jobs, "forge_render_preview", asked, runner,
            wait=params.wait, timeout_s=params.timeout_s, job_timeout_s=max(params.timeout_s * 4, 600.0),
            project_id=project.id, report=report,
        )  # fmt: skip
        warnings = (
            [f"No project was active, so '{project.slug}' was created automatically."]
            if auto_created
            else []
        )
        if record.state is JobState.succeeded and record.result is not None:
            result = record.result
            warnings += list(result.get("warnings", []))
            data = RenderPreviewData(
                path=result["path"], engine=result["engine"], blender_engine=result["blender_engine"],
                view=result["view"], image=result["image"], framed_objects=result["framed_objects"],
                job_state=record.state.value,
                extra={"framing": result.get("framing"), "samples": result.get("samples")},
            )  # fmt: skip
            return data, record, record.artifacts, warnings
        raise_for_failed_job(record)
        return RenderPreviewData(job_state=record.state.value), record, [], warnings
