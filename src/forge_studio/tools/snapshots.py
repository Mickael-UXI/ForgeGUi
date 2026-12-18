"""Snapshot, restore and undo tools."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
from forge_studio.models.snapshots import (
    ListSnapshotsData,
    ListSnapshotsInput,
    RestoreData,
    RestoreSnapshotInput,
    SnapshotData,
    SnapshotInput,
    SnapshotKind,
    UndoData,
    UndoInput,
)
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_snapshot",
    title="Create snapshot",
    group="project",
    what="Stores a named copy of the whole live scene inside the active project (unsaved work included). It does not change the scene and does not replace forge_save_project.",
    when="Before a risky sequence of edits, or to bookmark a good state you may want to return to. Names must be unique within the project.",
    returns="The snapshot id and name, object and triangle counts, size and checksum.",
    input_model=SnapshotInput,
    data_model=SnapshotData,
    hints=ToolHints(),
    requires_blender=True,
    example={"name": "before-cutouts", "note": "bevelled body, no holes yet"},
)
async def snapshot(
    app: AppContext, params: SnapshotInput, ctx: ToolCallContext
) -> ToolOutput[SnapshotData]:
    project, _ = await app.projects.ensure_active()
    record = await app.snapshots.create(
        kind=SnapshotKind.manual, reason="manual", name=params.name, note=params.note
    )
    return ToolOutput(
        summary=f"Snapshot '{record.name}' saved ({record.objects} objects, {record.tris} triangles).",
        data=SnapshotData(snapshot=record, project=project.slug),
        next_steps=["forge_list_snapshots", "forge_restore_snapshot"],
    )


@forge_tool(
    name="forge_list_snapshots",
    title="List snapshots",
    group="project",
    what="Lists the active project's snapshots, newest first: the named ones you made and the automatic pre-edit ones that tools take before rewriting geometry.",
    when="To find a snapshot id or name to restore, or to see what forge_undo can still go back to.",
    returns="Snapshot records (id, name, kind, reason, counts, time) and the total count.",
    input_model=ListSnapshotsInput,
    data_model=ListSnapshotsData,
    hints=ToolHints(read_only=True, idempotent=True),
    example={"kind": "manual"},
)
async def list_snapshots(
    app: AppContext, params: ListSnapshotsInput, ctx: ToolCallContext
) -> ToolOutput[ListSnapshotsData]:
    project, _ = await app.projects.ensure_active()
    records = app.snapshots.list_records(project, params.kind)
    return ToolOutput(
        summary=f"{len(records)} snapshot(s) in project '{project.slug}'.",
        data=ListSnapshotsData(
            snapshots=records[: params.limit], total=len(records), project=project.slug
        ),
        next_steps=["forge_restore_snapshot", "forge_undo"],
    )


@forge_tool(
    name="forge_restore_snapshot",
    title="Restore snapshot",
    group="project",
    what="Replaces the live scene with a stored snapshot. By default the current scene is snapshotted first, so the restore can itself be reverted (restore that bookmark to redo).",
    when="To go back to a known-good state after edits went wrong. Objects created since the snapshot are gone from the scene afterwards.",
    returns="The restored snapshot, the bookmark of the replaced scene, and the object and triangle counts now in the scene.",
    input_model=RestoreSnapshotInput,
    data_model=RestoreData,
    hints=ToolHints(destructive=True),
    requires_blender=True,
    example={"snapshot": "before-cutouts"},
)
async def restore_snapshot(
    app: AppContext, params: RestoreSnapshotInput, ctx: ToolCallContext
) -> ToolOutput[RestoreData]:
    await app.projects.ensure_active()
    data = await app.snapshots.restore(params.snapshot, params.keep_current)
    return ToolOutput(
        summary=f"Restored '{data.restored.name}': {data.objects} objects, {data.tris} triangles.",
        data=data,
        next_steps=["forge_inspect_scene", "forge_list_snapshots"],
    )


@forge_tool(
    name="forge_undo",
    title="Undo last destructive edit",
    group="project",
    what="Returns the scene to just before the most recent edit that rewrote geometry (modifier apply, boolean, cleanup, ...), using the automatic snapshot that tool took. Anything changed after that edit is reverted too. Repeating it steps further back.",
    when="After a modeling tool produced a bad result. Only edits made with snapshot=true (the default) can be undone, and only the newest few are retained.",
    returns="Which tool's edit was undone, the restored state, and a bookmark of the scene before the undo (restore it to redo).",
    input_model=UndoInput,
    data_model=UndoData,
    hints=ToolHints(destructive=True),
    requires_blender=True,
    example={},
)
async def undo(app: AppContext, params: UndoInput, ctx: ToolCallContext) -> ToolOutput[UndoData]:
    await app.projects.ensure_active()
    data = await app.snapshots.undo()
    return ToolOutput(
        summary=f"Undid the last '{data.undone}' edit: {data.objects} objects, {data.tris} triangles.",
        data=data,
        next_steps=["forge_inspect_scene", "forge_list_snapshots"],
    )
