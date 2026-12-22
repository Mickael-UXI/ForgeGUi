"""Light, camera and background that are put up for a picture and taken away after it."""

from __future__ import annotations

import math
from typing import Any

import bpy
from mathutils import Matrix, Vector

from blender_runtime.commands._common import enable_nodes

Rgb = tuple[float, float, float]

# Each lamp: kind, where from (the front is -Y), strength, colour, softness. The strength of a sun is
# its own; that of an area grows with the size of what it lights.
LOOKS: dict[str, dict[str, Any]] = {
    "plain": {
        "sky": (0.18, 0.18, 0.2), "ground": (0.18, 0.18, 0.2), "around": 1.0,
        "lamps": (),  # the rig of forge_render_preview since the first version
    },
    "studio": {
        "sky": (0.42, 0.45, 0.52), "ground": (0.14, 0.15, 0.19), "around": 0.55,
        "lamps": (
            ("AREA", (-0.7, -1.0, 1.0), 62.0, (1.0, 0.96, 0.9), 1.6),
            ("AREA", (1.0, -0.6, 0.3), 16.0, (0.8, 0.88, 1.0), 2.4),
            ("AREA", (0.5, 1.0, 0.9), 70.0, (1.0, 1.0, 1.0), 1.0),
        ),
    },
    "hero": {
        "sky": (0.05, 0.09, 0.24), "ground": (0.02, 0.02, 0.07), "around": 0.8,
        "lamps": (
            ("AREA", (-0.8, -1.0, 0.9), 74.0, (1.0, 0.86, 0.66), 1.2),
            ("AREA", (1.0, 0.8, 0.6), 330.0, (0.35, 0.6, 1.0), 0.9),
            ("AREA", (-1.0, 0.9, 0.5), 210.0, (1.0, 0.45, 0.75), 0.9),
            ("AREA", (0.9, -0.9, -0.1), 12.0, (0.6, 0.75, 1.0), 2.0),
        ),
    },
    "day": {
        "sky": (0.28, 0.56, 0.95), "ground": (0.72, 0.85, 0.95), "around": 0.75,
        "lamps": (("SUN", (-0.6, -0.8, 1.1), 3.6, (1.0, 0.95, 0.85), 2.0),),
    },
    "sunset": {
        "sky": (0.16, 0.12, 0.36), "ground": (1.0, 0.36, 0.12), "around": 0.5,
        "lamps": (
            ("SUN", (-1.0, -0.35, 0.32), 4.4, (1.0, 0.5, 0.2), 2.0),
            ("AREA", (1.0, 0.8, 0.6), 60.0, (0.6, 0.4, 1.0), 1.5),
        ),
    },
    "night": {
        "sky": (0.006, 0.012, 0.05), "ground": (0.03, 0.06, 0.16), "around": 0.9,
        "lamps": (
            ("SUN", (0.7, 0.5, 0.9), 1.5, (0.5, 0.68, 1.0), 1.0),
            ("AREA", (-0.8, -1.0, 0.6), 12.0, (0.55, 0.7, 1.0), 1.8),
        ),
    },
    "horror": {
        "sky": (0.012, 0.0, 0.004), "ground": (0.07, 0.012, 0.01), "around": 0.35,
        "lamps": (
            ("AREA", (0.15, -0.9, -0.55), 34.0, (0.62, 1.0, 0.45), 0.6),
            ("AREA", (0.8, 1.0, 0.7), 120.0, (1.0, 0.08, 0.05), 0.8),
        ),
    },
    "neon": {
        "sky": (0.05, 0.008, 0.11), "ground": (0.012, 0.012, 0.05), "around": 0.6,
        "lamps": (
            ("AREA", (-1.0, -0.6, 0.4), 92.0, (1.0, 0.12, 0.62), 1.0),
            ("AREA", (1.0, -0.4, 0.4), 80.0, (0.08, 0.8, 1.0), 1.0),
            ("AREA", (0.0, 1.0, 1.0), 90.0, (0.6, 0.35, 1.0), 0.8),
        ),
    },
}  # fmt: skip
VIEWS = {
    "iso": (1.0, -1.0, 0.8),
    "front": (0.0, -1.0, 0.25),
    "back": (0.0, 1.0, 0.25),
    "side": (1.0, 0.0, 0.25),
    "top": (0.0, -0.001, 1.0),
}
SCENE = "scene"  # the lights and the world that the project itself has

