"""Persistent async job system.

Anything expected to take more than ~2 seconds (renders, exports with verification, AI calls)
runs as a Job. A job's lifecycle is ``queued -> running -> succeeded | failed | cancelled |
timed_out`` and every transition is validated against :data:`ALLOWED_TRANSITIONS`, so a bug
cannot silently resurrect a finished job. Records are persisted so history survives restarts;
jobs found unfinished at startup are marked failed (``INTERRUPTED``).
"""

from __future__ import annotations

import asyncio
import collections
import contextlib
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from forge_studio.errors import ForgeError, InternalError, JobCancelled, JobNotFound, JobTimedOut
from forge_studio.ids import new_ulid
from forge_studio.logging_setup import get_logger
from forge_studio.models.common import Artifact
from forge_studio.models.jobs import ALLOWED_TRANSITIONS, JobRecord, JobState
from forge_studio.projects.store import Store, now_iso
from forge_studio.security.secrets import redact

log = get_logger("jobs")

JobListener = Callable[[JobRecord], None]


@dataclass
class JobOutcome:
    """What a runner returns on success."""

    result: dict[str, Any]
    artifacts: list[Artifact] = field(default_factory=list)


class JobHandle:
    """Passed to a runner so it can report progress and logs."""

    def __init__(self, manager: JobManager, job_id: str) -> None:
        self._manager = manager
        self.job_id = job_id

    def progress(self, fraction: float, stage: str) -> None:
        self._manager._on_progress(self.job_id, fraction, stage)

    def log(self, line: str) -> None:
        self._manager._tails[self.job_id].append(line[:500])


Runner = Callable[[JobHandle], Awaitable[JobOutcome]]

MAX_CACHED_FINISHED_JOBS = 200


