"""QC profiles: the thresholds and policy a validation is measured against.

Profiles are plain data. The numbers below are *starting points chosen for this project*, not
engine limits: they are deliberately conservative and each one can be overridden when a user
supplies their own profile (TOML loading arrives with the export profiles in Phase 3). The
engine-specific profiles for Roblox, Unity and Unreal are NOT here on purpose: their limits must
come from the current official documentation with a citation, which is Phase 3 work.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Severity(StrEnum):
    """How much a finding matters. Ordered: ``blocker`` is the most serious."""

    info = "info"
    warning = "warning"
    error = "error"
    blocker = "blocker"

    @property
    def rank(self) -> int:
        return _RANK[self]


_RANK = {Severity.info: 0, Severity.warning: 1, Severity.error: 2, Severity.blocker: 3}

SeverityOverride = Severity | Literal["off"]


class QcProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    title: str
    description: str
    # --- geometry
    max_tris: int | None = Field(
        None, ge=1, description="Triangle budget of the whole validated asset; None = no budget."
    )
    allow_ngons: bool = Field(True, description="False reports faces with more than 4 corners.")
    # --- UV
    max_uv_sets: int = Field(2, ge=1, description="More UV maps than this are reported.")
    uv_margin_px: float = Field(
        4.0, ge=0, description="Gap wanted between islands, in pixels at the measured texture size."
    )
    max_uv_stretch: float = Field(
        2.0, gt=1.0, description="Worst-5% anisotropy (long side : short side) tolerated."
    )
    max_texel_density_cv: float = Field(
        0.5, gt=0, description="Spread (std/mean) of texel density inside one object."
    )
    max_texel_density_ratio: float = Field(
        3.0, gt=1.0, description="Largest : smallest mean texel density between objects."
    )
    # --- materials and textures
    max_materials: int | None = Field(None, ge=1)
    power_of_two_textures: bool = False
    max_texture_px: int = Field(8192, ge=16)
    require_pbr: bool = Field(
        True, description="Materials must use a Principled BSDF to export their look."
    )
    # --- naming
    ascii_names: bool = Field(
        False, description="Object names may only use letters, digits, '_', '-' and '.'."
    )
    name_pattern: str | None = Field(
        None, description="Regular expression every object name must fully match (built-in only)."
    )
    # --- export files
    max_export_mb: float = Field(256.0, gt=0)
    # --- per-rule severity pinning; "off" disables the rule
    severity: dict[str, SeverityOverride] = Field(default_factory=dict)


GENERIC = QcProfile(
    id="generic",
    title="Generic",
    description="Neutral checks for any asset: structural problems are errors, style is advice.",
    severity={"geometry.open_edges": Severity.info},
)

GAME_MOBILE = QcProfile(
    id="game_mobile",
    title="Game, mobile",
    description="Tight budgets for phones and low-end hardware (heuristic starting values).",
    max_tris=10_000,
    allow_ngons=False,
    max_uv_sets=1,
    uv_margin_px=4.0,
    max_materials=2,
    power_of_two_textures=True,
    max_texture_px=1024,
    ascii_names=True,
    max_export_mb=16.0,
    severity={
        "uv.missing": Severity.error,
        "material.missing": Severity.error,
        "scale.unapplied_transforms": Severity.error,
        "geometry.open_edges": Severity.warning,
    },
)

GAME_DESKTOP = QcProfile(
    id="game_desktop",
    title="Game, desktop and console",
    description="Moderate budgets for desktop and console props (heuristic starting values).",
    max_tris=100_000,
    allow_ngons=False,
    max_uv_sets=2,
    max_materials=4,
    power_of_two_textures=True,
    max_texture_px=4096,
    ascii_names=True,
    max_export_mb=128.0,
    severity={
        "uv.missing": Severity.error,
        "scale.unapplied_transforms": Severity.error,
        "geometry.open_edges": Severity.warning,
    },
)

WEB_GLTF = QcProfile(
    id="web_gltf",
    title="Web (glTF)",
    description="Assets delivered to browsers as glTF/GLB: small files and plain PBR materials.",
    max_tris=50_000,
    allow_ngons=False,
    max_uv_sets=2,
    max_materials=4,
    power_of_two_textures=True,
    max_texture_px=2048,
    ascii_names=True,
    max_export_mb=32.0,
    severity={"uv.missing": Severity.error, "geometry.open_edges": Severity.warning},
)

PRINT_3D = QcProfile(
    id="print_3d",
    title="3D printing",
    description="Watertight, consistently oriented solids. UVs and materials do not matter.",
    allow_ngons=True,
    require_pbr=False,
    severity={
        "geometry.open_edges": Severity.error,
        "geometry.self_intersection": Severity.error,
        "geometry.loose": Severity.error,
        "uv.missing": "off",
        "uv.overlap": "off",
        "uv.out_of_range": "off",
        "uv.stretch": "off",
        "uv.texel_density": "off",
        "uv.margin": "off",
        "uv.multiple_sets": "off",
        "uv.collapsed_faces": "off",
        "uv.flipped_faces": "off",
        "uv.unmeasured": "off",
        "material.missing": "off",
        "material.empty_slots": "off",
        "material.too_many": "off",
        "material.unlinked_textures": "off",
        "material.missing_files": "off",
        "material.non_power_of_two": "off",
        "material.oversized_textures": "off",
        "material.colour_space": "off",
        "material.non_pbr": "off",
    },
)

PROFILES: dict[str, QcProfile] = {
    p.id: p for p in (GENERIC, GAME_MOBILE, GAME_DESKTOP, WEB_GLTF, PRINT_3D)
}
PROFILE_IDS = tuple(PROFILES)


def get_profile(profile_id: str) -> QcProfile:
    try:
        return PROFILES[profile_id]
    except KeyError:
        raise KeyError(
            f"unknown QC profile '{profile_id}'; valid: {', '.join(PROFILE_IDS)}"
        ) from None
