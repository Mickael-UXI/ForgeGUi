"""Discovery tools: what exists, what fits a goal, and how to reach tools that are not listed."""

from __future__ import annotations

from difflib import get_close_matches

from forge_studio import __version__
from forge_studio.catalog import (
    NEEDS_CONFIRMATION,
    all_tools,
    describe,
    get_tool,
    risk_of,
    search_tools,
)
from forge_studio.context import AppContext
from forge_studio.errors import ConfirmationRequired, ForgeError, ToolNotFound, ValidationFailed
from forge_studio.models.common import ToolOutput
from forge_studio.models.exporting import ExportFormat
from forge_studio.models.jobs import JobState
from forge_studio.models.meta import (
    CallToolData,
    CallToolInput,
    CapabilitiesData,
    DescribeCapabilitiesInput,
    ExplainToolData,
    ExplainToolInput,
    FormatSupport,
    PipelineStep,
    ProfileInfo,
    RecommendPipelineData,
    RecommendPipelineInput,
    SearchToolsData,
    SearchToolsInput,
    ToolMatch,
    WorkspaceStateData,
    WorkspaceStateInput,
)
from forge_studio.planner import recommend
from forge_studio.profiles import DISPATCHER, PROFILES, profiles_with, tools_in
from forge_studio.qc.profiles import PROFILE_IDS
from forge_studio.tools.registry import ToolCallContext, ToolDefinition, ToolHints, forge_tool
from forge_studio.tools.runner import parse_arguments, run_tool

STL_MIN_BLENDER = (4, 2)
MAX_NAMES = 20
NOT_AVAILABLE = [
    "AI generation of models or textures",
    "models built from photos",
    "voices and recorded sounds",
    "sculpting",
    "live control of an open Blender window",
]
LOOK = ToolHints(read_only=True, idempotent=True)


def _find(name: str) -> ToolDefinition:
    definition = get_tool(name)
    if definition is None:
        names = [t.name for t in all_tools()]
        close = get_close_matches(f"forge_{name.removeprefix('forge_')}", names, n=3)
        raise ToolNotFound(f"There is no tool called {name!r}.", details={"similar": close})
    return definition


def _listed(app: AppContext, name: str) -> bool:
    return PROFILES[app.settings.tools.profile].allows(name)


@forge_tool(
    name="forge_describe_capabilities",
    title="Describe capabilities",
    group="meta",
    what="Tells what this installation can and cannot do: Blender, export formats, quality profiles, tool profiles and known gaps.",
    when="Before promising the user something, or when a request may be outside what Forge does. It does not start Blender: use forge_check_blender to prove that Blender works.",
    returns="Blender version, formats with their availability, quality and tool profiles, how many tools are listed, and what is not available.",
    input_model=DescribeCapabilitiesInput,
    data_model=CapabilitiesData,
    hints=LOOK,
)
async def describe_capabilities(
    app: AppContext, params: DescribeCapabilitiesInput, ctx: ToolCallContext
) -> ToolOutput[CapabilitiesData]:
    blender = await app.blender.check(start_worker=False)
    running = app.backend.info()
    version = running.blender_version_string or blender.detected_version
    numbers = tuple(int(p) for p in version.split()[0].split(".")[:2]) if version else None
    formats = [FormatSupport(format=f.value, available=blender.found) for f in ExportFormat]
    for item in formats:
        if item.format == ExportFormat.stl.value and blender.found:
            item.available = numbers >= STL_MIN_BLENDER if numbers else None
            item.note = "Needs Blender 4.2 or newer."
    profile = app.settings.tools.profile
    data = CapabilitiesData(
        version=__version__,
        blender_found=blender.found,
        blender_mode=blender.mode,
        blender_version=version,
        blender_notes=blender.notes,
        export_formats=formats,
        qc_profiles=list(PROFILE_IDS),
        tool_profile=profile,
        tool_profiles=[
            ProfileInfo(name=p.name, summary=p.summary, tools=len(tools_in(p.name)))
            for p in PROFILES.values()
        ],
        tools_listed=len(tools_in(profile)),
        tools_total=len(all_tools()),
        ai_providers=[],
        not_available=NOT_AVAILABLE,
    )
    return ToolOutput(
        summary=f"Forge {__version__} with "
        + (f"Blender {version or '(version unknown)'}" if blender.found else "no Blender found")
        + f"; {data.tools_listed} of {data.tools_total} tools are listed (profile {profile}).",
        data=data,
        warnings=[] if blender.found else list(blender.notes),
        next_steps=["forge_recommend_pipeline", "forge_check_blender"],
    )


