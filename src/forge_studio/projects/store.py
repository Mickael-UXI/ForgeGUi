"""CRUD for projects, assets, exports, jobs and the audit log."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from typing import Any

from forge_studio.ids import new_ulid
from forge_studio.models.jobs import JobRecord, JobState
from forge_studio.models.project import (
    AssetRecord,
    ExportRecord,
    ProjectRecord,
    QcReportRecord,
)
from forge_studio.projects.db import Database


def now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _project(row: sqlite3.Row) -> ProjectRecord:
    data = dict(row)
    data["archived"] = bool(data["archived"])
    return ProjectRecord.model_validate(data)


def _export(row: sqlite3.Row) -> ExportRecord:
    data = dict(row)
    data["roundtrip"] = json.loads(data["roundtrip"]) if data["roundtrip"] else None
    return ExportRecord.model_validate(data)


def _asset(row: sqlite3.Row) -> AssetRecord:
    data = dict(row)
    data["tags"] = json.loads(data["tags"])
    data["params"] = json.loads(data["params"])
    data["bbox_m"] = json.loads(data.pop("bbox"))
    data["deleted"] = bool(data["deleted"])
    return AssetRecord.model_validate(data)


def _qc_report(row: sqlite3.Row) -> QcReportRecord:
    data = dict(row)
    for key in ("objects", "counts", "report"):
        data[key] = json.loads(data[key])
    return QcReportRecord.model_validate(data)


QC_REPORTS_KEPT = 100  # per project; reports an export points at are never pruned


def _job(row: sqlite3.Row) -> JobRecord:
    data = dict(row)
    for key in ("params", "result", "error", "artifacts", "log_tail"):
        raw = data[key]
        data[key] = json.loads(raw) if raw else ({} if key == "params" else None)
    data["artifacts"] = data["artifacts"] or []
    data["log_tail"] = data["log_tail"] or []
    return JobRecord.model_validate(data)


class Store:
    def __init__(self, db: Database) -> None:
        self.db = db

    # --- projects -------------------------------------------------------------------------

    def insert_project(
        self, slug: str, name: str, description: str, rel_path: str
    ) -> ProjectRecord:
        now = now_iso()
        pid = new_ulid()
        self.db.execute(
            "INSERT INTO projects(id, slug, name, description, rel_path, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (pid, slug, name, description, rel_path, now, now),
        )
        return self.get_project(pid)  # type: ignore[return-value]

    def get_project(self, id_or_slug: str) -> ProjectRecord | None:
        row = self.db.query_one(
            "SELECT * FROM projects WHERE id = ? OR slug = ?", (id_or_slug, id_or_slug)
        )
        return _project(row) if row else None

    def list_projects(self, include_archived: bool = False) -> list[ProjectRecord]:
        if include_archived:
            rows = self.db.query("SELECT * FROM projects ORDER BY updated_at DESC")
        else:
            rows = self.db.query(
                "SELECT * FROM projects WHERE archived = 0 ORDER BY updated_at DESC"
            )
        return [_project(r) for r in rows]

    def update_project(self, project_id: str, **fields: Any) -> None:
        allowed = {"name", "description", "current_blend", "archived"}
        bad = set(fields) - allowed
        if bad:
            raise ValueError(f"cannot update project fields: {sorted(bad)}")
        fields["updated_at"] = now_iso()
        cols = ", ".join(f"{k} = ?" for k in fields)
        self.db.execute(f"UPDATE projects SET {cols} WHERE id = ?", (*fields.values(), project_id))  # noqa: S608

    # --- assets ---------------------------------------------------------------------------

    def find_asset(self, project_id: str, name: str) -> AssetRecord | None:
        row = self.db.query_one(
            "SELECT * FROM assets WHERE project_id = ? AND name = ? AND deleted = 0",
            (project_id, name),
        )
        return _asset(row) if row else None

    def upsert_asset(
        self,
        project_id: str,
        name: str,
        *,
        verts: int,
        tris: int,
        bbox_m: list[float],
        source: str = "procedural",
        params: dict[str, Any] | None = None,
        tags: list[str] | None = None,
        asset_type: str = "model",
        asset_id: str | None = None,
    ) -> AssetRecord:
        now = now_iso()
        existing = self.find_asset(project_id, name)
        if existing is None:
            aid = asset_id or new_ulid()
            self.db.execute(
                "INSERT INTO assets(id, project_id, name, type, tags, source, params, verts, tris, "
                "bbox, created_at, modified_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (aid, project_id, name, asset_type, json.dumps(tags or []), source,
                 json.dumps(params or {}), verts, tris, json.dumps(bbox_m), now, now),
            )  # fmt: skip
        else:
            aid = existing.id
            self.db.execute(
                "UPDATE assets SET verts=?, tris=?, bbox=?, params=?, modified_at=? WHERE id=?",
                (verts, tris, json.dumps(bbox_m), json.dumps(params or existing.params), now, aid),
            )
        asset = self.get_asset(aid)
        assert asset is not None
        return asset

    def get_asset(self, asset_id: str) -> AssetRecord | None:
        row = self.db.query_one("SELECT * FROM assets WHERE id = ?", (asset_id,))
        if row is None:
            return None
        asset = _asset(row)
        asset.exports = self.list_exports(asset_id)
        return asset

    def list_assets(self, project_id: str, include_deleted: bool = False) -> list[AssetRecord]:
        if include_deleted:
            rows = self.db.query(
                "SELECT * FROM assets WHERE project_id = ? ORDER BY created_at", (project_id,)
            )
        else:
            rows = self.db.query(
                "SELECT * FROM assets WHERE project_id = ? AND deleted = 0 ORDER BY created_at",
                (project_id,),
            )
        return [_asset(r) for r in rows]

    def soft_delete_asset(self, asset_id: str) -> None:
        self.db.execute(
            "UPDATE assets SET deleted = 1, modified_at = ? WHERE id = ?", (now_iso(), asset_id)
        )

    # --- exports --------------------------------------------------------------------------

    def add_export(
        self,
        *,
        asset_id: str,
        project_id: str,
        path: str,
        fmt: str,
        size_bytes: int,
        sha256: str,
        roundtrip: dict[str, Any] | None,
        profile: str = "none",
        qc_report_id: str | None = None,
    ) -> ExportRecord:
        eid = new_ulid()
        self.db.execute(
            "INSERT INTO exports(id, asset_id, project_id, path, format, profile, size_bytes, "
            "sha256, qc_report_id, roundtrip, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (eid, asset_id, project_id, path, fmt, profile, size_bytes, sha256, qc_report_id,
             json.dumps(roundtrip) if roundtrip is not None else None, now_iso()),
        )  # fmt: skip
        row = self.db.query_one("SELECT * FROM exports WHERE id = ?", (eid,))
        assert row is not None
        return _export(row)

    def list_exports(self, asset_id: str) -> list[ExportRecord]:
        rows = self.db.query(
            "SELECT * FROM exports WHERE asset_id = ? ORDER BY created_at", (asset_id,)
        )
        return [_export(r) for r in rows]

    # --- quality control ------------------------------------------------------------------

    def add_qc_report(
        self,
        *,
        report_id: str,
        project_id: str,
        asset_id: str | None,
        profile: str,
        status: str,
        objects: list[str],
        counts: dict[str, int],
        report: dict[str, Any],
        created_at: str,
    ) -> None:
        self.db.execute(
            "INSERT INTO qc_reports(id, project_id, asset_id, profile, status, objects, counts, "
            "report, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (report_id, project_id, asset_id, profile, status, json.dumps(objects),
             json.dumps(counts), json.dumps(report), created_at),
        )  # fmt: skip
        if asset_id is not None:
            self.db.execute(
                "UPDATE assets SET qc_status = ?, modified_at = ? WHERE id = ?",
                (status, now_iso(), asset_id),
            )
        self.db.execute(
            "DELETE FROM qc_reports WHERE project_id = ? "
            "AND id NOT IN (SELECT id FROM qc_reports WHERE project_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT ?) "
            "AND id NOT IN (SELECT qc_report_id FROM exports WHERE qc_report_id IS NOT NULL)",
            (project_id, project_id, QC_REPORTS_KEPT),
        )

    def get_qc_report(self, report_id: str) -> QcReportRecord | None:
        row = self.db.query_one("SELECT * FROM qc_reports WHERE id = ?", (report_id,))
        return _qc_report(row) if row else None

    def latest_qc_report(
        self, project_id: str, *, asset_id: str | None = None
    ) -> QcReportRecord | None:
        if asset_id is None:
            row = self.db.query_one(
                "SELECT * FROM qc_reports WHERE project_id = ? "
                "ORDER BY created_at DESC, id DESC LIMIT 1",
                (project_id,),
            )
        else:
            row = self.db.query_one(
                "SELECT * FROM qc_reports WHERE project_id = ? AND asset_id = ? "
                "ORDER BY created_at DESC, id DESC LIMIT 1",
                (project_id, asset_id),
            )
        return _qc_report(row) if row else None

    def list_qc_reports(self, project_id: str, limit: int = 20) -> list[QcReportRecord]:
        rows = self.db.query(
            "SELECT * FROM qc_reports WHERE project_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT ?",
            (project_id, limit),
        )
        return [_qc_report(r) for r in rows]

    # --- jobs -----------------------------------------------------------------------------

    def insert_job(
        self, job_id: str, tool: str, params: dict[str, Any], project_id: str | None
    ) -> None:
        self.db.execute(
            "INSERT INTO jobs(id, tool, params, project_id, state, created_at) VALUES (?,?,?,?,?,?)",
            (
                job_id,
                tool,
                json.dumps(params, default=str),
                project_id,
                JobState.queued.value,
                now_iso(),
            ),
        )

    def update_job(self, job_id: str, **fields: Any) -> None:
        allowed = {"state", "progress", "stage", "started_at", "finished_at", "result", "error",
                   "artifacts", "log_tail"}  # fmt: skip
        bad = set(fields) - allowed
        if bad:  # column names are interpolated below, so they must come from this closed set
            raise ValueError(f"cannot update job fields: {sorted(bad)}")
        json_cols = {"result", "error", "artifacts", "log_tail"}
        values = []
        for key, raw in fields.items():
            if isinstance(raw, JobState):
                values.append(raw.value)
            elif key in json_cols and raw is not None:
                values.append(json.dumps(raw, default=str))
            else:
                values.append(raw)
        cols = ", ".join(f"{k} = ?" for k in fields)
        self.db.execute(f"UPDATE jobs SET {cols} WHERE id = ?", (*values, job_id))  # noqa: S608 - columns whitelisted above

    def get_job(self, job_id: str) -> JobRecord | None:
        row = self.db.query_one("SELECT * FROM jobs WHERE id = ?", (job_id,))
        return _job(row) if row else None

    def list_jobs(self, state: JobState | None = None, limit: int = 50) -> list[JobRecord]:
        if state is None:
            rows = self.db.query("SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (limit,))
        else:
            rows = self.db.query(
                "SELECT * FROM jobs WHERE state = ? ORDER BY id DESC LIMIT ?", (state.value, limit)
            )
        return [_job(r) for r in rows]

    def fail_interrupted_jobs(self) -> int:
        """Called at startup: anything still queued/running belonged to a dead process."""
        error = json.dumps(
            {"code": "INTERRUPTED", "message": "The server stopped while this job was running."}
        )
        cur = self.db.execute(
            "UPDATE jobs SET state = ?, error = ?, finished_at = ? WHERE state IN (?, ?)",
            (
                JobState.failed.value,
                error,
                now_iso(),
                JobState.queued.value,
                JobState.running.value,
            ),
        )
        return cur.rowcount

    # --- audit ----------------------------------------------------------------------------

    def audit(
        self,
        action: str,
        *,
        project_id: str | None = None,
        target: str | None = None,
        details: dict[str, Any] | None = None,
        correlation_id: str | None = None,
    ) -> None:
        """Record a destructive or security-relevant operation."""
        self.db.execute(
            "INSERT INTO audit_log(ts, action, project_id, target, details, correlation_id) "
            "VALUES (?,?,?,?,?,?)",
            (
                now_iso(),
                action,
                project_id,
                target,
                json.dumps(details or {}, default=str),
                correlation_id,
            ),
        )

    def list_audit(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = self.db.query("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows]
