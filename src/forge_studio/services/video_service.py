"""Shots of the scene and films, as jobs that can be watched and cancelled."""

from __future__ import annotations

import asyncio
import json
import shutil
import uuid
from pathlib import Path
from typing import Any

from PIL import Image

from forge_studio.backends.base import BlenderBackend
from forge_studio.errors import NotFound
from forge_studio.jobs import JobHandle, JobManager, JobOutcome
from forge_studio.media import draw
from forge_studio.models.common import Artifact
from forge_studio.models.jobs import JobRecord, JobState
from forge_studio.models.media import MediaFile
from forge_studio.models.video import (
    EditVideoInput,
    FilmScene,
    FilmSound,
    RenderVideoInput,
    VideoData,
    size_of,
)
from forge_studio.security.limits import Limits
from forge_studio.services import film_making as film
from forge_studio.services.job_helpers import ReportFn, submit_and_wait
from forge_studio.services.media_service import MediaService
from forge_studio.services.project_service import ProjectService
from forge_studio.services.render_service import raise_for_failed_job

Answer = tuple[VideoData, JobRecord, list[Artifact], list[str]]
SHOT_STILLS = 6


class VideoService:
    def __init__(
        self, backend: BlenderBackend, projects: ProjectService, media: MediaService,
        jobs: JobManager, limits: Limits,
    ) -> None:  # fmt: skip
        self.backend = backend
        self.projects = projects
        self.media = media
        self.jobs = jobs
        self.limits = limits

    def _workshop(self) -> Path:
        """An empty folder in the project for what is only needed while the film is made."""
        project = self.projects.active
        assert project is not None
        root = self.projects.manager.directory(project)
        folder = self.projects.policy.resolve(root / "tmp" / f"film-{uuid.uuid4().hex[:12]}", within=root)  # fmt: skip
        folder.mkdir(parents=True)
        return folder

    async def _kept(
        self, name: str, result: Any, info: dict[str, Any], stills: list[tuple[float, draw.Pixels]]
    ) -> tuple[MediaFile, list[Artifact]]:
        data = await asyncio.to_thread(Path(result.data["path"]).read_bytes)
        beside = {"checks.png": await asyncio.to_thread(lambda: draw.png(film.sheet(stills)))}
        file, artifacts, _ = await self.media.keep("video", name, data, {**result.data["video"], **info}, beside)  # fmt: skip
        return file, artifacts

    # --- a film from outside -------------------------------------------------------------------

    async def look(
        self, path: Path, folder: Path, count: int, start: float = 0, end: float | None = None
    ) -> tuple[dict[str, Any], list[tuple[float, draw.Pixels]]]:
        """Its facts, and ``count`` moments of it with their seconds. ``folder`` is empty."""
        stills = [folder / f"still{i}.png" for i in range(count)]
        result = await self.backend.execute(
            "video.look",
            {"path": str(path), "stills": [str(p) for p in stills], "start": start, "end": end},
            timeout_s=180,
        )
        seen = [(at, draw.opened(p)) for at, p in zip(result.data["seconds"], stills, strict=True)]
        return result.data["video"], seen

    # --- a shot ----------------------------------------------------------------------------------

    async def shot(self, params: RenderVideoInput, report: ReportFn | None) -> Answer:
        project, created = await self.projects.ensure_active()
        width, height = size_of(params.shape, params.quality)
        self.limits.render_resolution(width, height)
        self.limits.render_samples(params.samples)
        asked = params.model_dump(mode="json", exclude={"wait", "timeout_s"})
        minutes = params.max_minutes

        async def runner(handle: JobHandle) -> JobOutcome:
            await self.projects.flush_autosave()
            folder = self._workshop()
            stills = [folder / f"still{i}.png" for i in range(SHOT_STILLS)]
            try:
                payload = params.model_dump(
                    mode="json",
                    include={"move", "amount", "ease", "seconds", "rate", "look", "turn", "rise", "zoom", "lens", "tilt",
                             "floor", "objects", "follow", "clips", "engine", "samples"},
                )  # fmt: skip
                result = await self.backend.execute(
                    "video.shot",
                    {
                        **payload, "path": str(folder / "shot.mp4"), "frames_dir": str(folder / "frames"),
                        "width": width, "height": height, "max_seconds": minutes * 60,
                        "stills": [str(p) for p in stills],
                    },
                    timeout_s=minutes * 60 + 300, on_progress=handle.progress,
                )  # fmt: skip
                last = params.seconds - 1 / params.rate
                seen = [(last * i / (SHOT_STILLS - 1), draw.opened(p)) for i, p in enumerate(stills)]  # fmt: skip
                info = {k: v for k, v in payload.items() if v not in (None, [], "")}
                file, artifacts = await self._kept(params.name, result, info, seen)
            finally:
                shutil.rmtree(folder, ignore_errors=True)
            return JobOutcome(
                {"file": file.model_dump(mode="json"), "video": result.data["video"], "warnings": result.warnings},
                artifacts,
            )  # fmt: skip

        record = await submit_and_wait(
            self.jobs, "forge_render_video", asked, runner, wait=params.wait, timeout_s=params.timeout_s,
            job_timeout_s=minutes * 60 + 600, project_id=project.id, report=report,
        )  # fmt: skip
        return self._answer(record, project.slug if created else None)

    # --- a film ------------------------------------------------------------------------------------

    def _source(self, scene: FilmScene, folder: Path, width: int, height: int) -> film.Source:
        if scene.card:
            path = folder / f"card-{uuid.uuid4().hex[:8]}.png"
            path.write_bytes(draw.png(film.card(scene.card, width, height)))
            return film.Source(path, "image", width, height)
        name = scene.source or ""
        if scene.kind != "picture":
            try:
                path = self.media.find("video", name)
            except NotFound:
                if scene.kind == "video":
                    raise NotFound(
                        f"The project has no video called '{name}'.",
                        hint="forge_render_video makes one; forge_list_media shows the names.",
                    ) from None
            else:
                info = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
                return film.Source(path, "movie", info["width"], info["height"], float(info["seconds"]))  # fmt: skip
        path = self.media.picture_file(name)
        with Image.open(path, formats=("PNG",)) as image:
            size = image.width, image.height
        try:
            about = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            about = {}
        words = any(about.get(key) for key in ("title", "subtitle", "texts"))
        return film.Source(path, "image", *size, words=words)

    def _heard(self, name: str) -> Path:
        for kind in ("sound", "music"):
            try:
                return self.media.find(kind, name)
            except NotFound:
                continue
        raise NotFound(
            f"The project has no sound or tune called '{name}'.",
            hint="forge_create_sound and forge_create_music make one; forge_list_media shows the names.",
        )

    def _sounds(self, params: EditVideoInput, plan: film.Plan) -> list[dict[str, Any]]:
        def one(sound: FilmSound, at: float, out: float) -> dict[str, Any]:
            return {
                "path": str(self._heard(sound.name)), "at": at, "skip": sound.skip, "volume": sound.volume,
                "fade_in": sound.fade_in, "fade_out": sound.fade_out or out,
            }  # fmt: skip

        made = [one(s, s.start, 0.0) for s in params.sounds]
        made += [
            one(FilmSound(name=c.scene.sound), c.start, 0.0) for c in plan.cuts if c.scene.sound
        ]
        if params.music:
            quiet = params.music.model_copy()
            made.append(one(quiet, quiet.start, min(1.5, plan.seconds / 4)))
        return made

    async def edit(self, params: EditVideoInput, report: ReportFn | None) -> Answer:
        project, created = await self.projects.ensure_active()
        width, height = size_of(params.shape, params.quality)
        self.limits.render_resolution(width, height)
        folder = self._workshop()
        try:  # what is missing or wrong is said at once, not when the job runs
            plan = film.planned(params, lambda scene: self._source(scene, folder, width, height))
            sounds = self._sounds(params, plan)
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise

        async def runner(handle: JobHandle) -> JobOutcome:
            try:
                overlays, sizes = [], []
                for index, (one, _, _) in enumerate(plan.captions):
                    drawn, px = await asyncio.to_thread(film.caption, one, width, height)
                    overlays.append(folder / f"caption{index}.png")
                    overlays[-1].write_bytes(draw.png(drawn))
                    sizes.append(px)
                moments = film.looked_at(plan)
                stills = [folder / f"still{i}.png" for i in range(len(moments))]
                result = await self.backend.execute(
                    "video.edit",
                    {
                        **film.job(plan, params, overlays), "path": str(folder / "film.mp4"),
                        "sounds": sounds,
                        "stills": [{"at": at, "path": str(p)} for (at, _), p in zip(moments, stills, strict=True)],
                    },
                    timeout_s=max(600.0, plan.seconds * 60), on_progress=handle.progress,
                )  # fmt: skip
                seen = [(at, draw.opened(p)) for (at, _), p in zip(moments, stills, strict=True)]
                findings = film.checked(params, plan, sizes, seen)
                recipe = params.model_dump(mode="json", exclude={"name", "wait", "timeout_s"}, exclude_none=True)  # fmt: skip
                file, artifacts = await self._kept(params.name, result, {"recipe": recipe}, seen)
            finally:
                shutil.rmtree(folder, ignore_errors=True)
            scenes = [{"scene": c.label, "start": round(c.start, 2), "end": round(c.end, 2)} for c in plan.cuts]  # fmt: skip
            return JobOutcome(
                {
                    "file": file.model_dump(mode="json"), "video": result.data["video"], "scenes": scenes,
                    "findings": [vars(f) for f in findings], "warnings": result.warnings,
                },
                artifacts,
            )  # fmt: skip

        asked = params.model_dump(mode="json", exclude={"wait", "timeout_s"})
        record = await submit_and_wait(
            self.jobs, "forge_edit_video", asked, runner, wait=params.wait, timeout_s=params.timeout_s,
            job_timeout_s=max(1200.0, plan.seconds * 60 + 300), project_id=project.id, report=report,
        )  # fmt: skip
        return self._answer(record, project.slug if created else None)

    def _answer(self, record: JobRecord, created: str | None) -> Answer:
        warnings = [f"No project was active, so '{created}' was created automatically."] if created else []  # fmt: skip
        if record.state is JobState.succeeded and record.result is not None:
            result = dict(record.result)
            warnings += result.pop("warnings", [])
            data = VideoData.model_validate({**result, "job_state": record.state.value})
            return data, record, record.artifacts, warnings
        raise_for_failed_job(record)
        return VideoData(job_state=record.state.value), record, [], warnings