@forge_tool(
    name="forge_search_tools",
    title="Search tools",
    group="meta",
    what="Finds tools by what they do. It searches every tool, also those that are not in your tool list.",
    when="When no listed tool fits the task. A match with listed=false can be run with forge_call_tool.",
    returns="Matching tools, best first, with a one-line summary, their risk and whether they are in your list.",
    input_model=SearchToolsInput,
    data_model=SearchToolsData,
    hints=LOOK,
    example={"query": "cut a hole"},
)
async def search(
    app: AppContext, params: SearchToolsInput, ctx: ToolCallContext
) -> ToolOutput[SearchToolsData]:
    matches = []
    for info, score in search_tools(params.query, params.limit + 1):
        if info.name != DISPATCHER:  # it runs everything, so it would match everything
            fields = info.as_dict()
            fields.pop("engine")
            matches.append(ToolMatch(**fields, listed=_listed(app, info.name), score=score))
    matches = matches[: params.limit]
    names = ", ".join(m.name for m in matches[:3])
    return ToolOutput(
        summary=f"{len(matches)} tool(s) match {params.query!r}"
        + (f": {names}." if names else "."),
        data=SearchToolsData(query=params.query, matches=matches),
        next_steps=["forge_explain_tool"] if matches else ["forge_recommend_pipeline"],
    )


@forge_tool(
    name="forge_explain_tool",
    title="Explain a tool",
    group="meta",
    what="Shows everything about one tool: description, risk, argument schema and an example.",
    when="Before forge_call_tool, or when a call failed with VALIDATION_ERROR. Not needed for tools whose schema you can already see.",
    returns="The description, the JSON Schema of the arguments, an example, the risk and the profiles that list the tool.",
    input_model=ExplainToolInput,
    data_model=ExplainToolData,
    hints=LOOK,
    example={"name": "forge_bevel_edges"},
)
async def explain(
    app: AppContext, params: ExplainToolInput, ctx: ToolCallContext
) -> ToolOutput[ExplainToolData]:
    definition = _find(params.name)
    info = describe(definition)
    listed = _listed(app, definition.name)
    data = ExplainToolData(
        name=info.name,
        title=info.title,
        category=info.category,
        description=definition.description,
        risk=info.risk,
        needs_blender=info.needs_blender,
        listed=listed,
        profiles=profiles_with(definition.name),
        input_schema=definition.input_model.model_json_schema(),
        example=definition.example,
    )
    return ToolOutput(
        summary=f"{info.name}: {info.summary}",
        data=data,
        next_steps=[definition.name if listed else "forge_call_tool"],
    )


@forge_tool(
    name="forge_recommend_pipeline",
    title="Recommend a pipeline",
    group="meta",
    what="Turns a goal into an ordered plan of tools with fixed rules (no AI, so the same goal always gives the same plan).",
    when="At the start of a task with several steps, to get the order right. It plans; it changes nothing.",
    returns="Ordered steps with the reason for each, the words that chose them, and notes about formats and things Forge cannot do.",
    input_model=RecommendPipelineInput,
    data_model=RecommendPipelineData,
    hints=LOOK,
    example={"goal": "a wooden crate with rounded edges for a Unity game"},
)
async def recommend_pipeline(
    app: AppContext, params: RecommendPipelineInput, ctx: ToolCallContext
) -> ToolOutput[RecommendPipelineData]:
    plan = recommend(params.goal)
    steps = [
        PipelineStep(
            order=index, tool=s.tool, why=s.why, optional=s.optional, listed=_listed(app, s.tool)
        )
        for index, s in enumerate(plan.steps, 1)
    ]
    return ToolOutput(
        summary=f"{len(steps)} steps, from {steps[0].tool} to {steps[-1].tool}.",
        data=RecommendPipelineData(
            goal=params.goal, steps=steps, matched_words=plan.matched, notes=plan.notes
        ),
        next_steps=[steps[0].tool],
    )


