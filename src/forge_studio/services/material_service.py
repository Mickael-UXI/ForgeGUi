"""Materials: create, apply, texture wiring, inspection, previews and the on-disk library.

The Blender worker builds and reads node graphs (``materials.*`` commands). This service adds what
needs the server: path policy for texture files, snapshots, jobs for renders, and the library
folder (``FORGE_HOME/library/materials/<name>/{material.json, textures/}``). Library files are
written to a staging folder and renamed into place, so a crash never leaves a half-written entry.
Library content is untrusted on load: sizes are capped, texture names must be plain file names,
and every texture's sha256 is checked against the record before Blender sees it.
"""

from __future__ import annotations

import asyncio
import json
import re
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from forge_studio.backends.base import BlenderBackend
from forge_studio.errors import (
    FileExists,
    ForgeError,
    LibraryEntryInvalid,
    LibraryEntryNotFound,
)
from forge_studio.ids import new_ulid
from forge_studio.jobs import JobHandle, JobManager, JobOutcome
from forge_studio.models.common import Artifact
from forge_studio.models.jobs import JobRecord, JobState
from forge_studio.models.materials import (
    ApplyMaterialData,
    ApplyMaterialInput,
    AssignTextureData,
    AssignTextureInput,
    CreateMaterialData,
    CreatePBRMaterialInput,
    CreateProceduralData,
    CreateProceduralMaterialInput,
    InspectMaterialData,
    InspectMaterialInput,
    LibraryEntry,
    LibraryListData,
    LibraryListInput,
    LibraryLoadData,
    LibraryLoadInput,
    LibrarySaveData,
    LibrarySaveInput,
    MaterialInfo,
    RenderMaterialPreviewData,
    RenderMaterialPreviewInput,
    SetTextureResolutionData,
    SetTextureResolutionInput,
)
from forge_studio.security import Limits, PathPolicy
from forge_studio.security.paths import atomic_write_json, sanitize_filename, sha256_file
from forge_studio.services.job_helpers import ReportFn, submit_and_wait
from forge_studio.services.modeling_service import ModelingService
from forge_studio.services.project_service import ProjectService
from forge_studio.services.render_service import raise_for_failed_job

FORMAT_VERSION = 1
DOCUMENT_KIND = "forge-material"
MAX_DOCUMENT_BYTES = 8 * 1024 * 1024
SAFE_TEXTURE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
SAFE_LIBRARY_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


# --- blocking helpers (run in a thread) ----------------------------------------------------------


def _check_texture_file(path: Path, limits: Limits) -> None:
    """Enforce the file-size limit when the file exists; the worker reports a missing one."""
    if path.is_file():
        limits.file_size(path.stat().st_size)


def _read_document(directory: Path) -> dict[str, Any]:
    file = directory / "material.json"
    if not file.is_file():
        raise LibraryEntryInvalid(
            f"'{directory.name}' has no material.json.", details={"entry": directory.name}
        )
    if file.stat().st_size > MAX_DOCUMENT_BYTES:
        raise LibraryEntryInvalid(
            f"material.json of '{directory.name}' is larger than {MAX_DOCUMENT_BYTES} bytes."
        )
    try:
        document = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise LibraryEntryInvalid(
            f"material.json of '{directory.name}' is not valid JSON: {exc}"
        ) from exc
    if not isinstance(document, dict) or document.get("kind") != DOCUMENT_KIND:
        raise LibraryEntryInvalid(f"'{directory.name}' is not a Forge material entry.")
    if document.get("format_version") != FORMAT_VERSION:
        raise LibraryEntryInvalid(
            f"'{directory.name}' has format_version {document.get('format_version')!r}; "
            f"this server reads {FORMAT_VERSION}.",
            details={"supported": [FORMAT_VERSION]},
        )
    return document


