"""Blender discovery and health, used by `forge_check_blender` and `forge-studio-mcp doctor`."""

from __future__ import annotations

from forge_studio.backends.base import BlenderBackend
from forge_studio.backends.discovery import LaunchSpec, resolve_launch
from forge_studio.config import MIN_TESTED_BLENDER, ForgeSettings
from forge_studio.errors import ForgeError
from forge_studio.models.system import CheckBlenderData


class BlenderService:
    def __init__(self, settings: ForgeSettings, backend: BlenderBackend) -> None:
        self.settings = settings
        self.backend = backend

    def discover(self) -> tuple[LaunchSpec | None, ForgeError | None]:
        try:
            return resolve_launch(self.settings), None
        except ForgeError as exc:  # none installed, or the configured path is wrong
            return None, exc

    async def check(self, start_worker: bool) -> CheckBlenderData:
        spec, error = self.discover()
        if spec is None:
            return CheckBlenderData(
                found=False,
                notes=[error.message if error else "Blender not found."]
                + ([error.hint] if error and error.hint else []),
            )
        notes = list(spec.notes)
        data = CheckBlenderData(
            found=True, mode=spec.mode, executable=str(spec.executable), source=spec.source,
            detected_version=".".join(map(str, spec.version)) if spec.version else None,
            notes=notes,
        )  # fmt: skip
        if spec.version is not None:
            data.within_tested_range = spec.version[:2] >= MIN_TESTED_BLENDER
        if start_worker:
            await self.backend.start()
            result = await self.backend.execute("scene.info", {})
            info = self.backend.info()
            data.scene_info = result.data
            data.worker = await self.backend.ping()
            data.available_commands = len(info.commands)
            version = tuple(info.blender_version or ())
            data.detected_version = info.blender_version_string or data.detected_version
            if version:
                data.within_tested_range = version[:2] >= MIN_TESTED_BLENDER
                if not data.within_tested_range:
                    notes.append(
                        f"Blender {'.'.join(map(str, version))} is older than the tested range "
                        f"{MIN_TESTED_BLENDER[0]}.{MIN_TESTED_BLENDER[1]}+."
                    )
        return data
