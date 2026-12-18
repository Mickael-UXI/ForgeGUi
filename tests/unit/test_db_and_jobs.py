from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from forge_studio.errors import JobNotFound
from forge_studio.jobs import JobManager
from forge_studio.jobs.manager import JobHandle, JobOutcome
from forge_studio.models.jobs import ALLOWED_TRANSITIONS, TERMINAL_STATES, JobState
from forge_studio.projects import Database, Store


@pytest.fixture
def db(tmp_path: Path) -> Database:
    database = Database(tmp_path / "forge.db")
    database.migrate()
    return database


# ---- migrations -------------------------------------------------------------------------


def test_fresh_database_migrates_to_latest(tmp_path: Path) -> None:
    database = Database(tmp_path / "x.db")
    assert database.schema_version() == 0
    version = database.migrate()
    assert version >= 1
    tables = {
        r["name"] for r in database.query("SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert {"projects", "assets", "exports", "jobs", "audit_log", "schema_migrations"} <= tables


def test_migrate_is_idempotent(db: Database) -> None:
    first = db.schema_version()
    assert db.migrate() == first
    assert db.query_one("SELECT COUNT(*) AS n FROM schema_migrations")["n"] == first  # type: ignore[index]


def test_database_newer_than_code_is_refused(db: Database) -> None:
    db.execute(
        "INSERT INTO schema_migrations(version, description, applied_at) VALUES (999, 'future', 'x')"
    )
    with pytest.raises(RuntimeError, match="newer"):
        db.migrate()


def test_failed_migration_rolls_back_completely(tmp_path: Path) -> None:
    database = Database(tmp_path / "x.db")
    broken = [
        (1, "ok", "CREATE TABLE a(id INTEGER); CREATE TABLE b(id INTEGER)"),
        (2, "broken", "CREATE TABLE c(id INTEGER); THIS IS NOT SQL"),
    ]
    with pytest.raises(Exception):  # noqa: B017 - sqlite3.OperationalError subclass
        database.migrate(broken)
    assert database.schema_version() == 1
    names = {r["name"] for r in database.query("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "c" not in names, "the half-applied migration must roll back"


def test_migration_gaps_are_rejected(tmp_path: Path) -> None:
    database = Database(tmp_path / "x.db")
    with pytest.raises(RuntimeError, match="without gaps"):
        database.migrate([(1, "a", "CREATE TABLE a(id)"), (3, "c", "CREATE TABLE c(id)")])


def test_foreign_keys_are_enforced(db: Database) -> None:
    import sqlite3

    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO assets(id, project_id, name, created_at, modified_at) "
            "VALUES ('a', 'no-such-project', 'n', 't', 't')"
        )


def test_store_project_and_asset_roundtrip(db: Database) -> None:
    store = Store(db)
    project = store.insert_project("demo", "Demo", "d", "projects/demo")
    assert store.get_project("demo") == store.get_project(project.id)
    asset = store.upsert_asset(project.id, "car", verts=10, tris=20, bbox_m=[1, 1, 1])
    assert asset.name == "car" and asset.tris == 20
    again = store.upsert_asset(project.id, "car", verts=11, tris=22, bbox_m=[2, 1, 1])
    assert again.id == asset.id, "same name in the same project updates the asset in place"
    assert again.tris == 22
    assert store.find_asset(project.id, "car") is not None
    store.soft_delete_asset(asset.id)
    assert store.find_asset(project.id, "car") is None
    assert store.list_assets(project.id) == []
    assert len(store.list_assets(project.id, include_deleted=True)) == 1


def test_store_rejects_unknown_update_columns(db: Database) -> None:
    store = Store(db)
    project = store.insert_project("demo", "Demo", "", "projects/demo")
    with pytest.raises(ValueError, match="cannot update"):
        store.update_project(project.id, **{"name = 'x', slug": "evil"})
    store.insert_job("j1", "t", {}, None)
    with pytest.raises(ValueError, match="cannot update"):
        store.update_job("j1", **{"state = 'x' --": "evil"})


def test_interrupted_jobs_are_failed_on_startup(db: Database) -> None:
    store = Store(db)
    store.insert_job("j1", "forge_x", {}, None)
    store.update_job("j1", state=JobState.running)
    assert store.fail_interrupted_jobs() == 1
    job = store.get_job("j1")
    assert job is not None and job.state == JobState.failed


# ---- state machine ----------------------------------------------------------------------


def test_state_machine_is_closed() -> None:
    assert set(ALLOWED_TRANSITIONS) == set(JobState)
    for state in TERMINAL_STATES:
        assert ALLOWED_TRANSITIONS[state] == frozenset(), f"{state} must be final"
    for state, targets in ALLOWED_TRANSITIONS.items():
        assert state not in targets
    assert JobState.running in ALLOWED_TRANSITIONS[JobState.queued]
    assert JobState.queued not in ALLOWED_TRANSITIONS[JobState.running]


# ---- job manager ------------------------------------------------------------------------


@pytest.fixture
def jobs(db: Database) -> JobManager:
    return JobManager(Store(db), max_concurrent=2, default_timeout_s=5.0)


async def test_job_succeeds_with_progress_and_persists(jobs: JobManager, db: Database) -> None:
    seen: list[tuple[JobState, float]] = []

    async def runner(handle: JobHandle) -> JobOutcome:
        handle.progress(0.5, "halfway")
        handle.log("hello")
        return JobOutcome(result={"answer": 42})

    record = jobs.submit("forge_x", {"api_key": "sk-verysecret"}, runner)
    assert record.state == JobState.queued
    jobs.add_listener(record.id, lambda r: seen.append((r.state, r.progress)))
    final = await jobs.wait(record.id, 5)
    assert final.state == JobState.succeeded
    assert final.result == {"answer": 42}
    assert final.progress == 1.0
    assert (JobState.running, 0.5) in seen or any(s == JobState.running for s, _ in seen)
    stored = Store(db).get_job(record.id)
    assert stored is not None and stored.state == JobState.succeeded
    assert "sk-verysecret" not in str(stored.params), "secrets must be redacted before persisting"
    assert "hello" in stored.log_tail


async def test_job_failure_is_recorded_with_error_payload(jobs: JobManager) -> None:
    from forge_studio.errors import LimitExceeded

    async def runner(handle: JobHandle) -> JobOutcome:
        raise LimitExceeded("too big")

    record = jobs.submit("forge_x", {}, runner)
    final = await jobs.wait(record.id, 5)
    assert final.state == JobState.failed
    assert final.error is not None and final.error["code"] == "LIMIT_EXCEEDED"


async def test_unexpected_exception_is_an_internal_error_without_leaking(jobs: JobManager) -> None:
    async def runner(handle: JobHandle) -> JobOutcome:
        raise RuntimeError("path /home/alice/secret")

    final = await jobs.wait(jobs.submit("forge_x", {}, runner).id, 5)
    assert final.state == JobState.failed
    assert final.error is not None and final.error["code"] == "INTERNAL_ERROR"
    assert "alice" not in str(final.error)


async def test_job_times_out(jobs: JobManager) -> None:
    async def runner(handle: JobHandle) -> JobOutcome:
        await asyncio.sleep(30)
        return JobOutcome(result={})

    record = jobs.submit("forge_x", {}, runner, timeout_s=0.2)
    final = await jobs.wait(record.id, 5)
    assert final.state == JobState.timed_out
    assert final.error is not None and final.error["code"] == "JOB_TIMED_OUT"


async def test_cancel_running_and_queued_jobs(db: Database) -> None:
    manager = JobManager(Store(db), max_concurrent=1, default_timeout_s=10)
    started = asyncio.Event()

    async def blocker(handle: JobHandle) -> JobOutcome:
        started.set()
        await asyncio.sleep(30)
        return JobOutcome(result={})

    async def never(handle: JobHandle) -> JobOutcome:
        raise AssertionError("a cancelled queued job must never run")

    running = manager.submit("forge_x", {}, blocker)
    queued = manager.submit("forge_x", {}, never)
    await started.wait()
    assert (await manager.cancel(queued.id)).state == JobState.cancelled
    assert (await manager.cancel(running.id)).state == JobState.cancelled
    again = await manager.cancel(running.id)  # idempotent on finished jobs
    assert again.state == JobState.cancelled


async def test_concurrency_is_bounded(db: Database) -> None:
    manager = JobManager(Store(db), max_concurrent=2, default_timeout_s=10)
    active = 0
    peak = 0

    async def runner(handle: JobHandle) -> JobOutcome:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.05)
        active -= 1
        return JobOutcome(result={})

    ids = [manager.submit("forge_x", {}, runner).id for _ in range(6)]
    for job_id in ids:
        await manager.wait(job_id, 5)
    assert peak == 2


async def test_wait_returns_running_record_on_timeout(jobs: JobManager) -> None:
    async def runner(handle: JobHandle) -> JobOutcome:
        await asyncio.sleep(30)
        return JobOutcome(result={})

    record = jobs.submit("forge_x", {}, runner)
    snapshot = await jobs.wait(record.id, 0.1)
    assert snapshot.state in {JobState.queued, JobState.running}
    await jobs.shutdown()


async def test_shutdown_cancels_everything(jobs: JobManager) -> None:
    async def runner(handle: JobHandle) -> JobOutcome:
        await asyncio.sleep(30)
        return JobOutcome(result={})

    ids = [jobs.submit("forge_x", {}, runner).id for _ in range(3)]
    await asyncio.sleep(0.05)
    await jobs.shutdown()
    assert all(jobs.get(i).state == JobState.cancelled for i in ids)


def test_unknown_job_raises_not_found(jobs: JobManager) -> None:
    with pytest.raises(JobNotFound):
        jobs.get("01ZZZZZZZZZZZZZZZZZZZZZZZZ")


async def test_a_failing_listener_does_not_break_the_job(jobs: JobManager) -> None:
    async def runner(handle: JobHandle) -> JobOutcome:
        return JobOutcome(result={})

    record = jobs.submit("forge_x", {}, runner)

    def bad(_r: object) -> None:
        raise RuntimeError("listener bug")

    jobs.add_listener(record.id, bad)
    assert (await jobs.wait(record.id, 5)).state == JobState.succeeded


async def test_finished_jobs_are_not_kept_in_memory_forever(jobs: JobManager) -> None:
    """A long-running server must not grow with every job; old ones are read back from the store."""
    from forge_studio.jobs import manager as manager_module

    async def runner(handle: JobHandle) -> JobOutcome:
        handle.log("done")
        return JobOutcome(result={"n": 1})

    total = manager_module.MAX_CACHED_FINISHED_JOBS + 25
    ids = []
    for _ in range(total):
        record = jobs.submit("forge_x", {}, runner)
        ids.append(record.id)
        await jobs.wait(record.id, 5)

    assert not jobs._tasks and not jobs._done and not jobs._listeners and not jobs._tails
    assert len(jobs._live) <= manager_module.MAX_CACHED_FINISHED_JOBS
    oldest = await jobs.wait(ids[0], 1)  # evicted from the cache, still answerable
    assert oldest.state == JobState.succeeded and oldest.result == {"n": 1}
    assert "done" in oldest.log_tail
    again = await jobs.cancel(ids[0])  # cancelling a finished job returns it unchanged
    assert again.state == JobState.succeeded