def _verify_textures(directory: Path, document: dict[str, Any]) -> int:
    """Check every listed texture exists and matches its sha256; returns how many were checked."""
    textures = document.get("textures", [])
    if not isinstance(textures, list):
        raise LibraryEntryInvalid("'textures' must be a list.")
    for record in textures:
        name = record.get("filename") if isinstance(record, dict) else None
        digest = record.get("sha256") if isinstance(record, dict) else None
        if not isinstance(name, str) or not SAFE_TEXTURE_NAME.match(name):
            raise LibraryEntryInvalid(f"Unsafe texture file name in the library: {name!r}.")
        file = directory / "textures" / name
        if not file.is_file():
            raise LibraryEntryInvalid(f"Texture '{name}' is missing from the library entry.")
        if sha256_file(file) != digest:
            raise LibraryEntryInvalid(
                f"Texture '{name}' does not match its recorded checksum; the entry was modified.",
                details={"texture": name},
            )
    return len(textures)


def _folder_size(directory: Path) -> int:
    return sum(f.stat().st_size for f in directory.rglob("*") if f.is_file())


def _publish_directory(staging: Path, target: Path, overwrite: bool) -> bool:
    """Move ``staging`` to ``target``; with overwrite the old entry is replaced, undone on failure."""
    replaced = target.exists()
    if replaced and not overwrite:
        raise FileExists(
            f"Library entry '{target.name}' already exists.", details={"path": str(target)}
        )
    backup = target.with_name(f".old-{new_ulid()}")
    if replaced:
        target.rename(backup)
    try:
        staging.rename(target)
    except OSError:
        if replaced:
            backup.rename(target)
        raise
    if replaced:
        shutil.rmtree(backup, ignore_errors=True)
    return replaced


def _list_entries(root: Path, query: str | None) -> list[LibraryEntry]:
    if not root.is_dir():
        return []
    needle = query.lower() if query else None
    entries: list[LibraryEntry] = []
    for directory in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")):
        try:
            document = _read_document(directory)
            textures = len(document.get("textures", []))
            entry = LibraryEntry(
                library_name=directory.name,
                description=str(document.get("description", "")),
                tags=[str(t) for t in document.get("tags", [])],
                created_at=document.get("created_at"),
                blender_version=document.get("blender_version"),
                texture_count=textures,
                size_bytes=_folder_size(directory),
                valid=True,
            )
        except (ForgeError, OSError, TypeError) as exc:
            entry = LibraryEntry(library_name=directory.name, valid=False, problem=str(exc)[:300])
        haystack = " ".join([entry.library_name, entry.description, *entry.tags]).lower()
        if needle is None or needle in haystack:
            entries.append(entry)
    return entries


def _copy_textures(source: Path, destination: Path, document: dict[str, Any]) -> int:
    destination.mkdir(parents=True, exist_ok=True)
    count = 0
    for record in document.get("textures", []):
        shutil.copyfile(source / "textures" / record["filename"], destination / record["filename"])
        count += 1
    return count


