"""Sounds, tunes, sprites and effect sheets of a project.

Each file has a ``.json`` next to it with the recipe, so that it can be changed later, and with the
facts that an engine needs (frames, columns, frames per second).
"""

from __future__ import annotations

import asyncio
import json
import math
from pathlib import Path
from typing import Any

from forge_studio import roblox_clips
from forge_studio.errors import NotFound
from forge_studio.media import audio, draw, effects, pixels, score
from forge_studio.models.audio import (
    ComposeSongInput,
    CreateAmbienceInput,
    CreateMusicInput,
    CreateSoundInput,
)
from forge_studio.models.common import Artifact
from forge_studio.models.creation import ExportRobloxClipsInput, RobloxClipFile, RobloxClipsData
from forge_studio.models.media import (
    CreateSpriteInput,
    CreateVfxInput,
    Kind,
    ListMediaInput,
    MediaFile,
    MediaList,
)
from forge_studio.models.picture import CreateThumbnailInput
from forge_studio.models.ui import CreateUiKitInput, CreateUiScreenInput
from forge_studio.security.paths import (
    atomic_write_bytes,
    atomic_write_text,
    sanitize_filename,
    sha256_file,
    versioned_path,
)
from forge_studio.services import audio_making, poster_making, ui_making
from forge_studio.services.project_service import ProjectService

SUFFIX: dict[Kind, str] = {
    "sound": ".wav", "music": ".wav", "sprite": ".png", "vfx": ".png", "ui": ".png", "picture": ".png",
    "video": ".mp4",
}  # fmt: skip
Made = tuple[MediaFile, list[Artifact], list[str]]


def effect_facts(params: CreateVfxInput) -> dict[str, Any]:
    _, _, _, repeats, fps = effects.EFFECTS[params.effect]
    side = math.isqrt(params.frames)
    return {
        "effect": params.effect, "seed": params.seed, "colors": colors_of(params),
        "frames": params.frames, "columns": side, "rows": side, "frame_width": params.frame_px,
        "frame_height": params.frame_px, "fps": fps, "loop": repeats,
    }  # fmt: skip


def colors_of(params: CreateVfxInput) -> list[str]:
    _, main, second, _, _ = effects.EFFECTS[params.effect]
    return [params.color or main, params.second_color or second]


def draw_effect(params: CreateVfxInput) -> bytes:
    a, b = ((r / 255, g / 255, b / 255) for r, g, b, _ in map(pixels.parse_hex, colors_of(params)))
    made = effects.draw_frames(params.effect, params.frames, params.frame_px, a, b, params.seed)
    side = math.isqrt(params.frames)
    return pixels.png(*pixels.sheet(made, params.frame_px, params.frame_px, side))


def draw_sprite(params: CreateSpriteInput) -> tuple[bytes, dict[str, Any]]:
    palette = {k: bytes(pixels.parse_hex(v)) for k, v in params.palette.items()}
    clear = bytes(4)
    grids: list[list[list[bytes]]] = []
    for frame in params.frames:
        rows = [row + row[::-1] if params.mirror else row for row in frame]
        grid = [[palette.get(c, clear) for c in row] for row in rows]
        grids.append(
            _outlined(grid, bytes(pixels.parse_hex(params.outline))) if params.outline else grid
        )
    width, height = len(grids[0][0]), len(grids[0])
    columns = min(params.columns or len(grids), len(grids))
    flat = [b"".join(b"".join(row) for row in grid) for grid in grids]
    wide, high, small = pixels.sheet(flat, width, height, columns)
    scale, lines = params.scale, []
    for y in range(high):
        row = small[y * wide * 4 : (y + 1) * wide * 4]
        big = b"".join(row[x : x + 4] * scale for x in range(0, len(row), 4))
        lines.append(big * scale)
    return pixels.png(wide * scale, high * scale, b"".join(lines)), {
        "frames": len(grids), "columns": columns, "frame_width": width * scale,
        "frame_height": height * scale, "fps": params.fps, "scale": scale,
    }  # fmt: skip


