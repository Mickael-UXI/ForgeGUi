"""Characters, animations, props and maps: thin, limited calls into the Blender commands."""

from __future__ import annotations

import asyncio
from typing import Any

from forge_studio import roblox_clips
from forge_studio.errors import NotFound, ValidationFailed
from forge_studio.export.magic import check_model
from forge_studio.models.colors import parse_color
from forge_studio.models.creation import (
    AddRigInput,
    AnimateCharacterInput,
    AnimateObjectInput,
    AnimationsData,
    BuildModelInput,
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
    ModelData,
    PartFacts,
    PropData,
    RigInfo,
    RigKind,
    ScatterData,
    ScatterInput,
    SetKeyframesInput,
    TerrainData,
)
from forge_studio.models.creatures import (
    BuildCreatureInput,
    CreateBlockPropInput,
    CreateCreatureInput,
    CreatureData,
)
from forge_studio.models.importing import ImportModelData, ImportModelInput
from forge_studio.models.objects import ObjectInfo
from forge_studio.security.limits import Limits
from forge_studio.security.paths import PathPolicy
from forge_studio.services.character_roles import (
    ANIMAL_HORN_COLORS,
    ANIMAL_HORNS,
    COATS,
    COLORS,
    ROLES,
)
from forge_studio.services.modeling_service import ModelingService

CLIPS = {
    RigKind.humanoid: ["idle", "walk", "run", "jump", "attack", "wave", "dance", "sit", "fall"],
    RigKind.quadruped: ["idle", "walk", "run", "jump", "attack", "fall"],
}
IMPORTED = ("glb", "gltf", "fbx", "obj", "stl", "ply", "blend")
INTERPOLATION = {"smooth": "BEZIER", "linear": "LINEAR", "steps": "CONSTANT"}
Found = tuple[ClipsData, list[str]]


def _looks(params: CreateCharacterInput) -> dict[str, Any]:
    """The request, with what it leaves open filled in from the role or the animal."""
    looks = params.model_dump(mode="json", exclude={"colors", "role"})
    asked = params.model_fields_set
    chosen = params.colors.model_dump(exclude_none=True)
    colors: dict[str, str | None]
    if params.kind is RigKind.humanoid:
        role = ROLES[params.role.value] if params.role else {"colors": {}}
        looks.update({k: v for k, v in role.items() if k != "colors" and k not in asked})
        colors = {**COLORS, **role["colors"], **chosen}
    else:
        if params.role:
            raise ValidationFailed("Roles are for humanoids.", hint="Leave out role, or kind.")
        if "horns" not in asked:
            looks["horns"] = ANIMAL_HORNS.get(params.animal, "none")
        horn = ANIMAL_HORN_COLORS.get(params.animal, COLORS["horns"])
        colors = {**COLORS, "horns": horn, "eyes": None, **COATS[params.animal], **chosen}
    looks["colors"] = {k: parse_color(v) if v else None for k, v in colors.items()}
    return looks


