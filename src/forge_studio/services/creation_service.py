"""Characters, animations, props and maps: thin, limited calls into the Blender commands."""

from __future__ import annotations

from typing import Any

from forge_studio.models.colors import parse_color
from forge_studio.models.creation import (
    AddRigInput,
    AnimateCharacterInput,
    AnimateObjectInput,
    AnimationsData,
    CharacterData,
    ClipInfo,
    ClipKeys,
    ClipsData,
    CreateCharacterInput,
    CreateMapInput,
    CreatePropInput,
    CreateTerrainInput,
    ListAnimationsInput,
    ManageAnimationInput,
    MapData,
    PropData,
    RigInfo,
    RigKind,
    ScatterData,
    ScatterInput,
    SetKeyframesInput,
    TerrainData,
)
from forge_studio.models.objects import ObjectInfo
from forge_studio.security.limits import Limits
from forge_studio.services.modeling_service import ModelingService

COLORS = {
    RigKind.humanoid: {
        "skin": "#D99A73", "top": "#3366B2", "bottom": "#33384D", "shoes": "#592E1A",
        "hair": "#381F12",
    },
    RigKind.quadruped: {
        "skin": "#E6CCA6", "top": "#BF6629", "bottom": "#733314", "shoes": "#331F14",
        "hair": "#E6D9B3",
    },
}  # fmt: skip
CLIPS = {
    RigKind.humanoid: ["idle", "walk", "run", "jump", "attack", "wave", "dance", "sit", "fall"],
    RigKind.quadruped: ["idle", "walk", "run", "jump", "attack", "fall"],
}
INTERPOLATION = {"smooth": "BEZIER", "linear": "LINEAR", "steps": "CONSTANT"}
Found = tuple[ClipsData, list[str]]


