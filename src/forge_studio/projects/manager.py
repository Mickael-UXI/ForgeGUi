"""Project directories on disk: creation, layout, versioned saves, backups, temp cleanup.

Layout (see docs/architecture.md)::

    <FORGE_HOME>/projects/<slug>/
        project.json   blend/   assets/<asset-id>/{exports,previews,reports,source,textures}
        renders/       backups/<timestamp>_<reason>/       snapshots/<id>/{scene.blend,meta.json}       tmp/
"""

from __future__ import annotations

import json
import shutil
import time
from datetime import UTC, datetime
from pathlib import Path

from forge_studio import __version__
from forge_studio.config import ProjectsSettings
from forge_studio.errors import ProjectExists, ProjectNotFound
from forge_studio.logging_setup import get_logger
from forge_studio.models.project import ProjectRecord
from forge_studio.projects.store import Store
from forge_studio.security.paths import (
    PathPolicy,
    atomic_write_json,
    sanitize_filename,
    slugify,
    versioned_path,
)

log = get_logger("projects.manager")

PROJECT_SCHEMA_VERSION = 1
SUBDIRS = ("blend", "assets", "renders", "backups", "snapshots", "tmp")


class ProjectManager:
    def __init__(
        self, home: Path, store: Store, policy: PathPolicy, settings: ProjectsSettings
    ) -> None:
        self.home = home
        self.store = store
        self.policy = policy
        self.settings = settings
        self.projects_root = home / "projects"
        self.projects_root.mkdir(parents=True, exist_ok=True)

    # --- lookup ---------------------------------------------------------------------------

    def get(self, ref: str) -> ProjectRecord:
        """Find a project by id, slug or display name ("Magic Chest" finds ``magic-chest``)."""
        record = self.store.get_project(ref)
        if record is None:
            # The name must match too: different names can share a slug ("???" becomes "project").
            named = self.store.get_project(slugify(ref))
            if named is not None and named.name.strip().casefold() == ref.strip().casefold():
                record = named
        if record is None:
            raise ProjectNotFound(f"No project '{ref}'.", details={"project": ref})
        return record

    def list(self, include_archived: bool = False) -> list[ProjectRecord]:
        return self.store.list_projects(include_archived)

    def directory(self, project: ProjectRecord) -> Path:
        return self.home / project.rel_path

    # --- lifecycle ------------------------------------------------------------------------

    def create(self, name: str, description: str = "") -> ProjectRecord:
        slug = slugify(name)
        if self.store.get_project(slug) is not None:
            raise ProjectExists(f"A project named '{slug}' already exists.", details={"slug": slug})
        directory = self.projects_root / slug
        if directory.exists():  # a directory without a DB row: never adopt or overwrite it
            raise ProjectExists(
                f"The folder for project '{slug}' already exists on disk.",
                details={"path": str(directory)},
            )
        for sub in SUBDIRS:
            (directory / sub).mkdir(parents=True)
        record = self.store.insert_project(slug, name, description, f"projects/{slug}")
        self._write_project_json(record)
        self.store.audit("project.create", project_id=record.id, target=slug)
        return record

    def archive(self, ref: str) -> ProjectRecord:
        record = self.get(ref)
        self.store.update_project(record.id, archived=1)
        self.store.audit("project.archive", project_id=record.id, target=record.slug)
        return self.get(record.id)

    def _write_project_json(self, record: ProjectRecord) -> None:
        payload = {
            "schema_version": PROJECT_SCHEMA_VERSION,
            "id": record.id,
            "name": record.name,
            "slug": record.slug,
            "description": record.description,
            "created_at": record.created_at,
            "forge_version": __version__,
            "current_blend": record.current_blend,
        }
        atomic_write_json(self.directory(record) / "project.json", payload, overwrite=True)

    # --- blend files ----------------------------------------------------------------------

    def blend_path_for_save(
        self, project: ProjectRecord, name: str | None, overwrite: bool
    ) -> Path:
        """Pick the destination: ``blend/<name>.blend`` or the next free ``_v00N`` version."""
        stem = sanitize_filename(name or "main", fallback="main")
        target = self.directory(project) / "blend" / f"{stem}.blend"
        return target if overwrite else versioned_path(target)

    def record_blend(self, project: ProjectRecord, path: Path) -> None:
        rel = path.relative_to(self.directory(project)).as_posix()
        self.store.update_project(project.id, current_blend=rel)
        self._write_project_json(self.get(project.id))

    def current_blend(self, project: ProjectRecord) -> Path | None:
        if not project.current_blend:
            return None
        path = self.directory(project) / project.current_blend
        return path if path.is_file() else None

    def autosave_path(self, project: ProjectRecord) -> Path:
        return self.directory(project) / "tmp" / "autosave.blend"

    def newest_scene(self, project: ProjectRecord) -> tuple[Path | None, bool]:
        """The file with the newest work, and whether that work was never saved."""
        saved, unsaved = self.current_blend(project), self.autosave_path(project)
        if unsaved.is_file() and (
            saved is None or unsaved.stat().st_mtime_ns > saved.stat().st_mtime_ns
        ):
            return unsaved, True
        return saved, False

    # --- backups --------------------------------------------------------------------------

    def new_backup_dir(self, project: ProjectRecord, reason: str) -> Path:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        path = (
            self.directory(project)
            / "backups"
            / f"{stamp}_{sanitize_filename(reason, fallback='backup')}"
        )
        path.mkdir(parents=True, exist_ok=False)
        return path

    def prune_backups(self, project: ProjectRecord) -> int:
        root = self.directory(project) / "backups"
        dirs = sorted((d for d in root.iterdir() if d.is_dir()), key=lambda d: d.name)
        surplus = dirs[: max(0, len(dirs) - self.settings.backup_retention)]
        for directory in surplus:
            shutil.rmtree(directory, ignore_errors=True)
        return len(surplus)

    # --- asset folders --------------------------------------------------------------------

    def asset_dir(self, project: ProjectRecord, asset_id: str, sub: str = "exports") -> Path:
        path = self.directory(project) / "assets" / asset_id / sub
        path.mkdir(parents=True, exist_ok=True)
        return path

    def render_path(self, project: ProjectRecord, name: str) -> Path:
        stem = sanitize_filename(name, fallback="preview")
        return versioned_path(self.directory(project) / "renders" / f"{stem}.png")

    # --- temp files and crash recovery ----------------------------------------------------

    def cleanup_tmp(self, project: ProjectRecord, cap_mb: int) -> dict[str, int]:
        """Delete expired temp files and, if still over the disk cap, the oldest ones."""
        tmp = self.directory(project) / "tmp"
        removed = 0
        now = time.time()
        files = [p for p in tmp.rglob("*") if p.is_file() and p.name != "autosave.blend"]
        for path in files:
            if now - path.stat().st_mtime > self.settings.tmp_ttl_s:
                path.unlink(missing_ok=True)
                removed += 1
        remaining = sorted(
            (p for p in tmp.rglob("*") if p.is_file() and p.name != "autosave.blend"),
            key=lambda p: p.stat().st_mtime,
        )
        total = sum(p.stat().st_size for p in remaining)
        while remaining and total > cap_mb * 1024 * 1024:
            victim = remaining.pop(0)
            total -= victim.stat().st_size
            victim.unlink(missing_ok=True)
            removed += 1
        return {"removed": removed, "bytes_left": max(total, 0)}

    def recover(self, cap_mb: int) -> dict[str, int]:
        """Startup crash recovery: remove half-written atomic-write leftovers and stale temps."""
        orphans = removed_tmp = 0
        for record in self.list(include_archived=True):
            directory = self.directory(record)
            if not directory.is_dir():
                log.warning("project directory missing: %s", directory)
                continue
            for pattern in ("*.forge-tmp.*", ".*.forge-tmp"):
                for leftover in directory.rglob(pattern):
                    shutil.rmtree(
                        leftover, ignore_errors=True
                    ) if leftover.is_dir() else leftover.unlink(missing_ok=True)
                    orphans += 1
            removed_tmp += self.cleanup_tmp(record, cap_mb)["removed"]
        return {"orphans_removed": orphans, "tmp_removed": removed_tmp}

    @staticmethod
    def read_project_json(directory: Path) -> dict[str, object]:
        data: dict[str, object] = json.loads(
            (directory / "project.json").read_text(encoding="utf-8")
        )
        return data
