"""Job records and the job state machine's vocabulary."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from forge_studio.models.common import Artifact


class JobState(StrEnum):
    queued = "queued"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    cancelled = "cancelled"
    timed_out = "timed_out"

    @property
    def terminal(self) -> bool:
        return self in TERMINAL_STATES


TERMINAL_STATES = frozenset(
    {JobState.succeeded, JobState.failed, JobState.cancelled, JobState.timed_out}
)

# queued -> running -> {succeeded | failed | cancelled | timed_out}; a queued job may also be
# cancelled or fail before it ever starts. Terminal states never change.
ALLOWED_TRANSITIONS: dict[JobState, frozenset[JobState]] = {
    JobState.queued: frozenset({JobState.running, JobState.cancelled, JobState.failed}),
    JobState.running: frozenset(
        {JobState.succeeded, JobState.failed, JobState.cancelled, JobState.timed_out}
    ),
    JobState.succeeded: frozenset(),
    JobState.failed: frozenset(),
    JobState.cancelled: frozenset(),
    JobState.timed_out: frozenset(),
}


class JobRecord(BaseModel):
    id: str
    tool: str
    params: dict[str, Any] = Field(
        default_factory=dict, description="Sanitised (secrets redacted)."
    )
    project_id: str | None = None
    state: JobState
    progress: float = Field(0.0, ge=0.0, le=1.0)
    stage: str = ""
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    result: dict[str, Any] | None = None
    error: dict[str, Any] | None = None
    artifacts: list[Artifact] = Field(default_factory=list)
    log_tail: list[str] = Field(default_factory=list)
