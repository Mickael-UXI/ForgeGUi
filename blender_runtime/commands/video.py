"""Moving pictures: shots of the scene, and films put together from pictures, shots and sound.

Shots are rendered picture by picture, so that they can be cancelled and say how long they take.
Blender's own FFmpeg writes the film; no other program is needed.
"""

from __future__ import annotations

import math
import os
import shutil
import tempfile
import time
from typing import Any, Callable

import bpy
from mathutils import Vector

from blender_runtime.commands._common import (
    MESH_LIKE,
    get_object,
    get_objects,
    scene_bounds,
    update_depsgraph,
)
from blender_runtime.commands._stage import LOOKS, SCENE, Stage, direction, use_engine
from blender_runtime.commands.animation import LOOP, _find, fps
from blender_runtime.commands.render import ENGINES, _resolve_eevee
from blender_runtime.registry import (
    CommandContext,
    CommandError,
    InvalidParams,
    S,
    UnsupportedFeature,
    check_path,
    command,
)

MOVES = (
    "still", "orbit", "push_in", "pull_out", "slide", "rise", "flyover", "follow", "shake",
)  # fmt: skip


def smooth(t: float) -> float:
    """From 0 to 1 with a soft start and a soft end."""
    return t * t * (3 - 2 * t)


# --- writing the file -----------------------------------------------------------------------------


def _film(scene: bpy.types.Scene, path: str, sound: bool) -> None:
    if not bpy.app.ffmpeg.supported:
        raise UnsupportedFeature("this Blender was built without FFmpeg and cannot write videos")
    render = scene.render
    image = render.image_settings
    if hasattr(image, "media_type"):  # Blender 5.0 and later
        image.media_type = "VIDEO"
    image.file_format = "FFMPEG"
    image.color_mode = "RGB"
    out = render.ffmpeg
    out.format, out.codec = "MPEG4", "H264"
    out.constant_rate_factor, out.ffmpeg_preset = "HIGH", "GOOD"
    out.gopsize = 24
    out.audio_codec = "AAC" if sound else "NONE"
    out.audio_bitrate, out.audio_mixrate = 192, 48000
    render.use_file_extension = False
    render.filepath = path