@forge_tool(
    name="forge_get_workspace_state",
    title="Get workspace state",
    group="meta",
    what="Shows where the work stands: active project, unsaved changes, objects in the scene, assets, unfinished jobs and the last quality check.",
    when="At the start of a conversation that continues earlier work, or after an interruption. It does not start Blender.",
    returns="Project, scene and job state in one answer. Scene counts are null while Blender is not running.",
    input_model=WorkspaceStateInput,
    data_model=WorkspaceStateData,
    hints=LOOK,
)
async def workspace_state(
    app: AppContext, params: WorkspaceStateInput, ctx: ToolCallContext
) -> ToolOutput[WorkspaceStateData]:
    project = app.projects.active
    running = app.backend.info().running
    scene = await app.scene.inspect_scene(MAX_NAMES, 0) if running else None
    reports = app.store.list_qc_reports(project.id, 1) if project else []
    unfinished = app.jobs.list(JobState.running, 20) + app.jobs.list(JobState.queued, 20)
    data = WorkspaceStateData(
        active_project=project.slug if project else None,
        project_id=project.id if project else None,
        unsaved_changes=app.projects.unsaved,
        blender_running=running,
        objects=scene.total_object_count if scene else None,
        triangles=scene.totals.tris if scene else None,
        object_names=[o.name for o in scene.objects] if scene else [],
        assets=[a.name for a in app.store.list_assets(project.id)][:MAX_NAMES] if project else [],
        unfinished_jobs=unfinished,
        last_qc_status=reports[0].status if reports else None,
        snapshots=len(app.snapshots.list_records(project)) if project else 0,
    )
    where = f"Project {data.active_project}" if project else "No project is open"
    what = f"{data.objects} object(s) in the scene" if running else "Blender is not running"
    return ToolOutput(
        summary=f"{where}; {what}; {len(unfinished)} unfinished job(s).",
        data=data,
        next_steps=["forge_inspect_scene"]
        if project
        else ["forge_list_projects", "forge_create_project"],
    )


@forge_tool(
    name=DISPATCHER,
    title="Call a tool by name",
    group="meta",
    what="Runs any Forge tool by its name, also one that is not in your tool list. Arguments are checked by that tool exactly as in a direct call. It may run procedural modelling tools.",
    when="Only for a tool that forge_search_tools or forge_recommend_pipeline reported with listed=false. Call listed tools directly.",
    returns="The summary, warnings, files and data of the tool that ran.",
    input_model=CallToolInput,
    data_model=CallToolData,
    hints=ToolHints(destructive=True),  # it can reach destructive tools, so it says so
    example={"name": "forge_inspect_uv", "arguments": {}},
)
async def call_tool(
    app: AppContext, params: CallToolInput, ctx: ToolCallContext
) -> ToolOutput[CallToolData]:
    definition = _find(params.name)
    if definition.name == DISPATCHER:
        raise ValidationFailed("forge_call_tool cannot call itself.")
    if risk_of(definition) in NEEDS_CONFIRMATION and not params.confirm:
        raise ConfirmationRequired(
            f"{definition.name} is marked {risk_of(definition)}.",
            hint="Repeat the call with confirm=true if the user wants this.",
        )
    arguments = parse_arguments(definition, params.arguments)
    result = await run_tool(definition, app, arguments, ctx.report, ctx.client)
    if result.error is not None:
        error = result.error
        raise ForgeError(error.message, code=error.code, hint=error.hint, details=error.details)
    return ToolOutput(
        summary=result.summary,
        data=CallToolData(
            tool=definition.name,
            result=result.data.model_dump(mode="json") if result.data else None,
        ),
        warnings=result.warnings,
        artifacts=result.artifacts,
        next_steps=result.next_steps,
        job_id=result.job_id,
    )
