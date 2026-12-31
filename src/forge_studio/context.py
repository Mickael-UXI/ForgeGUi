"""Application context: every long-lived object, created once per server process."""

from __future__ import annotations

import time
from collections.abc import Callable

from forge_studio.backends.base import BlenderBackend
from forge_studio.backends.headless import HeadlessBackend
from forge_studio.config import ForgeSettings
from forge_studio.jobs import JobManager
from forge_studio.logging_setup import get_logger
from forge_studio.projects import Database, ProjectManager, Store
from forge_studio.security import Limits, PathPolicy
from forge_studio.services.bake_service import BakeService
from forge_studio.services.blender_service import BlenderService
from forge_studio.services.creation_service import CreationService
from forge_studio.services.export_service import ExportService
from forge_studio.services.game_map_service import GameMapService
from forge_studio.services.game_starter_service import GameStarterService
from forge_studio.services.material_service import MaterialService
from forge_studio.services.media_service import MediaService
from forge_studio.services.modeling_service import ModelingService
from forge_studio.services.project_service import ProjectService
from forge_studio.services.qc_service import QcService
from forge_studio.services.render_service import RenderService
from forge_studio.services.scene_service import SceneService
from forge_studio.services.snapshot_service import SnapshotService
from forge_studio.services.uv_service import UVService
from forge_studio.services.video_service import VideoService
from forge_studio.tools.registry import ToolCallEvent

log = get_logger("context")


class AppContext:
    """Wires settings, persistence, the Blender backend and the services together."""

    def __init__(self, settings: ForgeSettings, backend: BlenderBackend | None = None) -> None:
        self.settings = settings
        self.home = settings.resolved_home
        self.home.mkdir(parents=True, exist_ok=True)
        self.started_at = time.time()
        self.on_tool_call: Callable[[ToolCallEvent], None] | None = None  # set by the gateway
        self.policy = PathPolicy([self.home, *settings.import_dirs, *settings.export_dirs])
        self.limits = Limits(settings.limits)

        self.db = Database(self.home / "forge.db")
        self.db_version = self.db.migrate()
        self.store = Store(self.db)
        interrupted = self.store.fail_interrupted_jobs()
        if interrupted:
            log.warning("marked %d interrupted job(s) from a previous run as failed", interrupted)

        self.projects_manager = ProjectManager(
            self.home, self.store, self.policy, settings.projects
        )
        recovery = self.projects_manager.recover(settings.limits.tmp_cap_mb)
        if recovery["orphans_removed"] or recovery["tmp_removed"]:
            log.info("startup recovery: %s", recovery)

        self.backend: BlenderBackend = backend or HeadlessBackend(
            settings, allowed_roots=lambda: [str(r) for r in self.policy.roots]
        )
        self.jobs = JobManager(
            self.store, settings.jobs.max_concurrent, settings.jobs.default_timeout_s
        )
        self.projects = ProjectService(settings, self.projects_manager, self.backend, self.policy)
        self.scene = SceneService(self.backend, self.projects, self.limits, self.store)
        self.snapshots = SnapshotService(settings.projects, self.backend, self.projects, self.store)
        self.modeling = ModelingService(self.backend, self.projects, self.snapshots, self.limits)
        self.uv = UVService(self.backend, self.modeling)
        self.creation = CreationService(self.modeling, self.limits, self.policy)
        self.game_maps = GameMapService(self.modeling, self.projects, self.limits)
        self.game_starters = GameStarterService(self.projects)
        self.media = MediaService(self.projects)
        self.materials = MaterialService(
            self.backend,
            self.modeling,
            self.projects,
            self.jobs,
            self.limits,
            self.policy,
            self.home,
        )
        self.qc = QcService(
            self.backend, self.projects, self.modeling, self.uv, self.store, self.policy
        )
        self.baking = BakeService(self.backend, self.projects, self.jobs, self.limits, self.policy)
        self.render = RenderService(self.backend, self.projects, self.jobs, self.limits)
        self.video = VideoService(self.backend, self.projects, self.media, self.jobs, self.limits)
        self.exports = ExportService(
            self.backend, self.projects, self.jobs, self.limits, self.store
        )
        self.blender = BlenderService(settings, self.backend)

    async def aclose(self) -> None:
        """Stop jobs, then the Blender worker, then the database (reverse of startup)."""
        await self.jobs.shutdown()
        await self.projects.keep_unsaved()
        await self.backend.stop()
        self.db.close()