def _outlined(grid: list[list[bytes]], color: bytes) -> list[list[bytes]]:
    """One pixel more on every side, with ``color`` where the shape touches the empty."""
    width, clear = len(grid[0]) + 2, bytes(4)
    wide = [[clear] * width, *([clear, *row, clear] for row in grid), [clear] * width]
    out = [list(row) for row in wide]
    for y, row in enumerate(wide):
        for x, pixel in enumerate(row):
            beside = ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
            if pixel[3] == 0 and any(
                0 <= i < width and 0 <= j < len(wide) and wide[j][i][3] for i, j in beside
            ):
                out[y][x] = color
    return out


class MediaService:
    def __init__(self, projects: ProjectService) -> None:
        self._projects = projects

    async def _folder(self) -> tuple[Path, list[str]]:
        project, created = await self._projects.ensure_folder()
        folder = self._projects.manager.directory(project) / "media"
        notes = [f"No project was active, so '{project.slug}' was created automatically."]
        return folder, notes if created else []

    async def keep(
        self, kind: Kind, name: str, data: bytes, info: dict[str, Any],
        beside: dict[str, bytes] | None = None,
    ) -> Made:  # fmt: skip
        """Write a file and its recipe. ``beside`` are more files in a folder of the same name."""
        folder, warnings = await self._folder()
        target = folder / kind / (sanitize_filename(name, fallback=kind) + SUFFIX[kind])
        project = self._projects.active
        assert project is not None  # _folder made sure of it
        path = self._projects.policy.resolve(
            versioned_path(target), within=self._projects.manager.directory(project)
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(path, data)
        # What ends in _png is shown to the agent that asked for it.
        shown = f"{kind}_png" if SUFFIX[kind] == ".png" else kind
        art = [Artifact(path=str(path), kind=shown, size_bytes=len(data), sha256=sha256_file(path))]
        if beside:
            more = self._projects.policy.resolve(path.with_suffix(".files"), within=path.parent)
            more.mkdir(exist_ok=True)
            for file, content in beside.items():
                one = more / sanitize_filename(file, fallback="file")
                atomic_write_bytes(one, content)
                what = "checks_png" if file == "checks.png" else f"{kind}_part"
                art.append(
                    Artifact(path=str(one), kind=what, size_bytes=len(content), sha256=sha256_file(one))
                )  # fmt: skip
            info = {**info, "files": [f"{more.name}/{Path(a.path).name}" for a in art[1:]]}
        atomic_write_text(path.with_suffix(".json"), json.dumps({"kind": kind, **info}, indent=2))
        self._projects.manager.store.audit(
            "media.create", project_id=project.id, target=path.name, details={"kind": kind}
        )
        return MediaFile(name=path.stem, kind=kind, path=str(path), info=info), art, warnings

    async def roblox_clips(
        self, params: ExportRobloxClipsInput
    ) -> tuple[RobloxClipsData, list[Artifact], list[str]]:
        """The same clip gives the same file, so writing it again changes nothing."""
        project, created = await self._projects.ensure_folder()
        root = self._projects.manager.directory(project)
        folder = self._projects.policy.resolve(root / "exports" / "roblox_clips", within=root)
        wanted = list(dict.fromkeys(params.clips))
        written: dict[str, bytes] = {
            f"{name}.rbxmx": (await asyncio.to_thread(roblox_clips.rbxmx, name)).encode()
            for name in wanted
        }
        kit = roblox_clips.kit() if params.kit else {}
        written |= {f"kit/{name}": data for name, data in kit.items()}
        warnings = (
            [f"No project was active, so '{project.slug}' was created automatically."]
            if created
            else []
        )
        for name, data in written.items():
            path = folder / name
            if path.exists() and path.read_bytes() != data:
                kept = versioned_path(path)
                path.replace(kept)
                warnings.append(f"{name} had been changed; that version is now {kept.name}.")
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_bytes(path, data, overwrite=True)
        files = []
        for name in wanted:
            clip = roblox_clips.load(name)
            files.append(RobloxClipFile(
                clip=name, path=str(folder / f"{name}.rbxmx"), seconds=clip.length, loop=clip.loop,
                markers=[marker for _, marker in clip.markers],
            ))  # fmt: skip
        art = [
            Artifact(path=f.path, kind="rbxmx", size_bytes=len(written[f"{f.clip}.rbxmx"]),
                     sha256=sha256_file(Path(f.path)))
            for f in files
        ]  # fmt: skip
        return RobloxClipsData(folder=str(folder), files=files, kit=sorted(kit)), art, warnings

    # --- files that exist ------------------------------------------------------------------

    def find(self, kind: str, name: str) -> Path:
        project = self._projects.active
        if project is None or kind not in SUFFIX or Path(name).name != name:
            raise NotFound("There is no such file.")
        folder = self._projects.manager.directory(project) / "media" / kind
        # As it is called now, or as it was asked for: 'Órbita' was saved as 'Orbita'.
        for stem in (name, sanitize_filename(name, fallback=kind)):
            path = self._projects.policy.resolve(folder / (stem + SUFFIX[kind]), within=folder)
            if path.is_file():
                return path
        raise NotFound("There is no such file.")

    def throw_away(self, kind: str, name: str) -> None:
        """Into the project's bin, with its recipe. Nothing is deleted for good."""
        path = self.find(kind, name)
        bin_ = path.parents[1] / ".bin"
        bin_.mkdir(exist_ok=True)
        target = versioned_path(bin_ / f"{kind} {path.name}")
        path.replace(target)
        for suffix in (".json", ".files"):
            if path.with_suffix(suffix).exists():
                path.with_suffix(suffix).replace(target.with_suffix(suffix))

    # --- making them ------------------------------------------------------------------------

    async def sound(self, params: CreateSoundInput) -> Made:
        """One file, or as many as there are takes."""
        name = params.name or params.preset
        made: Made | None = None
        for take in range(params.takes):
            samples, info = await asyncio.to_thread(audio_making.sound, params, take)
            title = name if params.takes == 1 else f"{name}_{take + 1}"
            file, art, warnings = await self.keep("sound", title, audio.to_wav(samples), info)
            made = (made[0], made[1] + art, made[2]) if made else (file, art, warnings)
        assert made is not None
        return made

    async def ambience(self, params: CreateAmbienceInput) -> Made:
        samples, info = await asyncio.to_thread(audio_making.ambience_of, params)
        name = params.name or params.place or "ambience"
        return await self.keep("sound", name, audio.to_wav(samples), info)

    async def music(self, params: CreateMusicInput) -> Made:
        song = audio_making.arranged(params)
        more = params.model_dump(mode="json", exclude={"name", "stems", "tempo", "bars"})
        return await self._song(song, params.name or params.mood, params.stems, more)

    async def song(self, params: ComposeSongInput) -> Made:
        written = params.model_dump(mode="json", exclude={"name"}, exclude_defaults=True)
        return await self._song(
            audio_making.written(params), params.name, params.stems, {"score": written}
        )

    async def _song(self, song: score.Song, name: str, stems: bool, more: dict[str, Any]) -> Made:
        mix, parts, info = await asyncio.to_thread(audio_making.played, song)
        beside = {"score.mid": audio_making.in_midi(song)}
        if stems:
            beside |= {f"{part}.wav": audio.to_wav(made) for part, made in parts.items()}
        return await self.keep("music", name, audio.to_wav(mix), {**more, **info}, beside)

    async def sprite(self, params: CreateSpriteInput) -> Made:
        data, facts = await asyncio.to_thread(draw_sprite, params)
        drawing = params.model_dump(include={"palette", "frames", "mirror", "outline"})
        return await self.keep("sprite", params.name, data, {**facts, "drawing": drawing})

    async def vfx(self, params: CreateVfxInput) -> Made:
        data = await asyncio.to_thread(draw_effect, params)
        return await self.keep("vfx", params.name or params.effect, data, effect_facts(params))

    async def ui_kit(self, params: CreateUiKitInput) -> Made:
        data, info, files = await asyncio.to_thread(ui_making.kit, params)
        return await self.keep("ui", params.name, data, info, files)

    async def ui_screen(self, params: CreateUiScreenInput) -> tuple[Made, ui_making.Design]:
        it, info, files = await asyncio.to_thread(ui_making.made, params, self.picture)
        return await self.keep("ui", params.name, draw.png(it.drawn), info, files), it

    async def thumbnail(self, params: CreateThumbnailInput) -> tuple[Made, poster_making.Made]:
        it = await asyncio.to_thread(poster_making.made, params, self.picture)
        info = {
            **params.model_dump(mode="json", exclude={"name"}, exclude_none=True),
            "width": it.picture.shape[1], "height": it.picture.shape[0],
        }  # fmt: skip
        beside = {"checks.png": draw.png(it.small)}
        return await self.keep("picture", params.name, draw.png(it.picture), info, beside), it

    def recipe_of_screen(self, name: str) -> dict[str, Any]:
        """All parts of a screen that was made before, to go on with it."""
        path = self.find("ui", name).with_suffix(".files") / "screen.json"
        try:
            return dict(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError) as exc:
            raise NotFound(f"'{name}' is not a screen.") from exc

    def picture_file(self, name: str) -> Path:
        """A picture of the project by its name, whatever kind it is. Renders are found too."""
        kinds: tuple[Kind, ...] = ("picture", "sprite", "vfx", "ui")
        for kind in kinds:
            try:
                return self.find(kind, name)
            except NotFound:
                continue
        project = self._projects.active
        if project is not None and Path(name).name == name:
            folder = self._projects.manager.directory(project) / "renders"
            for stem in (name, sanitize_filename(name)):
                path = self._projects.policy.resolve(folder / f"{stem}.png", within=folder)
                if path.is_file():
                    return path
        raise NotFound(
            f"The project has no picture called '{name}'.",
            hint="forge_list_media shows the names; a render has the name it was made with. Leave out the ending.",
        )

    def picture_names(self) -> list[str]:
        """Pictures, sprites and renders of the project, newest first, each name once."""
        project = self._projects.active
        if project is None:
            return []
        root = self._projects.manager.directory(project)
        folders = [root / "media" / k for k in ("picture", "sprite", "vfx", "ui")] + [
            root / "renders"
        ]
        found = [(p.stat().st_mtime, p.stem) for f in folders for p in f.glob("*.png")]
        return list(dict.fromkeys(name for _, name in sorted(found, reverse=True)))[:300]

    def picture(self, name: str) -> draw.Pixels:
        """Its pixels. Sheets give their first frame."""
        path = self.picture_file(name)
        pixels = draw.opened(path)
        try:
            info = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
            return pixels[: int(info["frame_height"]), : int(info["frame_width"])]
        except (OSError, ValueError, KeyError):
            return pixels

    async def list(self, params: ListMediaInput) -> MediaList:
        project = self._projects.active
        if project is None:
            return MediaList(files=[])
        folder = self._projects.manager.directory(project) / "media"
        kinds: list[Kind] = [params.kind] if params.kind else list(SUFFIX)
        found = [
            (path.stat().st_mtime, kind, path)
            for kind in kinds for path in (folder / kind).glob("*" + SUFFIX[kind])
        ]  # fmt: skip
        files = []
        for _, kind, path in sorted(found, key=lambda f: -f[0])[:500]:
            try:
                info = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                info = {}
            files.append(MediaFile(name=path.stem, kind=kind, path=str(path), info=info))
        return MediaList(files=files)
