"""Maps for games: planned in studs, built in Blender, and written as files for Roblox Studio."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from forge_studio.errors import NotFound, ValidationFailed
from forge_studio.maps import Plan, Wish, plan_map, roblox
from forge_studio.maps.parts import STUD, Place
from forge_studio.models.common import Artifact
from forge_studio.models.maps import CreateGameMapInput, GameMapData
from forge_studio.roblox.tree import to_xml
from forge_studio.security.limits import Limits
from forge_studio.security.paths import (
    atomic_write_bytes,
    atomic_write_json,
    sanitize_filename,
    sha256_file,
    versioned_path,
)
from forge_studio.services.modeling_service import ModelingService
from forge_studio.services.project_service import ProjectService

FONT = Path(__file__).parents[1] / "media" / "fonts" / "LilitaOne.ttf"
ROOMY = {"compact": 0.8, "normal": 1.0, "large": 1.35}


def wish_of(params: CreateGameMapInput) -> Wish:
    return Wish(
        game=params.game, theme=params.theme, places=params.places, slots=params.slots,
        roomy=ROOMY[params.size], density=params.density, seed=params.seed,
        language=params.language, title=params.title, zones=tuple(params.zones),
        studs=params.studs,
    )  # fmt: skip


def in_blender(spot: Place) -> list[float]:
    x, y, z = (round(v * STUD, 2) for v in spot.at)
    return [x, -z, y, round(spot.yaw + 180) % 360]


class GameMapService:
    def __init__(self, modeling: ModelingService, projects: ProjectService, limits: Limits) -> None:
        self._modeling = modeling
        self._projects = projects
        self._limits = limits

    async def create(
        self, params: CreateGameMapInput
    ) -> tuple[GameMapData, list[Artifact], list[str]]:
        plan = await asyncio.to_thread(plan_map, wish_of(params))
        limits = self._limits.s
        result, snapshot_id, warnings = await self._modeling.run_guarded(
            "forge_create_game_map", "world.parts",
            {"name": params.name, "replace": params.replace, "font": str(FONT),
             "max_objects": limits.max_objects, "max_tris": limits.max_tris, **plan.as_json()},
            snapshot=params.snapshot, rollback=True,
        )  # fmt: skip
        art, kept = await self._write(params, plan)
        data = GameMapData(
            collection=result.data["collection"], game=plan.game, theme=plan.theme, look=plan.light,
            size_studs=[round(plan.width), round(plan.depth)], objects=result.data["objects"],
            tris=result.data["tris"], places={p.name: in_blender(p) for p in plan.places},
            roblox_model=art[0].path, roblox_place=art[1].path, roblox_parts=plan.count(),
            snapshot_id=snapshot_id,
        )  # fmt: skip
        if params.zones and params.game not in ("simulator", "lane"):
            said = "Only a simulator and a lane have zones, so 'zones' changed nothing."
            warnings = [*warnings, said]
        return data, art, [*warnings, *kept]

    def names(self) -> list[str]:
        """The maps of the open project that were made here."""
        folder = self._folder()
        found = (
            [_wish(path).get("name") for path in sorted(folder.glob("*.json"))] if folder else []
        )
        return [name for name in found if isinstance(name, str)]

    def again(self, name: str) -> Plan:
        """The plan of a map that was made before. The same wish always gives the same map."""
        folder = self._folder()
        wish = _wish(folder / _file(name)) if folder else {}
        if wish.get("name") != name:
            known = ", ".join(self.names())
            raise NotFound(
                f"There is no map '{name}' in this project.",
                hint=f"There are: {known}." if known else "forge_create_game_map makes one.",
            )
        try:
            return plan_map(wish_of(CreateGameMapInput.model_validate(wish)))
        except ValidationError as exc:
            raise ValidationFailed(
                f"The recipe of the map '{name}' cannot be read any more.",
                hint="Build it again with forge_create_game_map and replace.",
            ) from exc

    def _folder(self) -> Path | None:
        project = self._projects.active
        return self._projects.manager.directory(project) / "exports" / "maps" if project else None

    async def _write(
        self, params: CreateGameMapInput, plan: Plan
    ) -> tuple[list[Artifact], list[str]]:
        """The model, a place to try it in, and the recipe from which both can be made again."""
        project, _ = await self._projects.ensure_folder()
        root = self._projects.manager.directory(project)
        folder = self._projects.policy.resolve(root / "exports" / "maps", within=root)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / _file(params.name)
        texts = await asyncio.to_thread(
            lambda: {
                "rbxmx": to_xml([roblox.model(plan, params.name)]),
                "rbxlx": to_xml(roblox.place(plan, params.name)),
            }
        )
        made_before = _recipe(path).get("files", {})
        art, warnings = [], []
        for kind, text in texts.items():
            file = path.with_suffix(f".{kind}")
            if file.exists() and sha256_file(file) != made_before.get(file.name):
                kept = versioned_path(file)
                file.replace(kept)
                warnings.append(f"{file.name} had been changed; that version is now {kept.name}.")
            data = text.encode()
            atomic_write_bytes(file, data, overwrite=True)
            art.append(
                Artifact(path=str(file), kind=kind, size_bytes=len(data), sha256=sha256_file(file))
            )
        wish = params.model_dump(mode="json", exclude={"replace", "snapshot"})
        files = {Path(a.path).name: a.sha256 for a in art}
        atomic_write_json(path, {"game_map": wish, "files": files}, overwrite=True)
        return art, warnings


def _file(name: str) -> str:
    return sanitize_filename(name, fallback="Map") + ".json"


def _recipe(path: Path) -> dict[str, Any]:
    """What stands in the file, as far as it is one. Anybody can write into it."""
    try:
        found = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    return (
        {k: v for k, v in found.items() if isinstance(v, dict)} if isinstance(found, dict) else {}
    )


def _wish(path: Path) -> dict[str, Any]:
    return dict(_recipe(path).get("game_map", {}))