class Cutting:
    """A scene of its own with nothing in it but strips."""

    def __init__(self, width: int, height: int, rate: int, workshop: str) -> None:
        self.size, self.rate, self.workshop = (width, height), rate, workshop
        self.sounds: list[Any] = []
        self.folders: list[str] = []

    def __enter__(self) -> "Cutting":
        self.scene = scene = bpy.data.scenes.new("_forge_film")
        render = scene.render
        render.resolution_x, render.resolution_y = self.size
        render.resolution_percentage = 100
        render.fps, render.fps_base = self.rate, 1.0
        render.use_sequencer, render.use_compositing = True, False
        scene.view_settings.view_transform = "Standard"
        scene.sequencer_colorspace_settings.name = "sRGB"
        editor = scene.sequence_editor_create()
        self.strips = editor.strips if hasattr(editor, "strips") else editor.sequences
        return self

    def __exit__(self, *_: object) -> None:
        for strip in list(self.strips):
            self.strips.remove(strip)
        for folder in self.folders:
            shutil.rmtree(folder, ignore_errors=True)
        actions = [self.scene.animation_data.action] if self.scene.animation_data else []
        bpy.data.scenes.remove(self.scene)
        for action in actions:
            if action is not None and action.users == 0:
                bpy.data.actions.remove(action)
        # By name: two strips can share a sound, and it is gone after the first of them.
        for name in {sound.name for sound in self.sounds}:
            sound = bpy.data.sounds.get(name)
            if sound is not None and sound.users == 0:
                bpy.data.sounds.remove(sound)

    def picture(self, path: str, channel: int, start: int, length: int, fit: str = "FILL") -> Any:
        strip = self.strips.new_image(
            "p%d_%d" % (channel, start), path, channel, start, fit_method=fit
        )
        strip.frame_final_duration = max(1, length)
        strip.blend_type = "ALPHA_OVER"
        return strip

    def pictures(self, folder: str, names: list[str]) -> Any:
        strip = self.strips.new_image("shot", os.path.join(folder, names[0]), 1, 1)
        for name in names[1:]:
            strip.elements.append(name)
        strip.frame_final_duration = len(names)
        return strip

    def movie(self, path: str, channel: int, start: int, skip: int, length: int, fit: str) -> Any:
        strip = self.strips.new_movie(
            "m%d_%d" % (channel, start), path, channel, start, fit_method=fit
        )
        rate = strip.elements[0].orig_fps if strip.elements else None
        if rate and abs(rate - self.rate) > 0.01:
            return self._by_pictures(strip, path, rate, channel, start, skip, length, fit)
        has = strip.frame_final_duration - skip
        if has < 1:
            raise InvalidParams(
                "'%s' ends before the second it should start at" % os.path.basename(path)
            )
        strip.frame_offset_start = skip
        strip.frame_start = start - skip
        strip.frame_final_duration = min(length, has) if length else has
        strip.blend_type = "ALPHA_OVER"
        return strip

    def _by_pictures(
        self,
        strip: Any,
        path: str,
        rate: float,
        channel: int,
        start: int,
        skip: int,
        length: int,
        fit: str,
    ) -> Any:
        """A clip with another speed: Blender would show one picture of it per picture of the film,
        and a shot with 12 pictures a second would run away. Take it apart and repeat or leave out
        pictures. Blender's own retiming keys fail in 4.2 and end 4.0, 4.5 and 5.0 with a crash."""
        count, size = (
            strip.frame_final_duration,
            (strip.elements[0].orig_width, strip.elements[0].orig_height),
        )
        self.strips.remove(strip)
        whole = max(1, round(count * self.rate / rate))
        if whole - skip < 1:
            raise InvalidParams(
                "'%s' ends before the second it should start at" % os.path.basename(path)
            )
        folder = tempfile.mkdtemp(prefix=".clip-", dir=self.workshop)
        self.folders.append(folder)
        with Cutting(size[0], size[1], max(1, round(rate)), folder) as apart:
            apart.strips.new_movie("clip", path, 1, 1)
            scene = apart.scene
            scene.render.image_settings.file_format = "PNG"
            scene.render.image_settings.color_mode = "RGB"
            scene.render.use_file_extension = False
            scene.render.filepath = os.path.join(folder, "######")
            scene.frame_start, scene.frame_end = 1, count
            bpy.ops.render.render(animation=True, scene=scene.name)
        shown = min(length, whole - skip) if length else whole - skip
        names = [
            "%06d" % (1 + min(count - 1, int((i + skip) * rate / self.rate))) for i in range(shown)
        ]
        made = self.picture(os.path.join(folder, names[0]), channel, start, shown, fit)
        for name in names[1:]:
            made.elements.append(name)
        made.frame_final_duration = shown
        return made

    def sound(self, path: str, channel: int, start: int, skip: int, end: int) -> Any:
        strip = self.strips.new_sound("s%d_%d" % (channel, start), path, channel, start)
        self.sounds.append(strip.sound)
        if skip:
            strip.frame_offset_start = skip
            strip.frame_start = start - skip
        strip.frame_final_end = min(strip.frame_final_end, end)
        return strip

    def ramp(self, strip: Any, prop: str, keys: list[tuple[float, float]]) -> None:
        for frame, value in keys:
            setattr(strip, prop, value)
            strip.keyframe_insert(prop, frame=frame)

    def stills(self, wanted: list[tuple[int, str]]) -> None:
        """What an agent looks at, since it cannot watch a film."""
        scene = self.scene
        for frame, still in wanted:
            image = scene.render.image_settings
            if hasattr(image, "media_type"):
                image.media_type = "IMAGE"
            image.file_format, image.color_mode = "PNG", "RGB"
            scene.render.use_file_extension = False
            scene.render.filepath = still + ".######"
            # An animation of one frame: frame_set does nothing in a scene that no window shows.
            scene.frame_start = scene.frame_end = frame
            bpy.ops.render.render(animation=True, scene=scene.name)
            os.replace(still + ".%06d" % frame, still)

    def write(
        self, ctx: CommandContext, path: str, last: int, stills: list[tuple[int, str]]
    ) -> None:
        scene = self.scene
        self.stills(stills)
        scene.frame_start, scene.frame_end = 1, last
        ctx.check_cancelled()
        ctx.progress(0.85, "writing the video")
        tmp = path[: -len(".mp4")] + ".forge-tmp.mp4"
        try:
            _film(scene, tmp, bool(self.sounds))
            bpy.ops.render.render(animation=True, scene=scene.name)
            if not os.path.isfile(tmp) or os.path.getsize(tmp) < 100:
                raise CommandError("Blender wrote no video", {"path": path})
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)