class CreationService:
    def __init__(self, modeling: ModelingService, limits: Limits) -> None:
        self._modeling = modeling
        self._limits = limits

    async def _run(
        self, tool: str, command: str, payload: dict[str, Any], snapshot: bool = False,
        rollback: bool = False,
    ) -> tuple[dict[str, Any], str | None, list[str]]:  # fmt: skip
        result, snapshot_id, warnings = await self._modeling.run_guarded(
            tool, command, payload, snapshot=snapshot, rollback=rollback
        )
        return result.data, snapshot_id, warnings

    @property
    def _bounds(self) -> dict[str, int]:
        return {"max_tris": self._limits.s.max_tris, "max_objects": self._limits.s.max_objects}

    # --- characters ---------------------------------------------------------------------------

    async def character(self, params: CreateCharacterInput) -> tuple[CharacterData, list[str]]:
        chosen = params.colors.model_dump(exclude_none=True)
        colors = {k: parse_color(v) for k, v in {**COLORS[params.kind], **chosen}.items()}
        data, _, warnings = await self._run(
            "forge_create_character", "character.create",
            {**params.model_dump(mode="json", exclude={"colors"}), "colors": colors,
             "max_tris": self._limits.s.max_tris},
        )  # fmt: skip
        return self._character(data, params.kind, None), warnings

    async def add_rig(self, params: AddRigInput) -> tuple[CharacterData, list[str]]:
        data, snapshot_id, warnings = await self._run(
            "forge_add_rig", "character.add_rig",
            {"mesh": params.object, "kind": params.kind.value, "arms": params.arms},
            params.snapshot, True,
        )  # fmt: skip
        return self._character(data, params.kind, snapshot_id), warnings

    @staticmethod
    def _character(data: dict[str, Any], kind: RigKind, snapshot_id: str | None) -> CharacterData:
        return CharacterData(
            object=ObjectInfo.model_validate(data["object"]),
            rig=RigInfo.model_validate(data["rig"]),
            clips=CLIPS[kind], weights=data.get("weights"), snapshot_id=snapshot_id,
        )  # fmt: skip

    # --- animation ----------------------------------------------------------------------------

    @staticmethod
    def _clips(data: dict[str, Any], snapshot_id: str | None) -> ClipsData:
        return ClipsData(
            clips=[ClipInfo.model_validate(data["clip"])],
            rig=RigInfo.model_validate(data["rig"]) if data["rig"] else None,
            snapshot_id=snapshot_id,
        )

    async def animate_character(self, params: AnimateCharacterInput) -> Found:
        whole: ClipsData | None = None
        warnings: list[str] = []
        for clip in dict.fromkeys(params.clips):
            data, snapshot_id, more = await self._run(
                "forge_animate_character", "animation.character",
                {"target": params.target, "clip": clip.value, "speed": params.speed,
                 "strength": params.strength},
                params.snapshot and whole is None, whole is None,
            )  # fmt: skip
            found = self._clips(data, snapshot_id)
            if whole is None:
                whole = found
            else:
                for earlier in whole.clips:
                    earlier.active = False
                whole.clips += found.clips
            warnings += [w for w in more if w not in warnings]
        assert whole is not None  # the schema asks for at least one clip
        return whole, warnings

    async def animate_object(self, params: AnimateObjectInput) -> Found:
        data, snapshot_id, warnings = await self._run(
            "forge_animate_object", "animation.object",
            params.model_dump(mode="json", exclude={"snapshot"}), params.snapshot, True,
        )  # fmt: skip
        return self._clips(data, snapshot_id), warnings

    async def keyframes(self, params: SetKeyframesInput) -> Found:
        keys = [k.model_dump(exclude_none=True) for k in params.keyframes]
        data, snapshot_id, warnings = await self._run(
            "forge_set_keyframes", "animation.keyframes",
            {"target": params.target, "name": params.name, "keys": keys, "loop": params.loop,
             "interpolation": INTERPOLATION[params.interpolation]},
            params.snapshot, True,
        )  # fmt: skip
        return self._clips(data, snapshot_id), warnings

    async def animations(self, params: ListAnimationsInput) -> AnimationsData:
        result = await self._modeling.backend.execute("animation.list", {})
        found = AnimationsData.model_validate(result.data)
        if params.target is not None:
            rigs = [r for r in found.rigs if params.target in (r.name, *r.meshes)]
            names = {params.target, *(r.name for r in rigs)}
            found.rigs, found.clips = rigs, [c for c in found.clips if c.target in names]
        if params.keyframes_of is not None:
            keys = await self._modeling.backend.execute(
                "animation.read", {"clip": params.keyframes_of}
            )
            found.keys = ClipKeys.model_validate(keys.data)
        return found

    async def manage(self, params: ManageAnimationInput) -> tuple[ClipsData, list[str]]:
        data, snapshot_id, warnings = await self._run(
            "forge_manage_animation", "animation.manage",
            params.model_dump(mode="json", exclude={"snapshot"}),
            params.snapshot and params.action != "show",
        )  # fmt: skip
        clips = [ClipInfo.model_validate(c) for c in data["clips"]]
        return ClipsData(clips=clips, snapshot_id=snapshot_id), warnings

    # --- props and maps -----------------------------------------------------------------------

    async def prop(self, params: CreatePropInput) -> tuple[PropData, list[str]]:
        payload = params.model_dump(mode="json")
        payload["color"] = parse_color(params.color) if params.color else None
        data, _, warnings = await self._run(
            "forge_create_prop", "props.create", {**payload, "max_tris": self._limits.s.max_tris}
        )
        return PropData(object=ObjectInfo.model_validate(data["object"])), warnings

    async def terrain(self, params: CreateTerrainInput) -> tuple[TerrainData, list[str]]:
        data, _, warnings = await self._run(
            "forge_create_terrain", "world.terrain",
            {**params.model_dump(), "max_tris": self._limits.s.max_tris},
        )  # fmt: skip
        objects = [ObjectInfo.model_validate(o) for o in data["objects"]]
        return TerrainData(objects=objects), warnings

    async def scatter(self, params: ScatterInput) -> tuple[ScatterData, list[str]]:
        payload = params.model_dump(exclude={"snapshot", "max_slope_deg"})
        data, snapshot_id, warnings = await self._run(
            "forge_scatter_objects", "world.scatter",
            {**payload, "max_slope": params.max_slope_deg, **self._bounds}, params.snapshot,
        )  # fmt: skip
        return ScatterData(**data, snapshot_id=snapshot_id), warnings

    async def map(self, params: CreateMapInput) -> tuple[MapData, list[str]]:
        data, snapshot_id, warnings = await self._run(
            "forge_create_map", "world.map",
            {**params.model_dump(exclude={"snapshot"}), **self._bounds}, params.snapshot, True,
        )  # fmt: skip
        return MapData.model_validate({**data, "snapshot_id": snapshot_id}), warnings
