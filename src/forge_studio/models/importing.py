"""Models of the import tool."""

from __future__ import annotations

from pydantic import BaseModel, Field

from forge_studio.models.common import ToolInput
from forge_studio.models.objects import ObjectInfo


class ImportModelInput(ToolInput):
    path: str = Field(
        min_length=1, max_length=4000, description="Full path of a glb, gltf, fbx, obj, stl, ply "
        "or blend file. Files that the user attached say theirs."
    )  # fmt: skip
    name: str | None = Field(
        None, min_length=1, max_length=50, description="Name for the whole model. Several loose "
        "objects get an empty of this name as their parent."
    )  # fmt: skip
    height: float | None = Field(
        None, gt=0.001, le=10_000, description="Make the whole model this tall, in metres. Leave "
        "it out to keep the size of the file."
    )  # fmt: skip
    location: tuple[float, float, float] | None = Field(
        None, description="Where the middle of its underside stands. Leave it out to keep the "
        "place that the file says."
    )  # fmt: skip


class ImportedRig(BaseModel):
    name: str
    bones: int


class ImportModelData(BaseModel):
    objects: list[ObjectInfo] = Field(description="The meshes, at most 60 of them.")
    object_count: int
    top: list[str] = Field(description="Those without a parent: move these to move everything.")
    rigs: list[ImportedRig]
    clips: list[str]
    tris: int
    materials: list[str]
    size_m: list[float]
    bounds: dict[str, list[float]]
