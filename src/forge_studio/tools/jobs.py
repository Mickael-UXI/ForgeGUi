"""Job status, listing and cancellation."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.system import GetJobInput, JobData, JobListData, ListJobsInput
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_get_job_status",
    title="Get job status",
    group="jobs",
    what="Returns the state, progress, stage, result and artifacts of a job started by a tool that returned a job_id.",
    when="After a tool returned a job_id (wait=false, or a wait that timed out). Poll sparingly, a few seconds apart.",
    returns="The job record: state (queued/running/succeeded/failed/cancelled/timed_out), progress 0-1, stage text, result, error, artifacts.",
    input_model=GetJobInput,
    data_model=JobData,
    hints=ToolHints(read_only=True, idempotent=True),
    example={"job_id": "01JH8Z6V3Q4M5N6P7R8S9T0ABC"},
)
async def get_job_status(
    app: AppContext, params: GetJobInput, ctx: ToolCallContext
) -> ToolOutput[JobData]:
    job = app.jobs.get(params.job_id)
    return ToolOutput(
        summary=f"Job {job.id} ({job.tool}) is {job.state.value} at {job.progress:.0%}"
        + (f": {job.stage}." if job.stage else "."),
        data=JobData(job=job),
        next_steps=["forge_cancel_job"] if not job.state.terminal else [],
    )


@forge_tool(
    name="forge_list_jobs",
    title="List jobs",
    group="jobs",
    what="Lists recent jobs, newest first, optionally filtered by state. History persists across server restarts.",
    when="To find a job id you lost, or to see what failed recently.",
    returns="Job records.",
    input_model=ListJobsInput,
    data_model=JobListData,
    hints=ToolHints(read_only=True, idempotent=True),
)
async def list_jobs(
    app: AppContext, params: ListJobsInput, ctx: ToolCallContext
) -> ToolOutput[JobListData]:
    jobs = app.jobs.list(params.state, params.limit)
    return ToolOutput(
        summary=f"{len(jobs)} job(s)"
        + (f" in state {params.state.value}." if params.state else "."),
        data=JobListData(jobs=jobs),
        next_steps=["forge_get_job_status"] if jobs else [],
    )


@forge_tool(
    name="forge_cancel_job",
    title="Cancel job",
    group="jobs",
    what="Cancels a queued or running job. A running Blender command is asked to stop cooperatively and, if it does not, the worker is killed and restarted from the last autosave.",
    when="When a render/export is taking too long or is no longer wanted. Finished jobs are returned unchanged.",
    returns="The job record after cancellation.",
    input_model=GetJobInput,
    data_model=JobData,
    hints=ToolHints(destructive=True, idempotent=True),
    example={"job_id": "01JH8Z6V3Q4M5N6P7R8S9T0ABC"},
)
async def cancel_job(
    app: AppContext, params: GetJobInput, ctx: ToolCallContext
) -> ToolOutput[JobData]:
    job = await app.jobs.cancel(params.job_id)
    return ToolOutput(summary=f"Job {job.id} is now {job.state.value}.", data=JobData(job=job))
