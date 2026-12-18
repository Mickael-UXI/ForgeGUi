"""Procedural material presets: node networks built from Blender's own procedural textures.

Each preset is a function ``(Builder, params, vector, bsdf) -> Surface`` that wires its pattern
nodes and returns what should drive the Principled BSDF. Presets only use node types that exist
in Blender 4.0 and later (no Musgrave, which 4.1 merged into Noise). Everything random is a
pure function of ``seed``: it only shifts the texture-space offset, so equal inputs rebuild the
same graph.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

from blender_runtime.commands._matutil import Builder, linear


@dataclass
class Surface:
    """What a preset hands to the Principled BSDF: sockets (patterns) or plain numbers."""

    color: Any
    roughness: Any
    metallic: Any = 0.0
    bump: Any = None
    emission: tuple[Any, float] | None = None
    settings: dict[str, Any] = field(default_factory=dict)


# Defaults are sRGB colours (what a person would type) and sensible physical values.
DEFAULTS: dict[str, dict[str, Any]] = {
    "metal": {"color": [0.78, 0.78, 0.80], "color2": [0.78, 0.78, 0.80], "scale": 6.0, "roughness": 0.28, "bump": 0.05, "wear": 0.2},
    "brushed_metal": {"color": [0.75, 0.76, 0.78], "color2": [0.75, 0.76, 0.78], "scale": 8.0, "roughness": 0.38, "bump": 0.15, "wear": 0.3},
    "painted_metal": {"color": [0.12, 0.35, 0.65], "color2": [0.62, 0.62, 0.64], "scale": 5.0, "roughness": 0.4, "bump": 0.1, "wear": 0.35},
    "wood": {"color": [0.55, 0.34, 0.17], "color2": [0.25, 0.13, 0.06], "scale": 3.0, "roughness": 0.55, "bump": 0.25, "wear": 0.3},
    "concrete": {"color": [0.6, 0.6, 0.58], "color2": [0.35, 0.35, 0.34], "scale": 3.0, "roughness": 0.9, "bump": 0.4, "wear": 0.4},
    "brick": {"color": [0.55, 0.22, 0.15], "color2": [0.42, 0.16, 0.11], "scale": 4.0, "roughness": 0.85, "bump": 0.5, "wear": 0.4},
    "stone": {"color": [0.55, 0.54, 0.5], "color2": [0.28, 0.27, 0.25], "scale": 3.0, "roughness": 0.8, "bump": 0.6, "wear": 0.4},
    "fabric": {"color": [0.6, 0.15, 0.18], "color2": [0.35, 0.07, 0.1], "scale": 40.0, "roughness": 0.95, "bump": 0.35, "wear": 0.2},
    "leather": {"color": [0.32, 0.17, 0.09], "color2": [0.15, 0.07, 0.03], "scale": 30.0, "roughness": 0.5, "bump": 0.45, "wear": 0.3},
    "glass": {"color": [0.9, 0.97, 1.0], "color2": [0.9, 0.97, 1.0], "scale": 1.0, "roughness": 0.0, "bump": 0.0, "wear": 0.0},
    "plastic": {"color": [0.8, 0.1, 0.1], "color2": [0.8, 0.1, 0.1], "scale": 40.0, "roughness": 0.32, "bump": 0.04, "wear": 0.0},
    "rust": {"color": [0.45, 0.2, 0.08], "color2": [0.5, 0.5, 0.52], "scale": 4.0, "roughness": 0.75, "bump": 0.5, "wear": 0.6},
    "scifi_panel": {"color": [0.18, 0.2, 0.24], "color2": [0.1, 0.8, 1.0], "scale": 3.0, "roughness": 0.35, "bump": 0.3, "wear": 0.3, "emission_strength": 3.0},
}  # fmt: skip

DESCRIPTIONS = {
    "metal": "Clean polished metal with faint surface variation.",
    "brushed_metal": "Metal with fine directional streaks along the local X axis.",
    "painted_metal": "Painted metal; 'wear' exposes bare metal (secondary colour) through the paint.",
    "wood": "Wood grain: dark/light rings stretched along Z with fine fibre noise.",
    "concrete": "Cast concrete with large-scale mottling and small pores.",
    "brick": "Brick courses with mortar joints; two brick colours, 'wear' dirties them.",
    "stone": "Rough stone with cell structure and dark cracks.",
    "fabric": "Woven cloth with a fine thread pattern.",
    "leather": "Grained leather with creases between pebbles.",
    "glass": "Clear refractive glass (transmission, IOR 1.45) with optional tint.",
    "plastic": "Moulded plastic, glossy, with a barely visible surface texture.",
    "rust": "Metal covered with rust patches; 'wear' is how much of the surface has rusted.",
    "scifi_panel": "Hard-surface panel grid with recessed seams and emissive accent strips.",
}


def seed_offset(seed: int) -> tuple[float, float, float]:
    rng = random.Random(seed)
    return (rng.uniform(-50, 50), rng.uniform(-50, 50), rng.uniform(-50, 50))


# --- building blocks -------------------------------------------------------------------------


def _noise(
    b: Builder,
    col: int,
    row: int,
    vec: Any,
    scale: float,
    detail: float = 6.0,
    rough: float = 0.55,
    distortion: float = 0.0,
) -> Any:
    node = b.node("ShaderNodeTexNoise", col, row, noise_dimensions="3D")
    b.link(vec, node.inputs["Vector"])
    node.inputs["Scale"].default_value = scale
    node.inputs["Detail"].default_value = detail
    node.inputs["Roughness"].default_value = rough
    node.inputs["Distortion"].default_value = distortion
    return node


def _voronoi(b: Builder, col: int, row: int, vec: Any, scale: float, feature: str = "F1") -> Any:
    node = b.node("ShaderNodeTexVoronoi", col, row, voronoi_dimensions="3D", feature=feature)
    b.link(vec, node.inputs["Vector"])
    node.inputs["Scale"].default_value = scale
    return node


def _scaled(b: Builder, col: int, row: int, vec: Any, scale: tuple[float, float, float]) -> Any:
    node = b.node("ShaderNodeMapping", col, row)
    b.link(vec, node.inputs["Vector"])
    node.inputs["Scale"].default_value = scale
    return node.outputs["Vector"]


def _threshold(
    b: Builder, col: int, row: int, source: Any, level: float, softness: float = 0.06
) -> Any:
    """0..1 mask that turns on above ``level`` (a soft step)."""
    return b.map_range(col, row, source, level - softness, level + softness, 0.0, 1.0)


def _lin(rgb: list[float]) -> tuple[float, float, float]:
    return linear(rgb)


def _dark(rgb: tuple[float, float, float], factor: float) -> tuple[float, float, float]:
    return (rgb[0] * factor, rgb[1] * factor, rgb[2] * factor)


def _rough_band(b: Builder, col: int, row: int, source: Any, centre: float, spread: float) -> Any:
    return b.map_range(
        col, row, source, 0.0, 1.0, max(centre - spread, 0.0), min(centre + spread, 1.0)
    )


# --- presets ---------------------------------------------------------------------------------


def _metal(b: Builder, p: dict[str, Any], vec: Any, bsdf: Any) -> Surface:
    c = _lin(p["color"])
    n = _noise(b, 1, 0, vec, p["scale"] * 2.0, detail=8.0, rough=0.6)
    color = b.ramp(2, 0, n.outputs["Fac"], [(0.35, _dark(c, 0.88)), (0.65, c)])
    return Surface(
        color, _rough_band(b, 2, 1, n.outputs["Fac"], p["roughness"], 0.07), 1.0, n.outputs["Fac"]
    )


def _brushed_metal(b: Builder, p: dict[str, Any], vec: Any, bsdf: Any) -> Surface:
    c = _lin(p["color"])
    streak_vec = _scaled(b, 1, 0, vec, (1.0, 45.0, 1.0))
    n = _noise(b, 2, 0, streak_vec, p["scale"] * 4.0, detail=3.0, rough=0.5)
    color = b.ramp(3, 0, n.outputs["Fac"], [(0.3, _dark(c, 0.8)), (0.7, c)])
    return Surface(
        color, _rough_band(b, 3, 1, n.outputs["Fac"], p["roughness"], 0.1), 1.0, n.outputs["Fac"]
    )


def _painted_metal(b: Builder, p: dict[str, Any], vec: Any, bsdf: Any) -> Surface:
    paint, bare = _lin(p["color"]), _lin(p["color2"])
    n = _noise(b, 1, 0, vec, p["scale"] * 2.0, detail=10.0, rough=0.6)
    mask = _threshold(b, 2, 0, n.outputs["Fac"], 1.0 - 0.5 * p["wear"], 0.05)
    # wear 0 -> threshold above any noise value (no bare metal); wear 1 -> about half the surface.
    color = b.mix_color(3, 0, mask, (*paint, 1.0), (*bare, 1.0))
    rough = b.mix_float(3, 1, mask, p["roughness"], 0.45)
    return Surface(color, rough, mask, n.outputs["Fac"])


def _wood(b: Builder, p: dict[str, Any], vec: Any, bsdf: Any) -> Surface:
    light, dark = _lin(p["color"]), _lin(p["color2"])
    grain_vec = _scaled(b, 1, 0, vec, (1.0, 1.0, 0.12))
    wave = b.node(
        "ShaderNodeTexWave", 2, 0, wave_type="RINGS", rings_direction="Z", wave_profile="SIN"
    )
    b.link(grain_vec, wave.inputs["Vector"])
    wave.inputs["Scale"].default_value = p["scale"] * 3.0
    wave.inputs["Distortion"].default_value = 4.0 + 6.0 * p["wear"]
    wave.inputs["Detail"].default_value = 2.0
    wave.inputs["Detail Scale"].default_value = 1.5
    wave.inputs["Detail Roughness"].default_value = 0.6
    fibre = _noise(
        b, 2, 1, _scaled(b, 1, 1, vec, (1.0, 1.0, 0.05)), p["scale"] * 40.0, detail=3.0, rough=0.5
    )
    pattern = b.mix_float(3, 0, 0.25, wave.outputs["Fac"], fibre.outputs["Fac"])
    color = b.ramp(4, 0, pattern, [(0.0, dark), (1.0, light)])
    return Surface(
        color, _rough_band(b, 4, 1, fibre.outputs["Fac"], p["roughness"], 0.08), 0.0, pattern
    )


def _concrete(b: Builder, p: dict[str, Any], vec: Any, bsdf: Any) -> Surface:
    light, dark = _lin(p["color"]), _lin(p["color2"])
    big = _noise(b, 1, 0, vec, p["scale"], detail=12.0, rough=0.7, distortion=0.2)
    fine = _noise(b, 1, 1, vec, p["scale"] * 12.0, detail=6.0, rough=0.6)
    height = b.mix_float(2, 0, 0.4, big.outputs["Fac"], fine.outputs["Fac"])
    color = b.ramp(3, 0, height, [(0.25, dark), (0.75, light)])
    pores = _voronoi(b, 1, 2, vec, p["scale"] * 10.0)
    pore_mask = b.math(
        2,
        2,
        "MULTIPLY",
        b.map_range(2, 3, pores.outputs["Distance"], 0.0, 0.15, 1.0, 0.0),
        p["wear"],
    )
    color = b.mix_color(4, 0, pore_mask, color, (*_dark(dark, 0.5), 1.0))
    return Surface(color, _rough_band(b, 4, 1, height, p["roughness"], 0.06), 0.0, height)


def _brick(b: Builder, p: dict[str, Any], vec: Any, bsdf: Any) -> Surface:
    c1, c2 = _lin(p["color"]), _lin(p["color2"])
    brick = b.node(
        "ShaderNodeTexBrick", 1, 0, offset=0.5, offset_frequency=2, squash=1.0, squash_frequency=2
    )
    b.link(vec, brick.inputs["Vector"])
    brick.inputs["Color1"].default_value = (*c1, 1.0)
    brick.inputs["Color2"].default_value = (*c2, 1.0)
    brick.inputs["Mortar"].default_value = (0.62, 0.61, 0.58, 1.0)
    brick.inputs["Scale"].default_value = p["scale"]
    brick.inputs["Mortar Size"].default_value = 0.025
    brick.inputs["Mortar Smooth"].default_value = 0.1
    brick.inputs["Brick Width"].default_value = 0.5
    brick.inputs["Row Height"].default_value = 0.25
    dirt = _noise(b, 1, 1, vec, p["scale"] * 1.5, detail=8.0, rough=0.6)
    dirt_mask = b.math(
        2, 1, "MULTIPLY", b.map_range(2, 2, dirt.outputs["Fac"], 0.3, 0.8, 0.0, 1.0), p["wear"]
    )
    color = b.mix_color(3, 0, dirt_mask, brick.outputs["Color"], (0.04, 0.035, 0.03, 1.0))
    height = b.mix_float(3, 1, 0.3, brick.outputs["Fac"], dirt.outputs["Fac"])
    return Surface(color, p["roughness"], 0.0, height)


def _stone(b: Builder, p: dict[str, Any], vec: Any, bsdf: Any) -> Surface:
    light, dark = _lin(p["color"]), _lin(p["color2"])
    warp = _noise(b, 1, 0, vec, p["scale"] * 2.0, detail=6.0, rough=0.6, distortion=0.4)
    cells = _voronoi(b, 2, 0, vec, p["scale"] * 2.0)
    edges = _voronoi(b, 2, 1, vec, p["scale"] * 2.0, feature="DISTANCE_TO_EDGE")
    tone = b.mix_float(3, 0, 0.5, cells.outputs["Distance"], warp.outputs["Fac"])
    color = b.ramp(4, 0, tone, [(0.1, dark), (0.9, light)])
    crack = b.math(
        3,
        1,
        "MULTIPLY",
        b.map_range(3, 2, edges.outputs["Distance"], 0.0, 0.06, 1.0, 0.0),
        p["wear"],
    )
    color = b.mix_color(5, 0, crack, color, (*_dark(dark, 0.4), 1.0))
    height = b.mix_float(5, 1, 0.5, edges.outputs["Distance"], warp.outputs["Fac"])
    return Surface(
        color, _rough_band(b, 5, 2, warp.outputs["Fac"], p["roughness"], 0.08), 0.0, height
    )


def _fabric(b: Builder, p: dict[str, Any], vec: Any, bsdf: Any) -> Surface:
    light, dark = _lin(p["color"]), _lin(p["color2"])
    warp = b.node(
        "ShaderNodeTexWave", 1, 0, wave_type="BANDS", bands_direction="X", wave_profile="SIN"
    )
    weft = b.node(
        "ShaderNodeTexWave", 1, 1, wave_type="BANDS", bands_direction="Y", wave_profile="SIN"
    )
    for wave in (warp, weft):
        b.link(vec, wave.inputs["Vector"])
        wave.inputs["Scale"].default_value = p["scale"]
        wave.inputs["Distortion"].default_value = 0.4
        wave.inputs["Detail"].default_value = 0.0
    weave = b.math(2, 0, "MAXIMUM", warp.outputs["Fac"], weft.outputs["Fac"])
    fuzz = _noise(b, 1, 2, vec, p["scale"] * 6.0, detail=2.0, rough=0.5)
    pattern = b.mix_float(3, 0, 0.2, weave, fuzz.outputs["Fac"])
    color = b.ramp(4, 0, pattern, [(0.2, dark), (0.9, light)])
    return Surface(color, p["roughness"], 0.0, pattern)


def _leather(b: Builder, p: dict[str, Any], vec: Any, bsdf: Any) -> Surface:
    light, dark = _lin(p["color"]), _lin(p["color2"])
    warp = _noise(b, 1, 0, vec, p["scale"] * 0.3, detail=4.0, rough=0.5, distortion=1.0)
    edges = _voronoi(b, 2, 0, vec, p["scale"], feature="DISTANCE_TO_EDGE")
    grain = b.map_range(3, 0, edges.outputs["Distance"], 0.0, 0.12, 0.0, 1.0)
    tone = b.mix_float(3, 1, 0.5 * p["wear"] + 0.1, grain, warp.outputs["Fac"])
    color = b.mix_color(4, 0, tone, (*dark, 1.0), (*light, 1.0))
    rough = b.map_range(
        4, 1, grain, 0.0, 1.0, min(p["roughness"] + 0.15, 1.0), max(p["roughness"] - 0.05, 0.0)
    )
    return Surface(color, rough, 0.0, grain)


def _glass(b: Builder, p: dict[str, Any], vec: Any, bsdf: Any) -> Surface:
    tint = _lin(p["color"])
    return Surface(
        (*tint, 1.0), p["roughness"], 0.0, None, None, {"Transmission Weight": 1.0, "IOR": 1.45}
    )


def _plastic(b: Builder, p: dict[str, Any], vec: Any, bsdf: Any) -> Surface:
    c = _lin(p["color"])
    n = _noise(b, 1, 0, vec, p["scale"], detail=2.0, rough=0.5)
    return Surface(
        (*c, 1.0), p["roughness"], 0.0, n.outputs["Fac"], None, {"Specular IOR Level": 0.5}
    )


def _rust(b: Builder, p: dict[str, Any], vec: Any, bsdf: Any) -> Surface:
    rust, metal = _lin(p["color"]), _lin(p["color2"])
    big = _noise(b, 1, 0, vec, p["scale"], detail=14.0, rough=0.65, distortion=0.3)
    fine = _noise(b, 1, 1, vec, p["scale"] * 10.0, detail=6.0, rough=0.6)
    # wear 0 keeps the threshold high (few patches); wear 1 lowers it until most of it is rust.
    mask = _threshold(b, 2, 0, big.outputs["Fac"], 0.7 - 0.4 * p["wear"], 0.08)
    rust_tone = b.ramp(2, 1, fine.outputs["Fac"], [(0.2, _dark(rust, 0.55)), (0.8, rust)])
    color = b.mix_color(3, 0, mask, (*metal, 1.0), rust_tone)
    metallic = b.mix_float(3, 1, mask, 1.0, 0.1)
    rough = b.mix_float(3, 2, mask, 0.35, p["roughness"])
    return Surface(color, rough, metallic, b.mix_float(4, 0, 0.5, fine.outputs["Fac"], mask))


def _scifi_panel(b: Builder, p: dict[str, Any], vec: Any, bsdf: Any) -> Surface:
    base, accent = _lin(p["color"]), _lin(p["color2"])
    panels = b.node(
        "ShaderNodeTexBrick", 1, 0, offset=0.0, offset_frequency=2, squash=1.0, squash_frequency=2
    )
    b.link(vec, panels.inputs["Vector"])
    panels.inputs["Color1"].default_value = (*base, 1.0)
    panels.inputs["Color2"].default_value = (*_dark(base, 1.35), 1.0)
    panels.inputs["Mortar"].default_value = (*_dark(base, 0.25), 1.0)
    panels.inputs["Scale"].default_value = p["scale"]
    panels.inputs["Mortar Size"].default_value = 0.03
    panels.inputs["Mortar Smooth"].default_value = 0.0
    panels.inputs["Brick Width"].default_value = 1.0
    panels.inputs["Row Height"].default_value = 0.5
    strips = b.node(
        "ShaderNodeTexBrick", 1, 1, offset=0.0, offset_frequency=2, squash=1.0, squash_frequency=2
    )
    b.link(vec, strips.inputs["Vector"])
    strips.inputs["Color1"].default_value = (0.0, 0.0, 0.0, 1.0)
    strips.inputs["Color2"].default_value = (0.0, 0.0, 0.0, 1.0)
    strips.inputs["Mortar"].default_value = (1.0, 1.0, 1.0, 1.0)
    strips.inputs["Scale"].default_value = p["scale"] * 0.5
    strips.inputs["Mortar Size"].default_value = 0.012 + 0.02 * p["wear"]
    strips.inputs["Mortar Smooth"].default_value = 0.05
    strips.inputs["Brick Width"].default_value = 1.0
    strips.inputs["Row Height"].default_value = 1.0
    glow = b.mix_color(2, 1, strips.outputs["Color"], (0.0, 0.0, 0.0, 1.0), (*accent, 1.0))
    return Surface(
        panels.outputs["Color"],
        p["roughness"],
        0.8,
        panels.outputs["Fac"],
        (glow, p["emission_strength"]),
    )


BUILDERS = {
    "metal": _metal,
    "brushed_metal": _brushed_metal,
    "painted_metal": _painted_metal,
    "wood": _wood,
    "concrete": _concrete,
    "brick": _brick,
    "stone": _stone,
    "fabric": _fabric,
    "leather": _leather,
    "glass": _glass,
    "plastic": _plastic,
    "rust": _rust,
    "scifi_panel": _scifi_panel,
}
if not set(BUILDERS) == set(DEFAULTS) == set(DESCRIPTIONS):  # pragma: no cover - import-time guard
    raise RuntimeError("preset tables are out of sync")
