"""Project and asset registry tools."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.errors import AssetNotFound, NoActiveProject
from forge_studio.models.common import ToolOutput
from forge_studio.models.project import AssetRecord
from forge_studio.models.system import (
    AssetListData,
    CreateProjectInput,
    GetAssetInput,
    ListAssetsInput,
    ListProjectsInput,
    OpenProjectInput,
    ProjectData,
    ProjectListData,
    SaveProjectInput,
)
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_create_project",
    title="Create project",
    group="project",
    what="Creates a project folder (blend/, assets/, renders/, backups/, tmp/) under FORGE_HOME and, by default, makes it the active project with an empty scene.",
    when="Start of any piece of work you want to keep. Not needed for quick experiments: modelling tools create a 'scratch' project automatically.",
    returns="The project record, its directory, and confirmation that the scene is empty.",
    input_model=CreateProjectInput,
    data_model=ProjectData,
    hints=ToolHints(),
    requires_blender=True,
    example={"name": "Sci-fi props"},
)
async def create_project(
    app: AppContext, params: CreateProjectInput, ctx: ToolCallContext
) -> ToolOutput[ProjectData]:
    data = await app.projects.create(params.name, params.description, params.activate)
    return ToolOutput(
        summary=f"Created project '{data.project.slug}'"
        + (" and made it active (empty scene)." if params.activate else "."),
        data=data,
        next_steps=["forge_create_3d_object", "forge_save_project"],
    )


@forge_tool(
    name="forge_open_project",
    title="Open project",
    group="project",
    what="Makes an existing project active and loads its newest scene into the Blender session, also work that was never saved. Unsaved work in the previously active project is kept for the next time and backed up.",
    when="To continue earlier work. Use forge_list_projects to find the id or slug.",
    returns="The project record, the number of objects loaded, and a note when the newest work is not saved yet.",
    input_model=OpenProjectInput,
    data_model=ProjectData,
    hints=ToolHints(idempotent=True),
    requires_blender=True,
    example={"project": "Sci-fi props"},
)
async def open_project(
    app: AppContext, params: OpenProjectInput, ctx: ToolCallContext
) -> ToolOutput[ProjectData]:
    data = await app.projects.open(params.project)
    return ToolOutput(
        summary=f"Opened project '{data.project.slug}' with {data.objects_in_scene} object(s).",
        data=data,
        next_steps=["forge_inspect_scene", "forge_create_3d_object"],
    )


@forge_tool(
    name="forge_save_project",
    title="Save project",
    group="project",
    what="Saves the live Blender scene into the active project's blend/ folder. Never overwrites by default: an existing name gets a new _v002 version.",
    when="After meaningful progress. Autosave protects against crashes but is not a user-visible save.",
    returns="The saved file path, size and sha256, plus a backup path when overwrite=true replaced a file.",
    input_model=SaveProjectInput,
    data_model=ProjectData,
    hints=ToolHints(),
    requires_blender=True,
)
async def save_project(
    app: AppContext, params: SaveProjectInput, ctx: ToolCallContext
) -> ToolOutput[ProjectData]:
    if app.projects.active is None:
        raise NoActiveProject("There is nothing to save: no project is active.")
    data = await app.projects.save(params.name, params.overwrite)
    return ToolOutput(
        summary=f"Saved '{data.project.slug}' to {data.blend_file} ({data.size_bytes} bytes).",
        data=data,
        warnings=[data.note] if data.note else [],
        next_steps=["forge_export_asset", "forge_render_preview"],
    )


@forge_tool(
    name="forge_list_projects",
    title="List projects",
    group="project",
    what="Lists projects stored under FORGE_HOME, most recently updated first.",
    when="To find a project to open, or to check what already exists before creating one.",
    returns="Project records and which one is active.",
    input_model=ListProjectsInput,
    data_model=ProjectListData,
    hints=ToolHints(read_only=True, idempotent=True),
)
async def list_projects(
    app: AppContext, params: ListProjectsInput, ctx: ToolCallContext
) -> ToolOutput[ProjectListData]:
    projects = app.projects.manager.list(params.include_archived)
    active = app.projects.active
    return ToolOutput(
        summary=f"{len(projects)} project(s); active: {active.slug if active else 'none'}.",
        data=ProjectListData(projects=projects, active_project=active.slug if active else None),
        next_steps=["forge_open_project", "forge_create_project"],
    )


@forge_tool(
    name="forge_list_assets",
    title="List assets",
    group="project",
    what="Lists assets registered in a project. An asset is created when you export objects with forge_export_asset.",
    when="To see what has been exported, with triangle counts and bounding boxes.",
    returns="Asset records including export history (path, format, size, sha256, roundtrip result).",
    input_model=ListAssetsInput,
    data_model=AssetListData,
    hints=ToolHints(read_only=True, idempotent=True),
)
async def list_assets(
    app: AppContext, params: ListAssetsInput, ctx: ToolCallContext
) -> ToolOutput[AssetListData]:
    manager = app.projects.manager
    if params.project:
        project = manager.get(params.project)
    elif app.projects.active:
        project = app.projects.active
    else:
        raise NoActiveProject("No project is active and none was specified.")
    assets = app.store.list_assets(project.id, params.include_deleted)
    for asset in assets:
        asset.exports = app.store.list_exports(asset.id)
    return ToolOutput(
        summary=f"{len(assets)} asset(s) in '{project.slug}'.",
        data=AssetListData(project=project.slug, assets=assets),
        next_steps=["forge_export_asset"] if not assets else ["forge_inspect_asset"],
    )


@forge_tool(
    name="forge_get_asset",
    title="Get asset",
    group="project",
    what="Returns one registered asset with its full export history.",
    when="To check a specific asset's exports, hashes and roundtrip results.",
    returns="The asset record.",
    input_model=GetAssetInput,
    data_model=AssetRecord,
    hints=ToolHints(read_only=True, idempotent=True),
    example={"asset_id": "01JH8Z6V3Q4M5N6P7R8S9T0ABC"},
)
async def get_asset(
    app: AppContext, params: GetAssetInput, ctx: ToolCallContext
) -> ToolOutput[AssetRecord]:
    asset = app.store.get_asset(params.asset_id)
    if asset is None:
        raise AssetNotFound(
            f"No asset with id {params.asset_id}.", details={"asset_id": params.asset_id}
        )
    return ToolOutput(
        summary=f"Asset '{asset.name}': {asset.tris} triangles, {len(asset.exports)} export(s).",
        data=asset,
    )