_RENDER_ATTRS = (
    "engine", "resolution_x", "resolution_y", "resolution_percentage", "film_transparent",
    "filepath", "use_file_extension", "use_sequencer", "use_compositing", "use_persistent_data",
)  # fmt: skip


_CYCLES_ATTRS = (
    "samples", "device", "use_denoising", "denoising_quality", "max_bounces", "diffuse_bounces",
)  # fmt: skip


def snapshot(scene: bpy.types.Scene) -> dict[str, Any]:
    return {
        "render": {a: getattr(scene.render, a) for a in _RENDER_ATTRS},
        "image": (scene.render.image_settings.file_format, scene.render.image_settings.color_mode),
        "view": scene.view_settings.view_transform,
        "camera": scene.camera,
        "world": scene.world,
        "cycles": {a: getattr(scene.cycles, a) for a in _CYCLES_ATTRS if hasattr(scene.cycles, a)}
        if hasattr(scene, "cycles")
        else {},
    }


def restore(scene: bpy.types.Scene, snap: dict[str, Any]) -> None:
    for attr, value in snap["render"].items():
        setattr(scene.render, attr, value)
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = snap["image"]
    scene.view_settings.view_transform = snap["view"]
    scene.camera = snap["camera"]
    scene.world = snap["world"]
    for attr, value in snap["cycles"].items():
        setattr(scene.cycles, attr, value)


def add_camera(scene, centre: Vector, radius: float, *, view: str, width: int, height: int):
    data = bpy.data.cameras.new("_forge_preview_cam")
    data.lens = 50.0
    data.clip_start = 0.01
    data.clip_end = max(1000.0, radius * 50.0)
    cam = bpy.data.objects.new("_forge_preview_cam", data)
    scene.collection.objects.link(cam)
    direction = Vector(VIEWS[view]).normalized()
    # The tighter of the horizontal/vertical fields of view limits how close we may be.
    hfov = data.angle_x
    vfov = 2.0 * math.atan(math.tan(hfov / 2.0) * height / width) if width >= height else hfov
    fov = min(hfov, vfov)
    distance = radius / math.sin(fov / 2.0) * 1.15
    cam.location = centre + direction * distance
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    return cam, data


def add_lights(scene, centre: Vector, radius: float) -> list[tuple[Any, Any]]:
    made = []
    rig = (
        ("sun", "SUN", (0.6, -0.8, 1.0), 3.0, {"angle": math.radians(10)}),
        ("fill", "AREA", (-1.0, -0.6, 0.5), 150.0, {"size": max(radius * 2.0, 1.0)}),
    )
    for name, kind, direction, energy, props in rig:
        data = bpy.data.lights.new("_forge_preview_" + name, kind)
        data.energy = energy
        for key, value in props.items():
            setattr(data, key, value)
        light = bpy.data.objects.new("_forge_preview_" + name, data)
        scene.collection.objects.link(light)
        d = Vector(direction).normalized()
        light.location = centre + d * max(radius * 4.0, 3.0)
        light.rotation_euler = (centre - light.location).to_track_quat("-Z", "Y").to_euler()
        made.append((light, data))
    return made


def direction(turn: float, rise: float) -> Vector:
    """From the middle to the camera. ``turn`` 0 is the front (-Y), 90 the right side (+X)."""
    a, b = math.radians(turn), math.radians(rise)
    return Vector((math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), math.sin(b)))


