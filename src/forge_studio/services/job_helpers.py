"""Run work as a Job and optionally wait for it, streaming progress to the caller."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable, Mapping

from forge_studio.jobs import JobManager
from forge_studio.jobs.manager import Runner
from forge_studio.models.jobs import JobRecord

ReportFn = Callable[[float, str], Awaitable[None]]


async def submit_and_wait(
    jobs: JobManager,
    tool: str,
    params: Mapping[str, object],
    runner: Runner,
    *,
    wait: bool,
    timeout_s: float,
    job_timeout_s: float,
    project_id: str | None,
    report: ReportFn | None,
) -> JobRecord:
    """Submit ``runner``; if ``wait`` block (streaming progress) up to ``timeout_s``.

    If the MCP request itself is cancelled while waiting, the underlying job is cancelled too:
    the caller no longer wants the result, and a runaway render should not keep the worker busy.
    """
    record = jobs.submit(tool, dict(params), runner, project_id=project_id, timeout_s=job_timeout_s)
    if not wait:
        return record
    queue: asyncio.Queue[JobRecord] = asyncio.Queue()
    remove = jobs.add_listener(record.id, queue.put_nowait)
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout_s
    try:
        while not jobs.get(record.id).state.terminal:
            remaining = deadline - loop.time()
            if remaining <= 0:
                break
            try:
                update = await asyncio.wait_for(queue.get(), timeout=remaining)
            except TimeoutError:
                break
            if report is not None:
                with contextlib.suppress(Exception):  # progress is best-effort
                    await report(update.progress, update.stage or update.state.value)
    except asyncio.CancelledError:
        await asyncio.shield(jobs.cancel(record.id))
        raise
    finally:
        remove()
    return jobs.get(record.id)
