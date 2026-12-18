"""Named and automatic scene snapshots: the safety net behind destructive modeling.

A snapshot is a full copy of the live scene (``scene.blend``) plus a ``meta.json`` in
``<project>/snapshots/<id>/``. Automatic snapshots are taken just before a tool rewrites geometry
and are pruned to ``projects.auto_snapshot_retention``; named ones are only limited by
``projects.max_snapshots``. ``forge_undo`` walks the automatic ones from newest to oldest.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import shutil
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

from forge_studio.backends.base import BlenderBackend
from forge_studio.config import ProjectsSettings
from forge_studio.errors import ForgeError, LimitExceeded, SnapshotNotFound, ValidationFailed
from forge_studio.ids import new_ulid
from forge_studio.logging_setup import correlation_id_var, get_logger
from forge_studio.models.project import ProjectRecord
from forge_studio.models.snapshots import (
    RestoreData,
    SnapshotKind,
    SnapshotRecord,
    UndoData,
)
from forge_studio.projects.store import Store
from forge_studio.security.paths import atomic_write_json, sha256_file
from forge_studio.services.project_service import ProjectService

log = get_logger("services.snapshots")
BLEND_NAME = "scene.blend"
META_NAME = "meta.json"
# Snapshots taken by restore/undo are bookmarks for "redo"; undo never walks onto them.
BOOKMARK_REASONS = frozenset({"pre-restore", "pre-undo"})


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class SnapshotService:
    def __init__(
        self,
        settings: ProjectsSettings,
        backend: BlenderBackend,
        projects: ProjectService,
        store: Store,
    ) -> None:
        self.settings = settings
        self.backend = backend
        self.projects = projects
        self.store = store

    # --- storage ----------------------------------------------------------------------------

    def _root(self, project: ProjectRecord) -> Path:
        root = self.projects.manager.directory(project) / "snapshots"
        root.mkdir(parents=True, exist_ok=True)  # projects made before snapshots existed
        return root

    def _load(self, directory: Path) -> SnapshotRecord | None:
        try:
            raw = json.loads((directory / META_NAME).read_text(encoding="utf-8"))
            return SnapshotRecord.model_validate(raw)
        except (OSError, ValueError):
            log.warning("ignoring unreadable snapshot folder %s", directory.name)
            return None

    def list_records(
        self, project: ProjectRecord, kind: SnapshotKind | None = None
    ) -> list[SnapshotRecord]:
        """Newest first (ULIDs sort by creation time)."""
        records: list[SnapshotRecord] = []
        for directory in sorted(self._root(project).iterdir(), reverse=True):
            record = self._load(directory) if directory.is_dir() else None
            if record is not None and (kind is None or record.kind is kind):
                records.append(record)
        return records

    def _write_meta(self, project: ProjectRecord, record: SnapshotRecord) -> None:
        directory = self._root(project) / record.id
        atomic_write_json(directory / META_NAME, record.model_dump(mode="json"), overwrite=True)

    def _find(self, project: ProjectRecord, ref: str) -> SnapshotRecord:
        records = self.list_records(project)
        for record in records:
            if record.id == ref:
                return record
        wanted = ref.casefold()
        for record in records:
            if record.kind is SnapshotKind.manual and record.name.casefold() == wanted:
                return record
        raise SnapshotNotFound(
            f"No snapshot '{ref}' in project '{project.slug}'.",
            details={"snapshot": ref, "available": [r.name for r in records[:20]]},
        )

    def _prune_auto(self, project: ProjectRecord) -> None:
        autos = self.list_records(project, SnapshotKind.auto)
        for stale in autos[self.settings.auto_snapshot_retention :]:
            shutil.rmtree(self._root(project) / stale.id, ignore_errors=True)

    def _remove(self, project: ProjectRecord, snapshot_id: str) -> None:
        shutil.rmtree(self._root(project) / snapshot_id, ignore_errors=True)

    # --- create / list ----------------------------------------------------------------------

    async def create(
        self,
        *,
        kind: SnapshotKind,
        reason: str,
        name: str | None = None,
        note: str | None = None,
    ) -> SnapshotRecord:
        project = self.projects.require_active()
        existing = self.list_records(project)
        if kind is SnapshotKind.manual:
            manual = [r for r in existing if r.kind is SnapshotKind.manual]
            if len(manual) >= self.settings.max_snapshots:
                raise LimitExceeded(
                    f"This project already has {len(manual)} named snapshots "
                    f"(limit projects.max_snapshots={self.settings.max_snapshots}).",
                    hint="Raise projects.max_snapshots or remove old snapshot folders by hand.",
                )
            if name is not None and any(r.name.casefold() == name.casefold() for r in manual):
                raise ValidationFailed(
                    f"A snapshot named '{name}' already exists.",
                    hint="Choose another name or restore the existing one.",
                )
        snapshot_id = new_ulid()
        stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
        label = name or (f"snapshot-{stamp}" if kind is SnapshotKind.manual else f"auto: {reason}")
        directory = self._root(project) / snapshot_id
        directory.mkdir(parents=True)
        blend = directory / BLEND_NAME
        try:
            counts = (await self.backend.execute("modeling.object_counts", {})).data
            resolved = self.projects.policy.resolve(
                blend, within=self.projects.manager.directory(project)
            )
            await self.backend.execute("scene.save_blend", {"path": str(resolved)})
            record = SnapshotRecord(
                id=snapshot_id, name=label, kind=kind, reason=reason, note=note,
                created_at=_now(), objects=int(counts["objects"]), verts=int(counts["verts"]),
                tris=int(counts["tris"]), size_bytes=resolved.stat().st_size,
                sha256=sha256_file(resolved), path=str(resolved),
            )  # fmt: skip
            self._write_meta(project, record)
        except BaseException:
            shutil.rmtree(directory, ignore_errors=True)  # never leave a half-made snapshot
            raise
        if kind is SnapshotKind.auto:
            self._prune_auto(project)
        return record

    @contextlib.asynccontextmanager
    async def guard(
        self, reason: str, *, enabled: bool = True, rollback: bool = False
    ) -> AsyncIterator[str | None]:
        """Take an automatic snapshot before an edit; drop it again if the edit fails.

        Yields the snapshot id (or ``None`` when disabled) so the tool can report it. A failed
        edit leaves the scene unchanged, so keeping its snapshot would only mislead ``forge_undo``.
        With ``rollback=True`` (for edits that touch several objects one after another and so may
        fail half-way) a failure also restores the scene from the snapshot.
        """
        if not enabled:
            yield None
            return
        record = await self.create(kind=SnapshotKind.auto, reason=reason)
        try:
            yield record.id
        except Exception:
            project = self.projects.require_active()
            if rollback:
                try:
                    await self._restore_record(project, record, keep_current=False, bookmark="")
                except ForgeError as exc:
                    log.error("rollback after failed %s did not complete: %s", reason, exc.message)
            self._remove(project, record.id)
            raise
        except BaseException:  # cancellation: the worker may be gone, so just drop the bookmark
            self._remove(self.projects.require_active(), record.id)
            raise

    # --- restore / undo ---------------------------------------------------------------------

    def _verify(self, project: ProjectRecord, record: SnapshotRecord) -> None:
        """Refuse a missing, relocated or damaged snapshot before the live scene is touched."""
        blend = Path(record.path)
        expected = self._root(project) / record.id / BLEND_NAME
        if blend != expected or not blend.is_file():
            raise SnapshotNotFound(
                f"The stored scene of snapshot '{record.name}' is missing.",
                details={"snapshot": record.id},
            )
        if sha256_file(blend) != record.sha256:
            raise ForgeError(
                f"Snapshot '{record.name}' is damaged (checksum mismatch); it was not restored.",
                code="SNAPSHOT_CORRUPT",
                hint="Restore a different snapshot; the live scene was left untouched.",
                details={"snapshot": record.id},
            )

    async def _restore_record(
        self, project: ProjectRecord, record: SnapshotRecord, *, keep_current: bool, bookmark: str
    ) -> RestoreData:
        await asyncio.to_thread(self._verify, project, record)
        previous = None
        if keep_current:
            previous = await self.create(kind=SnapshotKind.auto, reason=bookmark)
        resolved = self.projects.policy.resolve(
            Path(record.path), within=self.projects.manager.directory(project)
        )
        result = await self.backend.execute("scene.open_blend", {"path": str(resolved)})
        self.store.audit(
            "snapshot.restore", project_id=project.id, target=record.id,
            details={"name": record.name, "previous": previous.id if previous else None},
            correlation_id=correlation_id_var.get(),
        )  # fmt: skip
        self.projects.mark_dirty()
        await self.projects.autosave(force=True)
        counts = (await self.backend.execute("modeling.object_counts", {})).data
        return RestoreData(
            restored=record, previous_snapshot=previous,
            objects=int(result.data.get("objects", counts["objects"])), tris=int(counts["tris"]),
        )  # fmt: skip

    async def restore(self, ref: str, keep_current: bool) -> RestoreData:
        project = self.projects.require_active()
        return await self._restore_record(
            project, self._find(project, ref), keep_current=keep_current, bookmark="pre-restore"
        )

    async def undo(self) -> UndoData:
        project = self.projects.require_active()
        candidates = [
            r
            for r in self.list_records(project, SnapshotKind.auto)
            if r.reason not in BOOKMARK_REASONS and not r.consumed
        ]
        if not candidates:
            raise SnapshotNotFound(
                "Nothing to undo: no automatic pre-edit snapshot is left.",
                hint="Edits only keep an undo point when snapshot=true (the default) and up to "
                f"{self.settings.auto_snapshot_retention} are retained.",
            )
        target = candidates[0]
        data = await self._restore_record(project, target, keep_current=True, bookmark="pre-undo")
        consumed = target.model_copy(update={"consumed": True})
        self._write_meta(project, consumed)
        return UndoData(
            restored=consumed, previous_snapshot=data.previous_snapshot, objects=data.objects,
            tris=data.tris, undone=target.reason,
        )  # fmt: skip