class Stage:
    """``with Stage(...) as stage`` puts everything up and, whatever happens, takes it down again."""

    def __init__(
        self, scene: bpy.types.Scene, look: str, centre: Vector, radius: float, *,
        width: int, height: int, lens: float = 50.0, background: Rgb | None = None, floor: float | None = None,
    ) -> None:  # fmt: skip
        self.scene, self.look, self.centre, self.radius = scene, look, centre, radius
        self.width, self.height, self.lens = width, height, lens
        self.background, self.floor = background, floor
        self.made: list[tuple[Any, Any]] = []
        self.world: bpy.types.World | None = None
        self.camera: Any = None
        self.far: float | None = None

    def __enter__(self) -> "Stage":
        self.snap = snapshot(self.scene)
        try:
            self._put_up()
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_: object) -> None:
        restore(self.scene, self.snap)
        for obj, data in reversed(self.made):
            bpy.data.objects.remove(obj)
            bpy.data.batch_remove([data])
        self.made = []
        if self.world is not None:
            bpy.data.worlds.remove(self.world)
            self.world = None

    def _add(self, name: str, data: Any) -> Any:
        obj = bpy.data.objects.new("_forge_preview_" + name, data)
        self.made.append((obj, data))
        self.scene.collection.objects.link(obj)
        return obj

    def _put_up(self) -> None:
        render = self.scene.render
        render.resolution_x, render.resolution_y = self.width, self.height
        render.resolution_percentage = 100
        render.use_sequencer = False
        render.use_compositing = False
        self.scene.view_settings.view_transform = "Standard"

        data = bpy.data.cameras.new("_forge_preview_cam")
        data.lens = self.lens
        data.clip_start = min(0.01, self.radius * 0.01)
        data.clip_end = max(1000.0, self.radius * 50.0)
        self.camera = self._add("cam", data)
        self.camera.rotation_mode = "XYZ"
        self.scene.camera = self.camera

        if self.look == SCENE:
            return
        about = LOOKS[self.look]
        self._sky(about)
        if self.look == "plain":
            self.made += add_lights(self.scene, self.centre, self.radius)
        for index, (kind, where, energy, color, soft) in enumerate(about["lamps"]):
            power = energy
            if kind == "SUN":
                more = {"angle": math.radians(2 + soft * 3)}
            else:
                more = {"size": soft * self.radius}
                power = energy * self.radius**2  # a lamp twice as far away needs four times as much
            self._lamp("lamp%d" % index, kind, where, power, color=color, **more)
        if self.floor is not None:
            self._ground(about)

    def _lamp(
        self, name: str, kind: str, where: Rgb, power: float, *, color: Rgb = (1, 1, 1), **more: Any
    ) -> None:
        data = bpy.data.lights.new("_forge_preview_" + name, kind)
        data.energy, data.color = power, color
        for key, value in more.items():
            setattr(data, key, value)
        lamp = self._add(name, data)
        lamp.location = self.centre + Vector(where).normalized() * self.radius * 3.0
        lamp.rotation_euler = (self.centre - lamp.location).to_track_quat("-Z", "Y").to_euler()

    def _sky(self, about: dict[str, Any]) -> None:
        """The camera sees a gradient from the ground to the sky, the things get even light from it."""
        self.world = world = bpy.data.worlds.new("_forge_preview_world")
        enable_nodes(world)
        tree = world.node_tree
        plain = tree.nodes.get("Background")
        if plain is None:
            return
        top = self.background or about["sky"]
        low = self.background or about["ground"]
        middle = [(a + b) / 2 for a, b in zip(top, low, strict=True)]
        plain.inputs["Color"].default_value = (*middle, 1.0)
        plain.inputs["Strength"].default_value = about["around"]
        self.scene.world = world
        if self.look == "plain":
            return
        if hasattr(world, "cycles"):  # the light of it is even: no need to look for bright spots
            world.cycles.sampling_method = "NONE"
        new, link = tree.nodes.new, tree.links.new
        place, split, ramp = (
            new("ShaderNodeTexCoord"),
            new("ShaderNodeSeparateXYZ"),
            new("ShaderNodeValToRGB"),
        )
        ramp.color_ramp.elements[0].color = (*low, 1.0)
        ramp.color_ramp.elements[1].color = (*top, 1.0)
        seen, path, mix = (
            new("ShaderNodeBackground"),
            new("ShaderNodeLightPath"),
            new("ShaderNodeMixShader"),
        )
        out = next(n for n in tree.nodes if n.type == "OUTPUT_WORLD")
        link(place.outputs["Window"], split.inputs[0])
        link(split.outputs["Y"], ramp.inputs[0])
        link(ramp.outputs[0], seen.inputs["Color"])
        link(path.outputs["Is Camera Ray"], mix.inputs[0])
        link(plain.outputs[0], mix.inputs[1])
        link(seen.outputs[0], mix.inputs[2])
        link(mix.outputs[0], out.inputs["Surface"])

    def _ground(self, about: dict[str, Any]) -> None:
        """A wide floor that catches the shadow, so that things stand and do not float."""
        side = self.radius * 40
        mesh = bpy.data.meshes.new("_forge_preview_floor")
        corners = [(-side, -side, 0), (side, -side, 0), (side, side, 0), (-side, side, 0)]
        mesh.from_pydata(corners, [], [(0, 1, 2, 3)])
        floor = self._add("floor", mesh)
        floor.location = (self.centre.x, self.centre.y, self.floor)
        floor.is_shadow_catcher = True

    # --- the camera ---------------------------------------------------------------------------

    def distance(self) -> float:
        """How far away everything is just inside of the picture."""
        if self.far is None:
            across = self.camera.data.angle_x
            if self.width >= self.height:
                across = min(across, 2 * math.atan(math.tan(across / 2) * self.height / self.width))
            self.far = self.radius / math.sin(across / 2) * 1.15
        return self.far

    def fit(self, box: tuple[Vector, Vector], ways: list[Vector]) -> None:
        """Come as close as the corners of ``box`` allow, seen from all of ``ways``."""
        half = math.tan(self.camera.data.angle / 2)  # of the longer side of the picture
        longer = max(self.width, self.height)
        wide, high = half * self.width / longer, half * self.height / longer
        lo, hi = box
        corners = [Vector((x, y, z)) - self.centre for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]  # fmt: skip
        far = 0.0
        for way in ways:
            w = way.normalized()
            side = Vector((0, 0, 1)).cross(w)
            side = side.normalized() if side.length > 1e-4 else Vector((1, 0, 0))
            up = w.cross(side)
            for c in corners:
                far = max(far, c.dot(w) + max(abs(c.dot(side)) / wide, abs(c.dot(up)) / high))
        self.far = max(far, self.radius * 0.5) * 1.1

    def look_from(
        self, way: Vector, zoom: float = 1.0, at: Vector | None = None, tilt: float = 0.0
    ) -> None:
        """Stand in the direction ``way``. ``zoom`` 2 is half as far away."""
        at = self.centre if at is None else at
        self.camera.location = at + way.normalized() * (self.distance() / zoom)
        turn = (at - self.camera.location).to_track_quat("-Z", "Y").to_matrix()
        self.camera.rotation_euler = (turn @ Matrix.Rotation(math.radians(tilt), 3, "Z")).to_euler()


def _can_denoise() -> bool:
    """Blender of some Linux distributions is built without it, and then rendering fails."""
    try:
        import _cycles
    except ImportError:
        return False
    return bool(getattr(_cycles, "with_openimagedenoise", True))


def use_engine(
    scene: bpy.types.Scene, engine: str, samples: int, *, denoise: bool, many: bool = False
) -> None:
    """``many`` is for films: what stays the same is kept from one picture to the next, and light
    that has bounced more than three times is left out."""
    scene.render.engine = engine
    scene.render.use_persistent_data = many
    if engine != "CYCLES":
        return
    cycles = scene.cycles
    cycles.device = "CPU"
    cycles.samples = samples
    cycles.use_denoising = denoise and _can_denoise()
    if denoise and not cycles.use_denoising:
        cycles.samples = max(samples, 32)  # the noise has to go in another way
    if many:
        cycles.max_bounces, cycles.diffuse_bounces = 3, 2
        if hasattr(cycles, "denoising_quality"):  # Blender 4.2 and later
            cycles.denoising_quality = "FAST"
