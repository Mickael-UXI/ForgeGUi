"""Active-project state, saves, autosave, backups and worker state recovery."""

from __future__ import annotations

import asyncio
import shutil
import time
from pathlib import Path

from forge_studio.backends.base import BlenderBackend
from forge_studio.config import ForgeSettings
from forge_studio.errors import ForgeError, NoActiveProject
from forge_studio.logging_setup import correlation_id_var, get_logger
from forge_studio.models.project import ProjectRecord
from forge_studio.models.system import ProjectData
from forge_studio.projects.manager import ProjectManager
from forge_studio.security.paths import PathPolicy, sha256_file

log = get_logger("services.project")
CLOSING_S = 30.0  # a scene that takes longer than this to write does not hold up the end
SCRATCH_NAME = "scratch"
SCRATCH_ABOUT = "Automatically created because no project was active."


class ProjectService:
    def __init__(
        self,
        settings: ForgeSettings,
        manager: ProjectManager,
        backend: BlenderBackend,
        policy: PathPolicy,
    ) -> None:
        self._settings = settings
        self.manager = manager
        self.backend = backend
        self.policy = policy
        self.active: ProjectRecord | None = None
        self._last_autosave = 0.0
        self._autosave_pending = False  # a mutation was skipped by the throttle
        self._dirty = False
        backend.add_restart_hook(self._on_worker_ready)

    # --- state recovery ---------------------------------------------------------------------

    async def _on_worker_ready(self, restarted: bool) -> None:
        """A fresh worker starts with Blender's default cube scene; make it match our state: the
        newest work of the project, or an empty scene. A project that was opened before Blender
        ran gets its scene here too.
        """
        execute = getattr(self.backend, "execute_locked", None)
        if execute is None:  # a backend without a restart-safe path cannot be restored
            return
        source: Path | None = None
        if self.active is not None:
            source, self._dirty = self.manager.newest_scene(self.active)
        if source is not None:
            log.warning("loading the project's scene into a new worker from %s", source.name)
            await execute("scene.open_blend", {"path": str(source)}, during_start=True)
        else:
            await execute("scene.reset", {}, during_start=True)

    # --- active project -----------------------------------------------------------------------

    def require_active(self) -> ProjectRecord:
        if self.active is None:
            raise NoActiveProject("No project is active.")
        return self.active

    async def ensure_active(self) -> tuple[ProjectRecord, bool]:
        """Return the active project, creating/opening a 'scratch' project if none is active."""
        if self.active is not None:
            return self.active, False
        existing = self.manager.store.get_project(SCRATCH_NAME)
        if existing is not None:
            await self.open(existing.slug)
            return self.require_active(), False
        await self.create(SCRATCH_NAME, SCRATCH_ABOUT)
        return self.require_active(), True

    async def ensure_folder(self) -> tuple[ProjectRecord, bool]:
        """Like :meth:`ensure_active`, for files that need no scene, such as sounds and sprites.

        It does not start Blender: when that starts later, :meth:`_on_worker_ready` loads the scene.
        """
        if self.active is not None or self.backend.info().running:
            return await self.ensure_active()
        existing = self.manager.store.get_project(SCRATCH_NAME)
        self.active = (
            self.manager.get(existing.slug)
            if existing is not None
            else self.manager.create(SCRATCH_NAME, SCRATCH_ABOUT)
        )
        return self.active, existing is None

    async def _leave_active(self) -> None:
        """Never lose unsaved work when switching projects: back it up first, and leave it where
        :meth:`open` finds it."""
        if self.active is not None and self._dirty:
            backup = Path(await self.backup_live_scene("unsaved-on-switch"))
            await asyncio.to_thread(shutil.copyfile, backup, self._unsaved(self.active))
            self._autosave_pending = False

    def _unsaved(self, project: ProjectRecord) -> Path:
        path = self.manager.autosave_path(project)
        path.parent.mkdir(exist_ok=True)
        return path

    async def keep_unsaved(self) -> None:
        """The app ends: what was not saved is there again when the project is opened."""
        if self._dirty and self.active is not None and self.backend.info().running:
            await self.autosave(force=True, timeout_s=CLOSING_S)

    async def create(self, name: str, description: str = "", activate: bool = True) -> ProjectData:
        record = self.manager.create(name, description)
        if activate:
            await self._leave_active()
            self.active = record
            await self.backend.execute("scene.reset", {})
            self._dirty = False
        return self._summary(record, active=activate, objects=0 if activate else None)

    async def open(self, ref: str) -> ProjectData:
        record = self.manager.get(ref)
        await (
            self._leave_active()
        )  # also when re-opening the active project: unsaved edits are backed up
        blend, unsaved = self.manager.newest_scene(record)
        if blend is not None:
            result = await self.backend.execute("scene.open_blend", {"path": str(blend)})
            objects = int(result.data.get("objects", 0))
        else:
            await self.backend.execute("scene.reset", {})
            objects = 0
        self.active = record
        self._dirty = unsaved
        return self._summary(
            record, active=True, objects=objects, blend=blend,
            note="The newest work in this project is not saved yet." if unsaved else None,
        )  # fmt: skip

    async def close(self) -> None:
        """No project is open any more, and the scene is empty."""
        await self._leave_active()
        self.active = None
        self._dirty = False
        if self.backend.info().running:
            await self.backend.execute("scene.reset", {})

    async def save(self, name: str | None, overwrite: bool) -> ProjectData:
        record = self.require_active()
        target = self.manager.blend_path_for_save(record, name, overwrite)
        versioned = target != self.manager.blend_path_for_save(record, name, True)
        backup = None
        if target.exists():  # only reachable with overwrite=True: keep the old file recoverable
            backup_dir = self.manager.new_backup_dir(record, "pre-overwrite")
            backup_path = backup_dir / target.name
            backup_path.write_bytes(target.read_bytes())
            backup = str(backup_path)
            self.manager.store.audit(
                "blend.overwrite", project_id=record.id, target=target.name,
                details={"backup": backup}, correlation_id=correlation_id_var.get(),
            )  # fmt: skip
        resolved = self.policy.resolve(target, within=self.manager.directory(record))
        await self.backend.execute("scene.save_blend", {"path": str(resolved)})
        self.manager.record_blend(record, resolved)
        self.active = self.manager.get(record.id)
        self.manager.prune_backups(record)
        self._dirty = self._autosave_pending = False
        self.manager.autosave_path(record).unlink(missing_ok=True)  # the saved file is newer
        return self._summary(
            self.active,
            active=True,
            blend=resolved,
            backup=backup,
            note="An earlier file exists, so this was saved as a new version "
            "(files are never overwritten unless overwrite=true)."
            if versioned
            else None,
        )

    # --- autosave and backups --------------------------------------------------------------

    @property
    def unsaved(self) -> bool:
        """The live scene has changes that no saved project file holds."""
        return self._dirty

    def mark_dirty(self) -> None:
        self._dirty = True

    async def autosave(self, *, force: bool = False, timeout_s: float | None = None) -> None:
        """Snapshot the live scene so a worker crash loses little work.

        Saves are throttled (``worker.autosave_min_interval_s``) so bursts of edits do not rewrite
        the .blend every time. A throttled call only records that a snapshot is owed; it is paid
        by the next unthrottled autosave or by ``flush_autosave()`` before a risky long job.
        """
        if self.active is None or not self._settings.worker.autosave:
            return
        interval = self._settings.worker.autosave_min_interval_s
        if not force and time.monotonic() - self._last_autosave < interval:
            self._autosave_pending = True
            return
        path = self._unsaved(self.active)
        try:
            await self.backend.execute("scene.save_blend", {"path": str(path)}, timeout_s=timeout_s)
            self._last_autosave = time.monotonic()
            self._autosave_pending = False
        except ForgeError as exc:  # autosave must never fail the user's real operation
            self._autosave_pending = True
            log.warning("autosave failed: %s", exc.message)

    async def flush_autosave(self) -> None:
        """Write the owed snapshot now. Called before renders/exports, the jobs that can be
        cancelled (worker killed) or time out, so a restart restores everything made so far."""
        if self._autosave_pending:
            await self.autosave(force=True)

    async def backup_live_scene(self, reason: str) -> str:
        """Write the current in-memory scene (including unsaved work) to backups/."""
        record = self.require_active()
        directory = self.manager.new_backup_dir(record, reason)
        target = directory / "scene.blend"
        await self.backend.execute("scene.save_blend", {"path": str(target)})
        self.manager.prune_backups(record)
        return str(target)

    def _summary(
        self,
        record: ProjectRecord,
        *,
        active: bool,
        objects: int | None = None,
        blend: Path | None = None,
        backup: str | None = None,
        note: str | None = None,
    ) -> ProjectData:
        size = sha = None
        if blend is not None and blend.is_file():
            size, sha = blend.stat().st_size, sha256_file(blend)
        return ProjectData(
            project=record,
            directory=str(self.manager.directory(record)),
            active=active,
            blend_file=str(blend) if blend else None,
            objects_in_scene=objects,
            size_bytes=size,
            sha256=sha,
            backup=backup,
            note=note,
        )
