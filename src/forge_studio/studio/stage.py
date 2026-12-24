"""The 3D view: a GLB copy of the live scene, renewed after every change."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import TYPE_CHECKING, Any

from forge_studio.errors import BlenderNotFound, ForgeError
from forge_studio.ids import new_ulid
from forge_studio.logging_setup import get_logger
from forge_studio.studio.events import EventHub

if TYPE_CHECKING:
    from forge_studio.context import AppContext
    from forge_studio.models.render import RenderPreviewInput

log = get_logger("studio.stage")
WAIT_S = 0.12  # several changes in a row become one export
MAX_OBJECTS = 500
MAX_GLB_BYTES = 200_000_000


class Stage:
    def __init__(self, app: AppContext, hub: EventHub) -> None:
        self._app = app
        self._hub = hub
        self.path: Path = app.home / "studio" / "stage.glb"
        self.state: dict[str, Any] = {
            "version": 0, "blender": "starting", "problem": None, "project": None,
            "objects": [], "totals": {}, "bounds": None, "has_model": False, "unsaved": False,
            "rigs": [], "clips": [], "maps": [],
        }  # fmt: skip
        self._dirty = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._task = asyncio.create_task(self._follow())
        self.changed()

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)

    def changed(self) -> None:
        self._dirty.set()

    async def _follow(self) -> None:
        while True:
            await self._dirty.wait()
            await asyncio.sleep(WAIT_S)
            self._dirty.clear()
            try:
                await self.refresh()
            except Exception:  # the view must not take the app down; the next change tries again
                log.exception("the 3D view could not be renewed")

    async def refresh(self) -> None:
        try:
            state = await self._read()
        except ForgeError as exc:
            state = {
                "blender": "missing" if isinstance(exc, BlenderNotFound) else "failed",
                "problem": {"code": exc.code, "message": exc.message, "hint": exc.hint},
            }
        self.state = {**self.state, **state, "version": self.state["version"] + 1}
        self._hub.publish("stage", **self.state)

    async def view(self, params: RenderPreviewInput) -> bytes:
        self._app.limits.render_resolution(params.width, params.height)
        self._app.limits.render_samples(params.samples)
        if params.clip:
            await self._app.backend.execute(
                "animation.manage",
                {"clip": params.clip, "action": "show", "time": params.clip_time},
            )
        path = self.path.with_name(f"view-{new_ulid()}.png")
        try:
            await self._app.backend.execute(
                "render.preview",
                {
                    "path": str(path), "engine": params.engine.value, "view": params.view.value,
                    **params.model_dump(
                        include={"width", "height", "samples", "objects", "transparent", "look", "turn", "rise",
                                 "zoom", "lens", "tilt", "floor"}
                    ),
                },
            )  # fmt: skip
            return await asyncio.to_thread(path.read_bytes)
        finally:
            path.unlink(missing_ok=True)

    async def _read(self) -> dict[str, Any]:
        found = await self._app.backend.execute(
            "inspect.scene", {"limit": MAX_OBJECTS, "offset": 0}
        )
        moving = await self._app.backend.execute("animation.list", {})
        has_model = bool(found.data["totals"]["meshes"])
        problem = None
        if has_model:
            await self._app.backend.execute(
                "export.asset",
                {
                    "path": str(self.path), "format": "glb", "objects": None,
                    "apply_modifiers": True, "y_up": True, "overwrite": True,
                },
            )  # fmt: skip
            if self.path.stat().st_size > MAX_GLB_BYTES:
                has_model = False
                problem = {
                    "code": "TOO_BIG_TO_SHOW",
                    "message": "This scene is too large for the live view.",
                    "hint": "It is safe in the project. Hide or simplify objects to see it here.",
                }
        project = self._app.projects.active
        return {
            "blender": "ready",
            "problem": problem,
            "project": {"slug": project.slug, "name": project.name} if project else None,
            "objects": [
                {key: item.get(key) for key in
                 ("name", "type", "location", "rotation_deg", "dimensions_m", "tris", "materials", "visible")}
                for item in found.data["objects"]
            ],
            "totals": found.data["totals"],
            "bounds": found.data["bounds_world"],
            "has_model": has_model,
            "unsaved": self._app.projects.unsaved,
            "rigs": moving.data["rigs"],
            "clips": moving.data["clips"],
            "maps": self._app.game_maps.names(),
        }  # fmt: skip