class JobManager:
    def __init__(
        self, store: Store, max_concurrent: int = 4, default_timeout_s: float = 600.0
    ) -> None:
        self._store = store
        self._sem = asyncio.Semaphore(max_concurrent)
        self._default_timeout = default_timeout_s
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._done: dict[str, asyncio.Event] = {}
        self._live: dict[str, JobRecord] = {}
        self._listeners: dict[str, list[JobListener]] = collections.defaultdict(list)
        self._watchers: list[JobListener] = []  # hear about every job
        self._tails: dict[str, collections.deque[str]] = collections.defaultdict(
            lambda: collections.deque(maxlen=50)
        )
        self._last_persist: dict[str, tuple[float, float, str]] = {}
        # Finished records stay cached for fast polling, but only the newest few: everything older
        # is read back from the database, so a long-running server does not grow without bound.
        self._finished: collections.deque[str] = collections.deque()

    # --- public API -----------------------------------------------------------------------

    def submit(
        self,
        tool: str,
        params: dict[str, Any],
        runner: Runner,
        *,
        project_id: str | None = None,
        timeout_s: float | None = None,
    ) -> JobRecord:
        """Queue ``runner`` and return the (queued) record immediately."""
        job_id = new_ulid()
        clean = redact(params)
        self._store.insert_job(job_id, tool, clean, project_id)
        record = JobRecord(
            id=job_id, tool=tool, params=clean, project_id=project_id,
            state=JobState.queued, created_at=now_iso(),
        )  # fmt: skip
        self._live[job_id] = record
        self._done[job_id] = asyncio.Event()
        timeout = timeout_s if timeout_s is not None else self._default_timeout
        self._tasks[job_id] = asyncio.create_task(self._run(job_id, runner, timeout))
        self._notify(record)
        return record

    def _forget_finished(self, job_id: str) -> None:
        """Drop per-job bookkeeping once the job is terminal (waiters already hold their event)."""
        self._tasks.pop(job_id, None)
        self._done.pop(job_id, None)
        self._listeners.pop(job_id, None)
        self._tails.pop(job_id, None)
        self._finished.append(job_id)
        while len(self._finished) > MAX_CACHED_FINISHED_JOBS:
            self._live.pop(self._finished.popleft(), None)

    def get(self, job_id: str) -> JobRecord:
        record = self._live.get(job_id) or self._store.get_job(job_id)
        if record is None:
            raise JobNotFound(f"No job with id {job_id}.", details={"job_id": job_id})
        return record

    def list(self, state: JobState | None = None, limit: int = 50) -> list[JobRecord]:
        return self._store.list_jobs(state, limit)

    async def wait(self, job_id: str, timeout_s: float | None = None) -> JobRecord:
        """Wait for a terminal state; on timeout return the still-running record."""
        event = self._done.get(job_id)
        if event is not None:
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(timeout_s):
                    await event.wait()
        return self.get(job_id)

    async def cancel(self, job_id: str, grace_s: float = 15.0) -> JobRecord:
        record = self.get(job_id)
        if record.state.terminal:
            return record
        task = self._tasks.get(job_id)
        if task is not None and not task.done():
            task.cancel()
        event = self._done.get(job_id)
        if event is not None:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(event.wait(), timeout=grace_s)
        return self.get(job_id)

    def add_listener(self, job_id: str, listener: JobListener) -> Callable[[], None]:
        self._listeners[job_id].append(listener)

        def remove() -> None:
            with contextlib.suppress(ValueError, KeyError):
                self._listeners[job_id].remove(listener)

        return remove

    def watch(self, listener: JobListener) -> Callable[[], None]:
        """Call ``listener`` for each change of any job, until the returned function is called."""
        self._watchers.append(listener)

        def remove() -> None:
            with contextlib.suppress(ValueError):
                self._watchers.remove(listener)

        return remove

    async def shutdown(self) -> None:
        """Cancel everything still running (server is stopping)."""
        tasks = [t for t in self._tasks.values() if not t.done()]
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    # --- internals ------------------------------------------------------------------------

    def _transition(self, job_id: str, new: JobState, **fields: Any) -> JobRecord:
        record = self._live[job_id]
        if new not in ALLOWED_TRANSITIONS[record.state]:
            raise RuntimeError(
                f"illegal job transition {record.state.value} -> {new.value} ({job_id})"
            )
        updated = record.model_copy(update={"state": new, **fields})
        self._live[job_id] = updated
        persist = {"state": new, **{k: v for k, v in fields.items() if k != "artifacts"}}
        if "artifacts" in fields:
            persist["artifacts"] = [a.model_dump() for a in fields["artifacts"]]
        if new.terminal:
            persist["log_tail"] = list(self._tails.get(job_id, ()))
        self._store.update_job(job_id, **persist)
        self._notify(updated)
        return updated

    def _notify(self, record: JobRecord) -> None:
        for listener in [*self._listeners.get(record.id, ()), *self._watchers]:
            try:
                listener(record)
            except Exception:
                log.exception("job listener failed")

    def _on_progress(self, job_id: str, fraction: float, stage: str) -> None:
        record = self._live.get(job_id)
        if record is None or record.state != JobState.running:
            return
        fraction = max(0.0, min(1.0, fraction))
        updated = record.model_copy(update={"progress": fraction, "stage": stage})
        self._live[job_id] = updated
        now = time.monotonic()
        last_t, last_f, last_stage = self._last_persist.get(job_id, (0.0, -1.0, ""))
        if stage != last_stage or fraction - last_f >= 0.05 or now - last_t >= 0.5:
            self._store.update_job(job_id, progress=fraction, stage=stage)
            self._last_persist[job_id] = (now, fraction, stage)
        self._notify(updated)

    async def _run(self, job_id: str, runner: Runner, limit_s: float) -> None:
        handle = JobHandle(self, job_id)
        try:
            async with self._sem:
                self._transition(job_id, JobState.running, started_at=now_iso())
                try:
                    async with asyncio.timeout(limit_s):
                        outcome = await runner(handle)
                except TimeoutError:
                    err = JobTimedOut(
                        f"Job exceeded its {limit_s:.0f}s timeout.", details={"timeout_s": limit_s}
                    )
                    self._transition(
                        job_id,
                        JobState.timed_out,
                        finished_at=now_iso(),
                        error=err.to_payload(job_id),
                    )
                    return
                self._transition(
                    job_id, JobState.succeeded, finished_at=now_iso(), progress=1.0,
                    result=outcome.result, artifacts=outcome.artifacts,
                )  # fmt: skip
        except asyncio.CancelledError:
            cancelled = JobCancelled("The job was cancelled.")
            self._transition(
                job_id,
                JobState.cancelled,
                finished_at=now_iso(),
                error=cancelled.to_payload(job_id),
            )
        except ForgeError as exc:
            self._transition(
                job_id, JobState.failed, finished_at=now_iso(), error=exc.to_payload(job_id)
            )
        except Exception:
            log.exception("job %s crashed", job_id)
            self._transition(
                job_id, JobState.failed, finished_at=now_iso(),
                error=InternalError("The job failed unexpectedly.").to_payload(job_id),
            )  # fmt: skip
        finally:
            self._done[job_id].set()
            self._last_persist.pop(job_id, None)
            self._forget_finished(job_id)
