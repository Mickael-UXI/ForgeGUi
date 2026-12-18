"""UV operations: generate, inspect, manage maps (thin layer over the Blender ``uv.*`` commands)."""

from __future__ import annotations

from forge_studio.backends.base import BlenderBackend
from forge_studio.models.objects import ObjectInfo
from forge_studio.models.uv import (
    GenerateUVData,
    GenerateUVInput,
    InspectUVData,
    InspectUVInput,
    ManageUVData,
    ManageUVInput,
    UVAction,
)
from forge_studio.services.modeling_service import ModelingService


class UVService:
    def __init__(self, backend: BlenderBackend, modeling: ModelingService) -> None:
        self.backend = backend
        self.modeling = modeling

    async def generate(self, params: GenerateUVInput) -> tuple[GenerateUVData, list[str]]:
        payload = {
            "objects": params.objects,
            "method": params.method.value,
            "uv_map": params.uv_map,
            "overwrite": params.overwrite,
            "make_active": params.make_active,
            "angle_limit_deg": params.angle_limit_deg,
            "seams": params.seams.value,
            "seam_angle_deg": params.seam_angle_deg,
            "unwrap_algorithm": params.unwrap_algorithm.value,
            "axis": params.axis.value,
            "pack": params.pack,
            "rotate_islands": params.rotate_islands,
            "equalize_density": params.equalize_density,
            "margin_px": params.margin_px,
            "texture_size": params.texture_size,
            "target_texel_density": params.target_texel_density,
        }
        result, snapshot_id, warnings = await self.modeling.run_guarded(
            "forge_generate_uv", "uv.generate", payload,
            snapshot=params.snapshot, rollback=True,
        )  # fmt: skip
        d = result.data
        return (
            GenerateUVData(
                reports=d["reports"],
                objects=[ObjectInfo.model_validate(o) for o in d["objects"]],
                snapshot_id=snapshot_id,
            ),
            warnings,
        )

    async def inspect(self, params: InspectUVInput) -> tuple[InspectUVData, list[str]]:
        result = await self.backend.execute(
            "uv.inspect",
            {
                "objects": params.objects,
                "uv_map": params.uv_map,
                "texture_size": params.texture_size,
                "margin_px": params.margin_px,
            },
        )
        return InspectUVData(results=result.data["results"]), list(result.warnings)

    async def manage(self, params: ManageUVInput) -> tuple[ManageUVData, list[str]]:
        payload = {
            "object": params.object,
            "action": params.action.value,
            "name": params.name,
            "new_name": params.new_name,
        }
        if params.action is UVAction.list:
            result = await self.backend.execute("uv.manage", payload)
            snapshot_id = None
            warnings = list(result.warnings)
        else:
            destructive = params.action in (UVAction.remove, UVAction.rename)
            result, snapshot_id, warnings = await self.modeling.run_guarded(
                "forge_manage_uv_textures", "uv.manage", payload,
                snapshot=params.snapshot and destructive,
            )  # fmt: skip
        d = result.data
        return (
            ManageUVData(
                object=d["object"],
                action=params.action,
                uv_maps=d["uv_maps"],
                snapshot_id=snapshot_id,
            ),
            warnings,
        )