class MaterialService:
    def __init__(
        self,
        backend: BlenderBackend,
        modeling: ModelingService,
        projects: ProjectService,
        jobs: JobManager,
        limits: Limits,
        policy: PathPolicy,
        home: Path,
    ) -> None:
        self.backend = backend
        self.modeling = modeling
        self.projects = projects
        self.jobs = jobs
        self.limits = limits
        self.policy = policy
        self.library_root = home / "library" / "materials"

    # --- helpers -------------------------------------------------------------------------------

    @property
    def _max_texture_px(self) -> int:
        return self.limits.s.max_texture_px

    async def _texture_path(self, raw: str) -> str:
        resolved = self.policy.resolve(raw)
        await asyncio.to_thread(_check_texture_file, resolved, self.limits)
        return str(resolved)

    @staticmethod
    def _material(raw: dict[str, Any]) -> MaterialInfo:
        return MaterialInfo.model_validate(raw)

    # --- create --------------------------------------------------------------------------------

    async def create_pbr(
        self, params: CreatePBRMaterialInput
    ) -> tuple[CreateMaterialData, list[str]]:
        textures = {
            slot.value: await self._texture_path(path)
            for slot, path in (params.textures or {}).items()
        }
        payload = {
            "name": params.name,
            "overwrite": params.overwrite,
            "base_color": params.base_color,
            "metallic": params.metallic,
            "roughness": params.roughness,
            "ior": params.ior,
            "alpha": params.alpha,
            "alpha_mode": params.alpha_mode.value,
            "emission_color": params.emission_color,
            "emission_strength": params.emission_strength,
            "subsurface": params.subsurface,
            "textures": textures or None,
            "normal_convention": params.normal_convention.value,
            "normal_strength": params.normal_strength,
            "height_mode": params.height_mode.value,
            "height_strength": params.height_strength,
            "tiling": params.tiling,
            "uv_map": params.uv_map,
            "max_texture_px": self._max_texture_px,
        }
        result, snapshot_id, warnings = await self.modeling.run_guarded(
            "forge_create_pbr_material", "materials.create_pbr", payload,
            snapshot=params.snapshot and params.overwrite, rollback=True,
        )  # fmt: skip
        d = result.data
        return (
            CreateMaterialData(
                material=self._material(d["material"]),
                replaced=d["replaced"],
                wired=d["wired"],
                snapshot_id=snapshot_id,
            ),
            warnings,
        )

    async def create_procedural(
        self, params: CreateProceduralMaterialInput
    ) -> tuple[CreateProceduralData, list[str]]:
        payload = {
            "name": params.name,
            "overwrite": params.overwrite,
            "preset": params.preset.value,
            "color": params.color,
            "color2": params.color2,
            "scale": params.scale,
            "roughness": params.roughness,
            "bump": params.bump,
            "wear": params.wear,
            "emission_strength": params.emission_strength,
            "seed": params.seed,
            "coordinates": params.coordinates.value,
        }
        result, snapshot_id, warnings = await self.modeling.run_guarded(
            "forge_create_procedural_material", "materials.create_procedural", payload,
            snapshot=params.snapshot and params.overwrite, rollback=True,
        )  # fmt: skip
        d = result.data
        return (
            CreateProceduralData(
                material=self._material(d["material"]),
                preset=d["preset"],
                parameters=d["parameters"],
                note=d["note"],
                replaced=d["replaced"],
                snapshot_id=snapshot_id,
            ),
            warnings,
        )

    # --- apply, assign, inspect, resolution -------------------------------------------------------

    async def apply(self, params: ApplyMaterialInput) -> tuple[ApplyMaterialData, list[str]]:
        payload = {
            "objects": params.objects,
            "material": params.material,
            "mode": params.mode.value,
            "slot_index": params.slot_index,
            "selector": params.selector.model_dump(exclude_none=True) if params.selector else None,
        }
        result, snapshot_id, warnings = await self.modeling.run_guarded(
            "forge_apply_material", "materials.apply", payload,
            snapshot=params.snapshot, rollback=True,
        )  # fmt: skip
        d = result.data
        return (
            ApplyMaterialData(
                material=d["material"],
                mode=d["mode"],
                results=d["results"],
                snapshot_id=snapshot_id,
            ),
            warnings,
        )

    async def assign_texture(
        self, params: AssignTextureInput
    ) -> tuple[AssignTextureData, list[str]]:
        payload = {
            "material": params.material,
            "slot": params.slot.value,
            "path": await self._texture_path(params.path),
            "color_space": params.color_space.value,
            "normal_convention": params.normal_convention.value,
            "strength": params.strength,
            "tiling": params.tiling,
            "uv_map": params.uv_map,
            "height_mode": params.height_mode.value,
            "invert": params.invert,
            "max_texture_px": self._max_texture_px,
        }
        result, snapshot_id, warnings = await self.modeling.run_guarded(
            "forge_assign_texture", "materials.assign_texture", payload,
            snapshot=params.snapshot, rollback=True,
        )  # fmt: skip
        d = result.data
        return (
            AssignTextureData(
                wired=d["wired"], material=self._material(d["material"]), snapshot_id=snapshot_id
            ),
            warnings,
        )

    async def inspect(self, params: InspectMaterialInput) -> tuple[InspectMaterialData, list[str]]:
        result = await self.backend.execute(
            "materials.inspect",
            {
                "materials": params.materials,
                "objects": params.objects,
                "all": params.all_materials,
            },
        )
        d = result.data
        return (
            InspectMaterialData(
                materials=[self._material(m) for m in d["materials"]], objects=d["objects"]
            ),
            list(result.warnings),
        )

    async def set_resolution(
        self, params: SetTextureResolutionInput
    ) -> tuple[SetTextureResolutionData, list[str]]:
        project, auto_created = await self.projects.ensure_active()
        directory: str | None = None
        if not params.dry_run:
            default = self.projects.manager.directory(project) / "textures" / "resized"
            directory = str(self.policy.resolve(params.directory or default))
        payload = {
            "materials": params.materials,
            "objects": params.objects,
            "max_size": params.max_size,
            "power_of_two": params.power_of_two,
            "directory": directory,
            "dry_run": params.dry_run,
        }
        if params.dry_run:
            result = await self.backend.execute("materials.set_resolution", payload)
            snapshot_id, warnings = None, list(result.warnings)
        else:
            result, snapshot_id, warnings = await self.modeling.run_guarded(
                "forge_set_texture_resolution", "materials.set_resolution", payload,
                snapshot=params.snapshot, rollback=True,
            )  # fmt: skip
        if auto_created:
            warnings.append(
                f"No project was active, so the project '{project.slug}' was created automatically."
            )
        d = result.data
        return (
            SetTextureResolutionData(
                images=d["images"], dry_run=d["dry_run"], snapshot_id=snapshot_id
            ),
            warnings,
        )

    # --- preview -------------------------------------------------------------------------------

    async def preview(
        self, params: RenderMaterialPreviewInput, report: ReportFn | None
    ) -> tuple[RenderMaterialPreviewData, JobRecord, list[Artifact], list[str]]:
        project, auto_created = await self.projects.ensure_active()
        self.limits.render_resolution(params.width, params.height)
        self.limits.render_samples(params.samples)
        stem = params.name or f"material_{params.material}"
        target = self.projects.manager.render_path(project, stem)
        path = self.policy.resolve(target, within=self.projects.manager.directory(project))
        payload = {
            "path": str(path),
            "material": params.material,
            "shape": params.shape.value,
            "width": params.width,
            "height": params.height,
            "engine": params.engine.value,
            "samples": params.samples,
        }

        async def runner(handle: JobHandle) -> JobOutcome:
            await self.projects.flush_autosave()
            result = await self.backend.execute(
                "materials.preview", payload,
                timeout_s=params.timeout_s * 4, on_progress=handle.progress,
            )  # fmt: skip
            artifacts = [Artifact.model_validate(a) for a in result.artifacts]
            return JobOutcome({**result.data, "warnings": result.warnings}, artifacts)

        record = await submit_and_wait(
            self.jobs, "forge_render_material_preview", payload, runner,
            wait=params.wait, timeout_s=params.timeout_s,
            job_timeout_s=max(params.timeout_s * 4, 600.0),
            project_id=project.id, report=report,
        )  # fmt: skip
        warnings = (
            [f"No project was active, so '{project.slug}' was created automatically."]
            if auto_created
            else []
        )
        if record.state is JobState.succeeded and record.result is not None:
            r = record.result
            warnings += list(r.get("warnings", []))
            data = RenderMaterialPreviewData(
                path=r["path"], material=r["material"], shape=r["shape"], engine=r["engine"],
                samples=r.get("samples"), image=r["image"], job_state=record.state.value,
            )  # fmt: skip
            return data, record, record.artifacts, warnings
        raise_for_failed_job(record)
        return RenderMaterialPreviewData(job_state=record.state.value), record, [], warnings

    # --- library -------------------------------------------------------------------------------

    def _entry_dir(self, library_name: str) -> Path:
        if not SAFE_LIBRARY_NAME.match(library_name):
            raise LibraryEntryInvalid(f"'{library_name}' is not a valid library name.")
        return self.policy.resolve(self.library_root / library_name)

    async def library_save(self, params: LibrarySaveInput) -> tuple[LibrarySaveData, list[str]]:
        library_name = params.library_name or sanitize_filename(
            params.material, max_len=64, fallback="material"
        ).replace(".", "_")
        target = self._entry_dir(library_name)
        if await asyncio.to_thread(target.exists) and not params.overwrite:
            raise FileExists(
                f"Library entry '{library_name}' already exists.",
                details={"path": str(target)},
                hint="Pass overwrite=true to replace it, or choose another library_name.",
            )
        staging = self.policy.resolve(self.library_root / f".staging-{new_ulid()}")
        await asyncio.to_thread(staging.mkdir, parents=True)
        try:
            result = await self.backend.execute(
                "materials.export_graph",
                {"material": params.material, "textures_dir": str(staging / "textures")},
            )
            graph = result.data
            document = {
                "kind": DOCUMENT_KIND,
                "format_version": FORMAT_VERSION,
                "name": library_name,
                "description": params.description,
                "tags": params.tags,
                "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "blender_version": graph["blender_version"],
                "source_material": graph["name"],
                "fingerprint": graph["fingerprint"],
                "settings": graph["settings"],
                "nodes": graph["nodes"],
                "links": graph["links"],
                "textures": graph["textures"],
            }
            await asyncio.to_thread(atomic_write_json, staging / "material.json", document)
            replaced = await asyncio.to_thread(
                _publish_directory, staging, target, params.overwrite
            )
        except BaseException:
            await asyncio.to_thread(shutil.rmtree, staging, True)
            raise
        size = await asyncio.to_thread(_folder_size, target)
        return (
            LibrarySaveData(
                library_name=library_name,
                path=str(target),
                texture_count=len(graph["textures"]),
                node_count=len(graph["nodes"]),
                size_bytes=size,
                fingerprint=graph["fingerprint"],
                replaced=replaced,
            ),
            list(result.warnings),
        )

    async def library_list(self, params: LibraryListInput) -> tuple[LibraryListData, list[str]]:
        entries = await asyncio.to_thread(_list_entries, self.library_root, params.query)
        warnings = [
            f"Library entry '{e.library_name}' is unusable: {e.problem}"
            for e in entries
            if not e.valid
        ]
        return (
            LibraryListData(
                entries=entries[: params.limit],
                total=len(entries),
                library_path=str(self.library_root),
            ),
            warnings[:10],
        )

    async def library_load(self, params: LibraryLoadInput) -> tuple[LibraryLoadData, list[str]]:
        source = self._entry_dir(params.library_name)
        if not await asyncio.to_thread(source.is_dir):
            raise LibraryEntryNotFound(f"Library entry '{params.library_name}' does not exist.")
        document = await asyncio.to_thread(_read_document, source)
        verified = await asyncio.to_thread(_verify_textures, source, document)

        material_name = params.name or params.library_name
        project, auto_created = await self.projects.ensure_active()
        textures = document.get("textures", [])
        destination = (
            self.policy.resolve(
                self.projects.manager.directory(project)
                / "textures"
                / sanitize_filename(material_name, fallback="material")
            )
            if textures
            else None
        )
        created_destination = False
        if destination is not None:
            if await asyncio.to_thread(destination.exists):
                if not params.overwrite:
                    raise FileExists(
                        f"The texture folder for '{material_name}' already exists in the project.",
                        details={"path": str(destination)},
                        hint="Pass overwrite=true to replace it, or choose another name.",
                    )
                await asyncio.to_thread(shutil.rmtree, destination)
            await asyncio.to_thread(_copy_textures, source, destination, document)
            created_destination = True
        try:
            result, snapshot_id, warnings = await self.modeling.run_guarded(
                "forge_material_library_load", "materials.import_graph",
                {
                    "spec": document,
                    "textures_dir": str(destination or source / "textures"),
                    "name": material_name,
                    "overwrite": params.overwrite,
                    "max_texture_px": self._max_texture_px,
                },
                snapshot=params.snapshot and params.overwrite, rollback=True,
            )  # fmt: skip
        except BaseException:
            if created_destination and destination is not None:
                await asyncio.to_thread(shutil.rmtree, destination, True)
            raise
        if auto_created:
            warnings.append(
                f"No project was active, so the project '{project.slug}' was created automatically."
            )
        d = result.data
        return (
            LibraryLoadData(
                material=self._material(d["material"]),
                replaced=d["replaced"],
                textures_dir=str(destination) if destination else None,
                textures_copied=len(textures),
                integrity_verified=verified == len(textures),
                snapshot_id=snapshot_id,
            ),
            warnings,
        )
