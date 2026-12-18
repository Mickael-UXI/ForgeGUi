"""Modeling operations: modifiers, booleans, mesh edits, cleanup, shading, pivots, transforms.

Every method follows one recipe: make sure a project is active, take an automatic snapshot when
the edit rewrites geometry (so ``forge_undo`` works), run the Blender command with the
configured limits, then mark the project dirty and autosave. Triangle and object limits are
enforced inside Blender next to the edit, which rolls the edit back when it would be exceeded.
"""

from __future__ import annotations

from typing import Any

from forge_studio.backends.base import BlenderBackend, CommandResult
from forge_studio.models.modeling import (
    ApplyModifierInput,
    ApplyTransformsData,
    ApplyTransformsInput,
    BevelData,
    BevelEdges,
    BevelInput,
    BooleanData,
    BooleanInput,
    CleanupData,
    CleanupInput,
    DuplicateData,
    DuplicateInput,
    EditMeshData,
    EditMeshInput,
    JoinData,
    JoinInput,
    ModifierAction,
    ModifierData,
    PivotData,
    PivotInput,
    SeparateData,
    SeparateInput,
    ShadingData,
    ShadingInput,
    SubdivideInput,
    SubdivideMethod,
)
from forge_studio.models.objects import ObjectInfo
from forge_studio.security.limits import Limits
from forge_studio.services.project_service import ProjectService
from forge_studio.services.snapshot_service import SnapshotService


def _infos(raw: list[dict[str, Any]]) -> list[ObjectInfo]:
    return [ObjectInfo.model_validate(o) for o in raw]


