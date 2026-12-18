"""SQLite access with WAL mode and forward-only, versioned migrations.

Why stdlib ``sqlite3``: the data is small and local, queries are trivial, and one fewer
dependency keeps the core install light. All access goes through one connection guarded by a
lock (the event loop and worker threads share it); statements are tiny so this never blocks
noticeably.
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from forge_studio.logging_setup import get_logger

log = get_logger("projects.db")

# Forward-only. Never edit an applied migration; append a new one. Each entry is
# (version, description, SQL script).
MIGRATIONS: list[tuple[int, str, str]] = [
    (
        1,
        "initial schema: projects, assets, exports, jobs, audit_log",
        """
        CREATE TABLE projects (
            id TEXT PRIMARY KEY,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            rel_path TEXT NOT NULL,
            current_blend TEXT,
            archived INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE assets (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id),
            name TEXT NOT NULL,
            type TEXT NOT NULL DEFAULT 'model',
            tags TEXT NOT NULL DEFAULT '[]',
            source TEXT NOT NULL DEFAULT 'procedural',
            params TEXT NOT NULL DEFAULT '{}',
            verts INTEGER NOT NULL DEFAULT 0,
            tris INTEGER NOT NULL DEFAULT 0,
            bbox TEXT NOT NULL DEFAULT '[0,0,0]',
            qc_status TEXT NOT NULL DEFAULT 'unchecked',
            parent_id TEXT REFERENCES assets(id),
            deleted INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            modified_at TEXT NOT NULL
        );
        CREATE INDEX idx_assets_project ON assets(project_id, deleted);
        CREATE TABLE exports (
            id TEXT PRIMARY KEY,
            asset_id TEXT NOT NULL REFERENCES assets(id),
            project_id TEXT NOT NULL REFERENCES projects(id),
            path TEXT NOT NULL,
            format TEXT NOT NULL,
            profile TEXT NOT NULL DEFAULT 'none',
            size_bytes INTEGER NOT NULL,
            sha256 TEXT NOT NULL,
            qc_report_id TEXT,
            roundtrip TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_exports_asset ON exports(asset_id);
        CREATE TABLE jobs (
            id TEXT PRIMARY KEY,
            tool TEXT NOT NULL,
            params TEXT NOT NULL DEFAULT '{}',
            project_id TEXT,
            state TEXT NOT NULL,
            progress REAL NOT NULL DEFAULT 0,
            stage TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            started_at TEXT,
            finished_at TEXT,
            result TEXT,
            error TEXT,
            artifacts TEXT NOT NULL DEFAULT '[]',
            log_tail TEXT NOT NULL DEFAULT '[]'
        );
        CREATE INDEX idx_jobs_state ON jobs(state);
        CREATE TABLE audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            action TEXT NOT NULL,
            project_id TEXT,
            target TEXT,
            details TEXT NOT NULL DEFAULT '{}',
            correlation_id TEXT
        );
        """,
    ),
    (
        2,
        "quality control: stored QC reports",
        """
        CREATE TABLE qc_reports (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id),
            asset_id TEXT REFERENCES assets(id),
            profile TEXT NOT NULL,
            status TEXT NOT NULL,
            objects TEXT NOT NULL DEFAULT '[]',
            counts TEXT NOT NULL DEFAULT '{}',
            report TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_qc_reports_project ON qc_reports(project_id, created_at);
        CREATE INDEX idx_qc_reports_asset ON qc_reports(asset_id, created_at);
        """,
    ),
]


class Database:
    """Thread-safe wrapper around one SQLite connection."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(
            path, check_same_thread=False, isolation_level=None, timeout=30.0
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.execute("PRAGMA synchronous=NORMAL")

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """``BEGIN IMMEDIATE`` ... ``COMMIT``; rolls back on any exception."""
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise
            else:
                self._conn.execute("COMMIT")

    def execute(self, sql: str, params: Sequence[Any] = ()) -> sqlite3.Cursor:
        with self._lock:
            return self._conn.execute(sql, params)

    def query(self, sql: str, params: Sequence[Any] = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def query_one(self, sql: str, params: Sequence[Any] = ()) -> sqlite3.Row | None:
        with self._lock:
            row: sqlite3.Row | None = self._conn.execute(sql, params).fetchone()
            return row

    # --- migrations -----------------------------------------------------------------------

    def schema_version(self) -> int:
        with self._lock:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version INTEGER PRIMARY KEY, description TEXT NOT NULL, applied_at TEXT NOT NULL)"
            )
            row = self._conn.execute("SELECT MAX(version) AS v FROM schema_migrations").fetchone()
            return int(row["v"] or 0)

    def migrate(self, migrations: list[tuple[int, str, str]] | None = None) -> int:
        """Apply pending migrations in order, each atomically. Returns the final version."""
        plan = sorted(migrations if migrations is not None else MIGRATIONS)
        versions = [v for v, _, _ in plan]
        if versions != list(range(1, len(plan) + 1)):
            raise RuntimeError(f"Migration versions must be 1..N without gaps, got {versions}")
        current = self.schema_version()
        if current > len(plan):
            raise RuntimeError(
                f"Database schema v{current} is newer than this Forge version understands "
                f"(v{len(plan)}). Upgrade forge-studio-mcp."
            )
        for version, description, script in plan:
            if version <= current:
                continue
            log.info("applying migration %d: %s", version, description)
            with self._lock:
                self._conn.execute("BEGIN IMMEDIATE")
                try:
                    for statement in _split_statements(script):
                        self._conn.execute(statement)
                    self._conn.execute(
                        "INSERT INTO schema_migrations(version, description, applied_at) "
                        "VALUES (?, ?, strftime('%Y-%m-%dT%H:%M:%fZ','now'))",
                        (version, description),
                    )
                    self._conn.execute("COMMIT")
                except BaseException:
                    self._conn.execute("ROLLBACK")
                    raise
        return self.schema_version()


def _split_statements(script: str) -> list[str]:
    """Split a migration script on ';' (our scripts contain no ';' inside string literals)."""
    return [part.strip() for part in script.split(";") if part.strip()]
