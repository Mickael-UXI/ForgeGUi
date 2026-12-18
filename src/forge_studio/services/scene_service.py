"""Scene operations: create/transform/delete objects and inspect the scene."""

from __future__ import annotations

from typing import Any

from forge_studio.backends.base import BlenderBackend
from forge_studio.errors import LimitExceeded
from forge_studio.logging_setup import correlation_id_var
from forge_studio.models.colors import parse_color
from forge_studio.models.objects import (
    CreateObjectData,
    CreateObjectInput,
    DeleteData,
    DeleteInput,
    InspectData,
    ObjectInfo,
    TransformData,
    TransformInput,
)
from forge_studio.projects.store import Store
from forge_studio.security.limits import Limits
from forge_studio.services.project_service import ProjectService


def _info(raw: dict[str, Any]) -> ObjectInfo:
    return ObjectInfo.model_validate(raw)


class SceneService:
    def __init__(
        self, backend: BlenderBackend, projects: ProjectService, limits: Limits, store: Store
    ) -> None:
        self.backend = backend
        self.projects = projects
        self.limits = limits
        self.store = store

    async def _finish_mutation(self) -> None:
        self.projects.mark_dirty()
        await self.projects.autosave()

    async def create_object(self, params: CreateObjectInput) -> tuple[CreateObjectData, list[str]]:
        project, auto_created = await self.projects.ensure_active()
        for count in (params.segments, params.rings):
            if count is not None:
                self.limits.segments(count)
        if params.text:
            self.limits.text_chars(len(params.text))
        counts = (await self.backend.execute("modeling.object_counts", {})).data
        self.limits.object_count(int(counts["objects"]), 1)

        payload: dict[str, Any] = {
            "primitive": params.primitive.value,
            "name": params.name,
            "dimensions": params.dimensions,
            "location": params.location,
            "rotation_deg": params.rotation_deg,
            "segments": params.segments,
            "rings": params.rings,
            "subdivisions": params.subdivisions,
            "minor_ratio": params.minor_ratio,
            "turns": params.turns,
            "text": params.text,
            "pivot": params.pivot.value,
            "collection": params.collection,
            "smooth": params.smooth,
            "color": parse_color(params.color) if params.color else None,
            "roughness": params.roughness,
            "metallic": params.metallic,
        }
        result = await self.backend.execute("modeling.create_primitive", payload)
        obj = result.data["object"]
        try:
            self.limits.tris(int(counts.get("tris", 0)) + int(obj.get("tris", 0)))
        except LimitExceeded:
            # The triangle count is only known once the mesh exists, so roll it back: a
            # rejected request must leave the scene exactly as it was.
            await self.backend.execute("modeling.delete_objects", {"names": [obj["name"]]})
            raise
        await self._finish_mutation()
        warnings = list(result.warnings)
        if auto_created:
            warnings.append(
                f"No project was active, so the project '{project.slug}' was created automatically."
            )
        data = CreateObjectData(
            object=_info(obj), manifest=result.data["manifest"], project=project.slug
        )
        return data, warnings

    async def transform(self, params: TransformInput) -> TransformData:
        await self.projects.ensure_active()
        result = await self.backend.execute(
            "modeling.transform_objects",
            {
                "names": params.names,
                "location": params.location,
                "rotation_deg": params.rotation_deg,
                "scale": params.scale,
                "mode": params.mode,
            },
        )
        await self._finish_mutation()
        return TransformData(objects=[_info(o) for o in result.data["objects"]])

    async def delete(self, params: DeleteInput) -> DeleteData:
        project, _ = await self.projects.ensure_active()
        existing = await self.backend.execute("inspect.objects", {"names": params.names})
        if params.dry_run:
            return DeleteData(deleted=[o["name"] for o in existing.data["objects"]], dry_run=True)
        backup = await self.projects.backup_live_scene("pre-delete")
        result = await self.backend.execute("modeling.delete_objects", {"names": params.names})
        # Audited after success so the log never claims a deletion that did not happen.
        self.store.audit(
            "object.delete", project_id=project.id, target=",".join(params.names[:20]),
            details={"count": len(params.names), "backup": backup},
            correlation_id=correlation_id_var.get(),
        )  # fmt: skip
        await self._finish_mutation()
        return DeleteData(
            deleted=result.data["deleted"],
            dry_run=False,
            backup=backup,
            orphan_meshes_removed=result.data["orphan_meshes_removed"],
        )

    async def inspect_objects(self, names: list[str]) -> InspectData:
        project = self.projects.active
        result = await self.backend.execute("inspect.objects", {"names": names})
        data = result.data
        return InspectData(
            objects=[_info(o) for o in data["objects"]],
            totals=data["totals"],
            bounds_world=data["bounds_world"],
            project=project.slug if project else None,
        )

    async def inspect_scene(self, limit: int, offset: int) -> InspectData:
        project = self.projects.active
        result = await self.backend.execute("inspect.scene", {"limit": limit, "offset": offset})
        data = result.data
        return InspectData(
            objects=[_info(o) for o in data["objects"]],
            totals=data["totals"],
            bounds_world=data["bounds_world"],
            scene=data["scene"],
            truncated=data["truncated"],
            next_offset=data.get("next_offset"),
            total_object_count=data["total_object_count"],
            collections=data["collections"],
            materials=data["materials"],
            project=project.slug if project else None,
        )