def _measured(path: str) -> dict[str, Any]:
    """What is in the file that was written, read back from it."""
    clip = bpy.data.movieclips.load(path)
    try:
        width, height = clip.size
        return {
            "width": width, "height": height, "frames": clip.frame_duration, "fps": round(clip.fps, 3),
            "seconds": round(clip.frame_duration / clip.fps, 3), "bytes": os.path.getsize(path),
        }  # fmt: skip
    finally:
        bpy.data.movieclips.remove(clip)


@command(
    "video.look",
    {
        "path": S.str(required=True),
        "stills": S.list_of(S.str(), required=True, max_items=24),
        "start": S.num(default=0.0, minimum=0.0, maximum=86_400.0),
        "end": S.num(default=None, minimum=0.0, maximum=86_400.0),
        "longest": S.int(default=512, minimum=64, maximum=2048),
    },
)
def look(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    """Moments of a film that came from outside, evenly spread over it or over a part of it."""
    path = check_path(params["path"])
    if not os.path.isfile(path):
        raise InvalidParams("there is no file %s" % os.path.basename(path))
    try:
        film = _measured(path)
    except (RuntimeError, ZeroDivisionError) as exc:
        raise CommandError("Blender could not read this video") from exc
    wide, high, count, rate = film["width"], film["height"], film["frames"], film["fps"]
    if wide < 1 or high < 1 or count < 1 or rate <= 0:
        raise CommandError("Blender could not read this video")
    first = min(count - 1, int(params["start"] * rate))
    last = count - 1 if params["end"] is None else min(count - 1, int(params["end"] * rate))
    names = [check_path(p) for p in params["stills"]]
    step = max(0, last - first) / max(1, len(names) - 1)
    frames = [first + round(i * step) for i in range(len(names))]
    small = min(1.0, params["longest"] / max(wide, high))
    size = max(16, round(wide * small)), max(16, round(high * small))
    with Cutting(*size, max(1, round(rate)), os.path.dirname(names[0])) as cut:
        cut.strips.new_movie("film", path, 1, 1, fit_method="FIT")
        for i, (at, still) in enumerate(zip(frames, names, strict=True)):
            ctx.check_cancelled()
            ctx.progress(i / len(names), "looking at the video")
            cut.stills([(1 + at, still)])
    return {"video": film, "seconds": [round(at / rate, 3) for at in frames]}


def _mp4(path: str) -> str:
    real = check_path(path)
    if not real.lower().endswith(".mp4"):
        raise CommandError("the video's path must end with .mp4", {"path": path})
    os.makedirs(os.path.dirname(real), exist_ok=True)
    return real


# --- a shot of the scene ----------------------------------------------------------------------------


class Playing:
    """Clips that run while the camera does, each one on its object. Loops go on until the end."""

    def __init__(self, names: list[str], seconds: float) -> None:
        self.found = [_find(name) for name in names]
        owners = [owner.name for owner, _ in self.found]
        twice = {o for o in owners if owners.count(o) > 1}
        if twice:
            raise InvalidParams("only one clip at a time for %s" % ", ".join(sorted(twice)))
        self.frames = math.ceil(seconds * fps()) + 1

    def __enter__(self) -> "Playing":
        self.before, self.tracks = [], []
        for owner, action in self.found:
            data = owner.animation_data
            self.before.append((data, data.action, getattr(data, "action_slot", None)))
            data.action = None
            track = data.nla_tracks.new()
            strip = track.strips.new("_forge_shot", 0, action)
            if hasattr(strip, "action_slot") and strip.action_slot is None and len(action.slots):
                strip.action_slot = action.slots[0]
            first, last = action.frame_range
            if action.get(LOOP, False) and last > first:
                strip.repeat = math.ceil(self.frames / (last - first)) + 1
            strip.extrapolation = "HOLD"
            self.tracks.append((data, track))
        return self

    def __exit__(self, *_: object) -> None:
        for data, track in self.tracks:
            data.nla_tracks.remove(track)
        for data, action, slot in self.before:
            data.action = action
            if slot is not None:
                data.action_slot = slot


def _path_of(
    move: str, stage: Stage, p: dict[str, Any], bounds: tuple[Vector, Vector]
) -> Callable[[float, float], None]:
    """What the camera does at the part ``t`` of the shot, ``s`` seconds after its start."""
    turn, rise, zoom, amount = p["turn"], p["rise"], p["zoom"], p["amount"]
    ease = (lambda t: t) if move in ("orbit", "flyover") and not p["ease"] else smooth
    lo, hi = bounds

    def go(t: float, s: float) -> None:
        e = ease(t)
        if move == "orbit":
            stage.look_from(direction(turn + (360.0 if amount is None else amount) * e, rise), zoom)
        elif move in ("push_in", "pull_out"):
            far = 1.7 if amount is None else amount
            part = e if move == "push_in" else 1 - e
            stage.look_from(direction(turn, rise), zoom * far ** (part - 1))
        elif move == "slide":
            way = direction(turn, rise)
            side = Vector((0, 0, 1)).cross(way).normalized()
            reach = stage.distance() / zoom * (0.5 if amount is None else amount)
            stage.look_from(way, zoom)
            stage.camera.location += side * reach * (e - 0.5)
        elif move == "rise":
            up = 55.0 if amount is None else amount
            stage.look_from(direction(turn, max(-89, min(89, rise + up * e))), zoom)
        elif move == "flyover":
            along = direction(turn, 0) * -1
            if max(hi.x - lo.x, hi.y - lo.y) < 3 * (hi.z - lo.z):
                # Something tall: past it from far to almost above it, always looking at it.
                far = stage.distance() / zoom * (1.1 if amount is None else amount)
                eye = stage.centre + along * far * (0.8 * e - 1) + Vector((0, 0, far * 0.6))
                stage.camera.location = eye
                stage.camera.rotation_euler = (
                    (stage.centre - eye).to_track_quat("-Z", "Y").to_euler()
                )
                return
            reach = max(hi.x - lo.x, hi.y - lo.y, stage.radius) * (
                1.1 if amount is None else amount
            )
            high = hi.z + stage.radius * 0.35 / zoom
            here = stage.centre + along * reach * (e - 0.75)
            eye = Vector((here.x, here.y, high))
            ahead = Vector((here.x, here.y, stage.centre.z)) + along * stage.radius
            stage.camera.location = eye
            stage.camera.rotation_euler = (ahead - eye).to_track_quat("-Z", "Y").to_euler()
        elif move == "follow":
            who = get_object(p["follow"])
            box = scene_bounds([who], update_depsgraph())
            at = (box[0] + box[1]) / 2 if box else who.matrix_world.translation
            stage.look_from(direction(turn + (amount or 0.0) * e, rise), zoom, at=at)
        else:
            stage.look_from(direction(turn, rise), zoom)
            if move == "shake":
                hard = 0.012 if amount is None else amount
                fall = math.exp(-3.0 * t)  # a hit that dies away
                stage.camera.location += Vector(
                    (math.sin(s * 61.0), math.sin(s * 47.0 + 1.0), math.sin(s * 53.0 + 2.0))
                ) * (stage.distance() * hard * fall)
        if p["tilt"]:
            stage.camera.rotation_euler.rotate_axis("Z", math.radians(p["tilt"]))

    return go


@command(
    "video.shot",
    {
        "path": S.str(required=True), "frames_dir": S.str(required=True),
        "width": S.int(default=640, minimum=64, maximum=4096),
        "height": S.int(default=360, minimum=64, maximum=4096),
        "seconds": S.num(default=4.0, minimum=0.2, maximum=120),
        "rate": S.int(default=24, minimum=8, maximum=60),
        "move": S.str(default="orbit", choices=MOVES),
        "amount": S.num(default=None, minimum=-720, maximum=720),
        "ease": S.bool(default=False),
        "turn": S.num(default=30.0, minimum=-360, maximum=360),
        "rise": S.num(default=15.0, minimum=-89, maximum=89),
        "zoom": S.num(default=1.0, minimum=0.1, maximum=20),
        "lens": S.num(default=50.0, minimum=8, maximum=300),
        "tilt": S.num(default=0.0, minimum=-90, maximum=90),
        "look": S.str(default="studio", choices=(*LOOKS, SCENE)),
        "floor": S.bool(default=False),
        "objects": S.list_of(S.str(max_len=63), default=None, max_items=1000),
        "follow": S.str(default=None, max_len=63),
        "clips": S.list_of(S.str(max_len=63), default=None, max_items=100),
        "engine": S.str(default="cycles_cpu", choices=tuple(ENGINES)),
        "samples": S.int(default=6, minimum=1, maximum=4096),
        "max_seconds": S.num(default=3600, minimum=1, maximum=86400),
        "stills": S.list_of(S.str(), default=None, max_items=12),
    },
)  # fmt: skip
def shot(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    path, folder = _mp4(params["path"]), check_path(params["frames_dir"])
    stills = [check_path(p) for p in params["stills"] or []]
    scene = bpy.context.scene
    targets = (
        get_objects(params["objects"])
        if params["objects"]
        else [o for o in scene.objects if o.type in MESH_LIKE and not o.name.startswith("_forge_")]
    )
    if params["move"] == "follow":
        if not params["follow"]:
            raise InvalidParams("follow needs the name of the object that the camera stays with")
        targets = [get_object(params["follow"])]
    count = max(2, round(params["seconds"] * params["rate"]))
    here = scene.frame_current, scene.frame_subframe
    os.makedirs(folder, exist_ok=True)
    names = ["%05d.png" % i for i in range(count)]
    made: list[str] = []
    engine = ENGINES[params["engine"]] or _resolve_eevee()
    try:
        with Playing(params["clips"] or [], params["seconds"]):
            scene.frame_set(0)
            bounds = scene_bounds(targets, update_depsgraph())
            if bounds is None:
                raise CommandError("nothing to film: the scene has no geometry")
            lo, hi = bounds
            stage = Stage(
                scene, params["look"], (lo + hi) / 2, max((hi - lo).length / 2, 0.05),
                width=params["width"], height=params["height"], lens=params["lens"],
                floor=lo.z if params["floor"] else None,
            )  # fmt: skip
            with stage:
                ways = [direction(params["turn"], params["rise"])]
                if params["move"] == "orbit":
                    ways = [direction(turn, params["rise"]) for turn in range(0, 360, 30)]
                stage.fit(bounds, ways)
                go = _path_of(params["move"], stage, params, bounds)
                use_engine(scene, engine, params["samples"], denoise=True, many=True)
                image = scene.render.image_settings
                image.file_format, image.color_mode = "PNG", "RGB"
                scene.render.use_file_extension = False
                scene.render.film_transparent = False
                began = time.monotonic()
                for i, name in enumerate(names):
                    ctx.check_cancelled()
                    seconds = i / params["rate"]
                    at = seconds * fps()
                    scene.frame_set(math.floor(at), subframe=at % 1)
                    go(i / (count - 1), seconds)
                    made.append(os.path.join(folder, name))
                    scene.render.filepath = made[-1]
                    bpy.ops.render.render(write_still=True)
                    each = (time.monotonic() - began) / (i + 1)
                    left = each * (count - i - 1)
                    if i == 2 and each * count > params["max_seconds"]:
                        raise CommandError(
                            "this shot would take about %d minutes" % math.ceil(each * count / 60),
                            {
                                "hint": "make it smaller or shorter, use fewer samples or a lower rate, or give it more time"
                            },
                        )
                    ctx.progress(
                        0.02 + 0.8 * (i + 1) / count,
                        "frame %d of %d, about %d s left" % (i + 1, count, left),
                    )
        with Cutting(
            params["width"], params["height"], params["rate"], os.path.dirname(path)
        ) as cut:
            cut.pictures(folder, names)
            step = (count - 1) / max(1, len(stills) - 1)
            cut.write(ctx, path, count, [(1 + round(i * step), p) for i, p in enumerate(stills)])
    finally:
        scene.frame_set(here[0], subframe=here[1])
        for frame in made:
            if os.path.exists(frame):
                os.remove(frame)
        if os.path.isdir(folder) and not os.listdir(folder):
            os.rmdir(folder)
    ctx.add_artifact(path, "video")
    return {"path": path, "video": _measured(path), "move": params["move"], "look": params["look"],
            "framed_objects": [o.name for o in targets][:100]}  # fmt: skip


# --- putting a film together --------------------------------------------------------------------------

FITS = {"cover": "FILL", "contain": "FIT"}
SCENE_MOVES = ("none", "zoom_in", "zoom_out", "left", "right", "up", "down")


def _drift(cut: Cutting, strip: Any, move: str, first: int, last: int) -> None:
    """A slow move over a picture that stands still. It is a little larger, so that no edge shows."""
    if move == "none":
        return
    place = strip.transform
    size = place.scale_x, place.scale_y
    wide, high = cut.size

    def key(prop: str, a: float, b: float) -> None:
        for frame, value in ((first, a), (last, b)):
            setattr(place, prop, value)
            place.keyframe_insert(prop, frame=frame)

    if move in ("zoom_in", "zoom_out"):
        a, b = (1.0, 1.14) if move == "zoom_in" else (1.14, 1.0)
        key("scale_x", size[0] * a, size[0] * b)
        key("scale_y", size[1] * a, size[1] * b)
        return
    place.scale_x, place.scale_y = size[0] * 1.14, size[1] * 1.14
    way = {"left": (-1, 0), "right": (1, 0), "up": (0, 1), "down": (0, -1)}[move]
    for prop, part, full in (("offset_x", way[0], wide), ("offset_y", way[1], high)):
        if part:
            key(prop, -part * full * 0.06, part * full * 0.06)


@command(
    "video.edit",
    {
        "path": S.str(required=True),
        "width": S.int(default=1280, minimum=64, maximum=4096),
        "height": S.int(default=720, minimum=64, maximum=4096),
        "rate": S.int(default=30, minimum=8, maximum=60),
        "scenes": S.list_of(S.dict(), required=True, max_items=100),
        "overlays": S.list_of(S.dict(), default=None, max_items=300),
        "sounds": S.list_of(S.dict(), default=None, max_items=100),
        "stills": S.list_of(S.dict(), default=None, max_items=24),
    },
)
def edit(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    """Scenes one after the other. Times are in seconds. The server has checked every value."""
    path, rate = _mp4(params["path"]), params["rate"]

    def frame(seconds: float) -> int:
        return 1 + round(seconds * rate)

    for item in params["scenes"] + (params["overlays"] or []) + (params["sounds"] or []):
        if not os.path.isfile(check_path(item["path"])):
            raise InvalidParams("there is no file %s" % os.path.basename(item["path"]))
    ctx.progress(0.05, "cutting")
    with Cutting(params["width"], params["height"], rate, os.path.dirname(path)) as cut:
        cut.strips.new_effect(
            name="black", type="COLOR", channel=1, frame_start=1, **_until(cut, 2)
        )
        at, starts, ends = 0.0, [], []
        for index, one in enumerate(params["scenes"]):
            real = check_path(one["path"])
            mix = one["mix"] if index else 0.0
            at = max(0.0, at - mix)
            first, fit = frame(at), FITS[one["fit"]]
            channel = 2 + index  # above the one before, so that it can fade in over it
            if one["kind"] == "movie":
                length = round((one["seconds"] or 0) * rate)
                strip = cut.movie(real, channel, first, round(one["skip"] * rate), length, fit)
                if one["seconds"] and strip.frame_final_duration < length - 1:
                    ctx.warn(
                        "'%s' is only %.1f s long."
                        % (os.path.basename(real), strip.frame_final_duration / rate)
                    )
            else:
                strip = cut.picture(real, channel, first, round(one["seconds"] * rate), fit)
            last = first + strip.frame_final_duration
            _drift(cut, strip, one["move"], first, last)
            if mix:
                cut.ramp(strip, "blend_alpha", [(first, 0.0), (first + round(mix * rate), 1.0)])
            for name, edge, way in (("dip_in", first, 1), ("dip_out", last - 1, -1)):
                if one.get(name):  # from black, or into it
                    soft = max(1, round(one[name] * rate))
                    cut.ramp(strip, "blend_alpha", sorted([(edge, 0.0), (edge + way * soft, 1.0)]))
            starts.append(at)
            at = (last - 1) / rate
            ends.append(at)
        end = frame(at)
        black = cut.strips["black"]
        black.color = (0, 0, 0)
        black.frame_final_duration = max(2, end - 1)
        top = 4 + len(params["scenes"]) + 2
        for index, one in enumerate(params["overlays"] or []):
            first, last = frame(one["from"]), min(frame(one["to"]), end)
            if last <= first:
                ctx.warn("A caption starts after the end of the video and is not shown.")
                continue
            strip = cut.picture(
                check_path(one["path"]), top + index % 8, first, last - first, "ORIGINAL"
            )
            soft = min(max(1, round(one["fade"] * rate)), (last - first) // 2)
            if one["fade"] and soft:
                cut.ramp(
                    strip,
                    "blend_alpha",
                    [(first, 0), (first + soft, 1), (last - soft, 1), (last - 1, 0)],
                )
        for index, one in enumerate(params["sounds"] or []):
            first = frame(one["at"])
            if first >= end:
                ctx.warn("A sound starts after the end of the video and is not heard.")
                continue
            strip = cut.sound(
                check_path(one["path"]), top + 10 + index, first, round(one["skip"] * rate), end
            )
            loud, last = one["volume"], strip.frame_final_end
            into, out = round(one["fade_in"] * rate), round(one["fade_out"] * rate)
            keys = ([(first, 0.0), (first + into, loud)] if into else [(first, loud)]) + (
                [(max(first + into, last - out), loud), (last - 1, 0.0)] if out else []
            )
            cut.ramp(strip, "volume", keys) if len(keys) > 1 else setattr(strip, "volume", loud)
        shown = [
            (min(end - 1, frame(s["at"])), check_path(s["path"])) for s in params["stills"] or []
        ]
        ctx.progress(0.3, "looking at it")
        cut.write(ctx, path, end - 1, shown)
    ctx.add_artifact(path, "video")
    return {"path": path, "video": _measured(path), "starts": starts, "ends": ends}


def _until(cut: Cutting, length: int) -> dict[str, int]:
    """Blender 5 asks for the length of an effect, earlier versions for its last frame."""
    names = {p.identifier for p in cut.strips.bl_rna.functions["new_effect"].parameters}
    return {"length": length} if "length" in names else {"frame_end": 1 + length}
