"""Result envelope and base classes used by every tool.

Every tool returns the same envelope (``ToolResult``): ``ok``, a one-sentence ``summary``, typed
``data``, ``warnings``, ``artifacts``, ``next_steps`` (suggested follow-up tools, to help the
model plan), ``job_id`` for async work, timing and a correlation id. Failures use the same
envelope with ``ok=false`` and ``error`` filled in, so clients parse one shape.
"""

from __future__ import annotations

from typing import Annotated, Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

Vec3 = Annotated[
    list[float],
    Field(
        min_length=3, max_length=3, description="Three numbers [x, y, z] in metres (Blender Z-up)."
    ),
]
Vec4 = Annotated[list[float], Field(min_length=4, max_length=4)]
Hex = Annotated[str, Field(pattern=r"^#?[0-9a-fA-F]{6}([0-9a-fA-F]{2})?$")]


class ToolInput(BaseModel):
    """Base for tool inputs: unknown fields are rejected so typos fail loudly."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Artifact(BaseModel):
    path: str = Field(description="Absolute path of the file.")
    kind: str = Field(description="What the file is, e.g. 'export_glb', 'preview_png', 'blend'.")
    size_bytes: int
    sha256: str


class ErrorInfo(BaseModel):
    code: str = Field(description="Stable machine-readable error code.")
    message: str
    hint: str | None = Field(None, description="What to do next.")
    details: dict[str, Any] = Field(default_factory=dict)


DataT = TypeVar("DataT", bound=BaseModel)


class ToolResult(BaseModel, Generic[DataT]):
    ok: bool
    summary: str = Field(description="One human-readable sentence.")
    data: DataT | None = None
    warnings: list[str] = Field(default_factory=list)
    artifacts: list[Artifact] = Field(default_factory=list)
    next_steps: list[str] = Field(
        default_factory=list, description="Names of tools that make sense to call next."
    )
    job_id: str | None = None
    timing_ms: float = 0.0
    correlation_id: str | None = None
    error: ErrorInfo | None = None


class ToolOutput(BaseModel, Generic[DataT]):
    """What a tool handler returns; the runner wraps it into a :class:`ToolResult`."""

    summary: str
    data: DataT
    warnings: list[str] = Field(default_factory=list)
    artifacts: list[Artifact] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)
    job_id: str | None = None
