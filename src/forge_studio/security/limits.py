"""Resource limits: reject oversized requests *before* they reach Blender."""

from __future__ import annotations

from forge_studio.config import LimitsSettings
from forge_studio.errors import LimitExceeded


class Limits:
    """Thin wrapper over :class:`LimitsSettings` that raises helpful :class:`LimitExceeded`."""

    def __init__(self, settings: LimitsSettings) -> None:
        self.s = settings

    def _check(self, name: str, value: float, maximum: float, setting: str) -> None:
        if value > maximum:
            raise LimitExceeded(
                f"{name}={value:g} exceeds the configured maximum of {maximum:g}.",
                details={"value": value, "max": maximum, "setting": f"limits.{setting}"},
            )

    def object_count(self, current: int, adding: int = 0) -> None:
        self._check("object count", current + adding, self.s.max_objects, "max_objects")

    def tris(self, count: int) -> None:
        self._check("triangle count", count, self.s.max_tris, "max_tris")

    def segments(self, count: int) -> None:
        self._check("segments", count, self.s.max_primitive_segments, "max_primitive_segments")

    def text_chars(self, count: int) -> None:
        self._check("text length", count, self.s.max_text_chars, "max_text_chars")

    def render_resolution(self, width: int, height: int) -> None:
        self._check("render width", width, self.s.max_render_px, "max_render_px")
        self._check("render height", height, self.s.max_render_px, "max_render_px")

    def render_samples(self, samples: int) -> None:
        self._check("render samples", samples, self.s.max_render_samples, "max_render_samples")

    def texture_resolution(self, px: int) -> None:
        self._check("texture resolution", px, self.s.max_texture_px, "max_texture_px")

    def file_size(self, size_bytes: int) -> None:
        self._check(
            "file size (MB)", size_bytes / (1024 * 1024), self.s.max_file_mb, "max_file_mb"
        )