class CreationService:
    def __init__(self, modeling: ModelingService, limits: Limits, policy: PathPolicy) -> None:
        self._policy = policy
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
        data, _, warnings = await self._run(
            "forge_create_character", "character.create",
            {**_looks(params), "max_tris": self._limits.s.max_tris},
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
            command, payload = "animation.character", {
                "target": params.target, "clip": clip.value, "speed": params.speed,
                "strength": params.strength,
            }  # fmt: skip
            if clip.value in roblox_clips.names():
                motion = await asyncio.to_thread(roblox_clips.motion, clip.value)
                command, payload = "animation.motion", {
                    "target": params.target, "name": clip.value.capitalize(),
                    "speed": params.speed, "loop": motion["loop"], "frames": motion["frames"],
                }  # fmt: skip
            data, snapshot_id, more = await self._run(
                "forge_animate_character", command, payload,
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

    # --- in studs -----------------------------------------------------------------------------

    async def creature(self, params: CreateCreatureInput) -> tuple[CreatureData, list[str]]:
        data, _, warnings = await self._run(
            "forge_create_creature", "creature.ready",
            {**params.model_dump(mode="json"), "max_tris": self._limits.s.max_tris},
        )  # fmt: skip
        return CreatureData.model_validate(data), warnings

    async def own_creature(self, params: BuildCreatureInput) -> tuple[CreatureData, list[str]]:
        payload = params.model_dump(mode="json")
        in_blocks = all(
            s.shape in {"blocks", "block_ball", "pillow"} for p in params.pieces for s in p.shapes
        )
        payload["stud"] = params.stud or (params.cell if in_blocks else params.height / 40)
        for shape in (s for p in payload["pieces"] for s in p["shapes"]):
            for key in ("colors", "cover_colors"):
                shape[key] = [parse_color(c) for c in shape[key]]
        data, _, warnings = await self._run(
            "forge_build_creature",
            "creature.build",
            {**payload, "max_tris": self._limits.s.max_tris},
        )
        return CreatureData.model_validate(data), warnings

    async def block_prop(self, params: CreateBlockPropInput) -> tuple[PropData, list[str]]:
        payload = params.model_dump(mode="json")
        payload["name"] = params.name or params.kind.replace("_", " ").title().replace(" ", "")
        data, _, warnings = await self._run(
            "forge_create_block_prop", "props.blocks",
            {**payload, "max_tris": self._limits.s.max_tris},
        )  # fmt: skip
        return PropData(object=ObjectInfo.model_validate(data["object"])), warnings

    async def imported(self, params: ImportModelInput) -> tuple[ImportModelData, list[str]]:
        path = self._policy.resolve(params.path)
        if not path.is_file():
            raise NotFound("There is no file at this path.", hint=params.path)
        kind = path.suffix.lower().lstrip(".")
        if kind not in IMPORTED:
            raise ValidationFailed(f"A {path.suffix or 'nameless'} file is not a model that can be imported.",
                                   hint=f"These can: {', '.join(IMPORTED)}.")  # fmt: skip
        self._limits.file_size(path.stat().st_size)
        good, why = await asyncio.to_thread(check_model, path, kind)
        if not good:
            raise ValidationFailed(f"This is not a {kind} file that can be used: {why}.")
        data, _, warnings = await self._run(
            "forge_import_model", "import.model",
            {**params.model_dump(mode="json"), "path": str(path), "format": kind, **self._bounds},
        )  # fmt: skip
        return ImportModelData.model_validate(data), warnings

    async def model(self, params: BuildModelInput) -> tuple[ModelData, list[str]]:
        payload = params.model_dump(mode="json", exclude={"snapshot"})
        for part in payload["parts"]:
            part["color"] = parse_color(part["color"])
        data, snapshot_id, warnings = await self._run(
            "forge_build_model", "parts.build", {**payload, "max_tris": self._limits.s.max_tris},
            params.snapshot and params.replace, True,
        )  # fmt: skip
        found = data["findings"]
        findings = [f"{name} hangs in the air: nothing touches it." for name in found["loose"]]
        findings += [
            f"{a} and {b} lie in the same plane and flicker: move one by a millimetre or more."
            for a, b in found["flicker"]
        ]
        if found["boxes"]:
            findings.append(
                f"It looks like stacked boxes ({', '.join(found['boxes'])}): give what is round in "
                "life a lathe, ball or tube, and draw curved outlines with plate."
            )
        raw = [
            p.name
            for p in params.parts
            if p.shape in {"box", "plate"} and p.bevel == 0 and not p.edge
        ]
        if raw:
            findings.append(f"No bevel, so their edges catch no light: {', '.join(raw)}.")
        return ModelData(
            object=ObjectInfo.model_validate(data["object"]), snapshot_id=snapshot_id,
            parts=[PartFacts.model_validate(p) for p in data["parts"]], findings=findings,
        ), warnings  # fmt: skip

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