class ModelingService:
    def __init__(
        self,
        backend: BlenderBackend,
        projects: ProjectService,
        snapshots: SnapshotService,
        limits: Limits,
    ) -> None:
        self.backend = backend
        self.projects = projects
        self.snapshots = snapshots
        self.limits = limits

    async def run_guarded(
        self,
        tool: str,
        command: str,
        payload: dict[str, Any],
        *,
        snapshot: bool,
        rollback: bool = False,
    ) -> tuple[CommandResult, str | None, list[str]]:
        """Run one Blender command inside the snapshot guard; returns (result, snapshot id, warnings)."""
        project, auto_created = await self.projects.ensure_active()
        async with self.snapshots.guard(tool, enabled=snapshot, rollback=rollback) as snapshot_id:
            result = await self.backend.execute(command, payload)
        self.projects.mark_dirty()
        await self.projects.autosave()
        warnings = list(result.warnings)
        if auto_created:
            warnings.append(
                f"No project was active, so the project '{project.slug}' was created automatically."
            )
        return result, snapshot_id, warnings

    @property
    def _max_tris(self) -> int:
        return self.limits.s.max_tris

    # --- modifiers --------------------------------------------------------------------------

    async def modifier(
        self, tool: str, payload: dict[str, Any], *, snapshot: bool
    ) -> tuple[ModifierData, list[str]]:
        result, snapshot_id, warnings = await self.run_guarded(
            tool, "modeling.modifier", {**payload, "max_tris": self._max_tris}, snapshot=snapshot
        )
        data = result.data
        return (
            ModifierData(
                object=ObjectInfo.model_validate(data["object"]),
                modifiers=data["modifiers"],
                applied=data.get("applied"),
                before=data.get("before"),
                after=data.get("after"),
                snapshot_id=snapshot_id,
            ),
            warnings,
        )

    async def apply_modifier(self, params: ApplyModifierInput) -> tuple[ModifierData, list[str]]:
        payload: dict[str, Any] = {
            "object": params.object,
            "action": params.action.value,
            "name": params.name,
            "apply": params.apply,
            "index": params.index,
            "show_viewport": params.show_viewport,
            "show_render": params.show_render,
        }
        if params.modifier is not None:
            settings = params.modifier.model_dump(exclude={"type"})
            payload["type"] = params.modifier.type
            payload["settings"] = settings
        changes_geometry = (params.action is ModifierAction.add and params.apply) or (
            params.action is ModifierAction.apply
        )
        return await self.modifier(
            "forge_apply_modifier", payload, snapshot=params.snapshot and changes_geometry
        )

    async def bevel(self, params: BevelInput) -> tuple[BevelData, list[str]]:
        limit = {BevelEdges.sharp: "angle", BevelEdges.all: "none", BevelEdges.weighted: "weight"}[
            params.edges
        ]
        settings = {
            "width": params.width,
            "segments": params.segments,
            "limit": limit,
            "angle_limit_deg": params.angle_limit_deg,
            "profile": params.profile,
            "harden_normals": params.harden_normals,
        }
        project, auto_created = await self.projects.ensure_active()
        results: list[ModifierData] = []
        warnings: list[str] = []
        async with self.snapshots.guard(
            "forge_bevel_edges", enabled=params.snapshot and params.apply, rollback=True
        ) as snapshot_id:
            for name in dict.fromkeys(params.objects):
                data, more = await self.modifier(
                    "forge_bevel_edges",
                    {
                        "object": name, "action": "add", "type": "bevel", "settings": settings,
                        "name": "Forge_Bevel", "apply": params.apply,
                    },
                    snapshot=False,
                )  # fmt: skip
                results.append(data)
                warnings += more
        for item in results:
            item.snapshot_id = snapshot_id
        if auto_created:
            warnings.append(
                f"No project was active, so '{project.slug}' was created automatically."
            )
        return BevelData(objects=results, snapshot_id=snapshot_id), warnings

    async def subdivide(self, params: SubdivideInput) -> tuple[ModifierData, list[str]]:
        mode = "catmull_clark" if params.method is SubdivideMethod.smooth else "simple"
        return await self.modifier(
            "forge_subdivide",
            {
                "object": params.object, "action": "add", "type": "subdivision",
                "settings": {"levels": params.levels, "mode": mode},
                "name": "Forge_Subdivision", "apply": params.apply,
            },
            snapshot=params.snapshot and params.apply,
        )  # fmt: skip

    async def boolean(self, params: BooleanInput) -> tuple[BooleanData, list[str]]:
        payload = {
            "target": params.target,
            "cutters": params.cutters,
            "operation": params.operation.value,
            "solver": params.solver.value,
            "cutter_action": params.cutter_action.value,
            "apply": params.apply,
            "max_tris": self._max_tris,
        }
        result, snapshot_id, warnings = await self.run_guarded(
            "forge_boolean_operation", "modeling.boolean", payload,
            snapshot=params.snapshot and params.apply,
        )  # fmt: skip
        d = result.data
        return (
            BooleanData(
                object=ObjectInfo.model_validate(d["object"]), operation=d["operation"],
                solver=d["solver"], applied=d["applied"], cutters=d["cutters"],
                before=d["before"], after=d["after"], watertight=d.get("watertight"),
                non_manifold_edges=d.get("non_manifold_edges"), snapshot_id=snapshot_id,
            ),
            warnings,
        )  # fmt: skip

    # --- mesh edits -------------------------------------------------------------------------

    async def edit_mesh(self, params: EditMeshInput) -> tuple[EditMeshData, list[str]]:
        payload: dict[str, Any] = {
            "object": params.object,
            "operation": params.operation.value,
            "selector": params.selector.model_dump(exclude_none=True) if params.selector else None,
            "distance": params.distance,
            "thickness": params.thickness,
            "depth": params.depth,
            "offset": params.offset,
            "plane_point": params.plane_point,
            "plane_normal": params.plane_normal,
            "clear": params.clear,
            "cap": params.cap,
            "max_tris": self._max_tris,
        }
        result, snapshot_id, warnings = await self.run_guarded(
            "forge_edit_mesh", "modeling.edit_mesh", payload, snapshot=params.snapshot
        )
        d = result.data
        return (
            EditMeshData(
                object=ObjectInfo.model_validate(d["object"]), operation=d["operation"],
                details=d["details"], before=d["before"], after=d["after"], snapshot_id=snapshot_id,
            ),
            warnings,
        )  # fmt: skip

    async def cleanup(self, params: CleanupInput) -> tuple[CleanupData, list[str]]:
        payload = {
            "objects": params.objects,
            "merge_distance": params.merge_distance,
            "delete_loose": params.delete_loose,
            "dissolve_degenerate": params.dissolve_degenerate,
            "fill_holes": params.fill_holes,
            "max_hole_sides": params.max_hole_sides,
            "recalc_normals": params.recalc_normals,
            "dry_run": params.dry_run,
        }
        result, snapshot_id, warnings = await self.run_guarded(
            "forge_cleanup_mesh", "modeling.cleanup", payload,
            snapshot=params.snapshot and not params.dry_run, rollback=True,
        )  # fmt: skip
        d = result.data
        return (
            CleanupData(
                reports=d["reports"],
                dry_run=d["dry_run"],
                objects=_infos(d["objects"]),
                snapshot_id=snapshot_id,
            ),
            warnings,
        )

    async def shading(self, params: ShadingInput) -> tuple[ShadingData, list[str]]:
        payload = {
            "objects": params.objects,
            "mode": params.mode.value,
            "angle_deg": params.angle_deg,
        }
        result, _, warnings = await self.run_guarded(
            "forge_set_shading", "modeling.shading", payload, snapshot=False
        )
        d = result.data
        return ShadingData(
            mode=d["mode"], results=d["results"], objects=_infos(d["objects"])
        ), warnings

    async def set_pivot(self, params: PivotInput) -> tuple[PivotData, list[str]]:
        payload = {
            "objects": params.objects,
            "mode": params.mode.value,
            "location": params.location,
        }
        result, snapshot_id, warnings = await self.run_guarded(
            "forge_set_pivot", "modeling.set_pivot", payload,
            snapshot=params.snapshot, rollback=True,
        )  # fmt: skip
        d = result.data
        return (
            PivotData(
                mode=d["mode"],
                pivots=d["pivots"],
                objects=_infos(d["objects"]),
                snapshot_id=snapshot_id,
            ),
            warnings,
        )

    async def apply_transforms(
        self, params: ApplyTransformsInput
    ) -> tuple[ApplyTransformsData, list[str]]:
        payload = {
            "objects": params.objects, "location": params.location,
            "rotation": params.rotation, "scale": params.scale,
        }  # fmt: skip
        result, snapshot_id, warnings = await self.run_guarded(
            "forge_apply_transforms", "modeling.apply_transforms", payload,
            snapshot=params.snapshot, rollback=True,
        )  # fmt: skip
        d = result.data
        return (
            ApplyTransformsData(
                objects=_infos(d["objects"]), snapshot_id=snapshot_id, applied=d["applied"]
            ),
            warnings,
        )

    # --- object level -----------------------------------------------------------------------

    async def duplicate(self, params: DuplicateInput) -> tuple[DuplicateData, list[str]]:
        payload = {
            "names": params.names,
            "count": params.count,
            "offset": params.offset,
            "linked": params.linked,
            "name": params.name,
            "max_objects": self.limits.s.max_objects,
            "max_tris": self._max_tris,
        }
        result, _, warnings = await self.run_guarded(
            "forge_duplicate_object", "modeling.duplicate", payload, snapshot=False
        )
        d = result.data
        return (
            DuplicateData(created=d["created"], linked=d["linked"], objects=_infos(d["objects"])),
            warnings,
        )

    async def join(self, params: JoinInput) -> tuple[JoinData, list[str]]:
        payload = {"names": params.names, "target": params.target, "name": params.name}
        result, snapshot_id, warnings = await self.run_guarded(
            "forge_join_objects", "modeling.join", payload, snapshot=params.snapshot
        )
        d = result.data
        return (
            JoinData(
                object=ObjectInfo.model_validate(d["object"]),
                joined=d["joined"],
                snapshot_id=snapshot_id,
            ),
            warnings,
        )

    async def separate(self, params: SeparateInput) -> tuple[SeparateData, list[str]]:
        payload = {
            "object": params.object,
            "by": params.by.value,
            "pivot": params.pivot,
            "max_objects": self.limits.s.max_objects,
        }
        result, snapshot_id, warnings = await self.run_guarded(
            "forge_separate_objects", "modeling.separate", payload, snapshot=params.snapshot
        )
        d = result.data
        return (
            SeparateData(
                by=d["by"], names=d["names"], objects=_infos(d["objects"]), snapshot_id=snapshot_id
            ),
            warnings,
        )
