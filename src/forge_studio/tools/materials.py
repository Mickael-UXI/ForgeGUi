"""Material tools: PBR and procedural creation, assignment, texture wiring, previews, library."""

from __future__ import annotations

from forge_studio.context import AppContext
from forge_studio.models.common import ToolOutput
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
    LibraryListData,
    LibraryListInput,
    LibraryLoadData,
    LibraryLoadInput,
    LibrarySaveData,
    LibrarySaveInput,
    RenderMaterialPreviewData,
    RenderMaterialPreviewInput,
    SetTextureResolutionData,
    SetTextureResolutionInput,
)
from forge_studio.tools.registry import ToolCallContext, ToolHints, forge_tool


@forge_tool(
    name="forge_create_pbr_material",
    title="Create PBR material",
    group="materials",
    what=(
        "Builds a physically based (Principled BSDF) material from base colour, metallic, "
        "roughness, IOR, alpha, emission and subsurface values, and optionally connects image "
        "textures (base_color, roughness, metallic, normal, height, ao, emission, alpha, orm). "
        "Colour spaces are set correctly (sRGB for colour and emission, Non-Color for data maps) "
        "and a DirectX normal map can be flipped to OpenGL. Textures are loaded and checked "
        "before anything is changed. Procedural node setup from your values, no AI."
    ),
    when="To define a surface with exact values or with texture files you already have. For a built-in look without image files use forge_create_procedural_material.",
    returns="The material's facts (values, each texture's file, colour space, size and what it drives), what was wired, and whether an existing material was replaced.",
    input_model=CreatePBRMaterialInput,
    data_model=CreateMaterialData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    example={"name": "BrushedSteel", "base_color": "#B8BCC2", "metallic": 1.0, "roughness": 0.35},
)  # fmt: skip
async def create_pbr_material(
    app: AppContext, params: CreatePBRMaterialInput, ctx: ToolCallContext
) -> ToolOutput[CreateMaterialData]:
    data, warnings = await app.materials.create_pbr(params)
    count = len(data.wired)
    verb = "Rebuilt" if data.replaced else "Created"
    suffix = f" with {count} texture(s)" if count else ""
    return ToolOutput(
        summary=f"{verb} PBR material '{data.material.name}'{suffix}.",
        data=data, warnings=warnings,
        next_steps=["forge_apply_material", "forge_render_material_preview", "forge_assign_texture"],
    )  # fmt: skip


@forge_tool(
    name="forge_create_procedural_material",
    title="Create procedural material",
    group="materials",
    what=(
        "Builds a material from one of 13 presets made of Blender's procedural texture nodes: "
        "metal, brushed_metal, painted_metal, wood, concrete, brick, stone, fabric, leather, "
        "glass, plastic, rust, scifi_panel. Colours, scale, roughness, relief, wear and a seed "
        "are adjustable; the same seed and settings always build the identical node graph. "
        "Patterns are mathematical, so they have no resolution and need no image files. "
        "Procedural, not AI-generated."
    ),
    when="For a quick believable surface without textures, or as a base to bake later. Use coordinates='object' for seamless 3D patterns, 'uv' when the pattern must follow the UV map.",
    returns="The material's facts including a node-graph fingerprint, the parameter values actually used (defaults filled in) and a one-line description of the preset.",
    input_model=CreateProceduralMaterialInput,
    data_model=CreateProceduralData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    example={"name": "OldRust", "preset": "rust", "wear": 0.7, "seed": 12},
)  # fmt: skip
async def create_procedural_material(
    app: AppContext, params: CreateProceduralMaterialInput, ctx: ToolCallContext
) -> ToolOutput[CreateProceduralData]:
    data, warnings = await app.materials.create_procedural(params)
    verb = "Rebuilt" if data.replaced else "Created"
    return ToolOutput(
        summary=f"{verb} '{data.material.name}' from the {data.preset} preset (seed {params.seed}).",
        data=data, warnings=warnings,
        next_steps=["forge_apply_material", "forge_render_material_preview", "forge_bake_textures"],
    )  # fmt: skip


@forge_tool(
    name="forge_apply_material",
    title="Apply material",
    group="materials",
    what=(
        "Assigns an existing material to mesh objects: replace_all makes it the only material, "
        "append adds a slot, slot fills a given slot, faces gives selected faces the material "
        "(by direction, index list or box) so one object can carry several. Objects that share "
        "a mesh share the change; a warning says so. Edits material slots only, no geometry."
        " Procedural."
    ),
    when="After creating a material, or to paint part of an object with a different one (for example the top faces with a metal and the rest with plastic).",
    returns="Per object: its material slots, which material is in each and how many faces use it.",
    input_model=ApplyMaterialInput,
    data_model=ApplyMaterialData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    example={"objects": ["Body"], "material": "BrushedSteel"},
)  # fmt: skip
async def apply_material(
    app: AppContext, params: ApplyMaterialInput, ctx: ToolCallContext
) -> ToolOutput[ApplyMaterialData]:
    data, warnings = await app.materials.apply(params)
    names = ", ".join(r.object for r in data.results[:5])
    return ToolOutput(
        summary=f"Applied '{data.material}' ({params.mode.value}) to {names}.",
        data=data, warnings=warnings,
        next_steps=["forge_render_material_preview", "forge_inspect_material", "forge_undo"],
    )  # fmt: skip


@forge_tool(
    name="forge_assign_texture",
    title="Assign texture to material",
    group="materials",
    what=(
        "Connects an image file to one input of a PBR material: base_color, roughness, metallic, "
        "normal, height, ao, emission, alpha or orm (a packed map with ambient occlusion in red, "
        "roughness in green, metallic in blue). Picks the right colour space, can flip a "
        "DirectX normal map, tile the texture, invert glossiness maps and choose bump or "
        "displacement for height. Re-assigning a slot replaces its previous texture. Procedural "
        "node setup, no AI."
    ),
    when="To add or swap a single texture on a material you already have, for example after downloading a texture set.",
    returns="What was connected (image, file path, colour space, size) and the material's facts after the change.",
    input_model=AssignTextureInput,
    data_model=AssignTextureData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    example={"material": "BrushedSteel", "slot": "normal", "path": "/data/forge/textures/steel_n.png"},
)  # fmt: skip
async def assign_texture(
    app: AppContext, params: AssignTextureInput, ctx: ToolCallContext
) -> ToolOutput[AssignTextureData]:
    data, warnings = await app.materials.assign_texture(params)
    w = data.wired
    return ToolOutput(
        summary=f"Connected {w.image} ({w.size_px[0]}x{w.size_px[1]}, {w.color_space}) to {params.slot.value} of '{data.material.name}'.",
        data=data, warnings=warnings,
        next_steps=["forge_render_material_preview", "forge_inspect_material", "forge_undo"],
    )  # fmt: skip


@forge_tool(
    name="forge_inspect_material",
    title="Inspect materials",
    group="materials",
    what=(
        "Reports facts about materials without changing anything: Principled values, every image "
        "texture (file, whether the file exists, packed or generated, colour space, pixel size, "
        "power of two, what it drives, whether its output is connected), shader node types, "
        "alpha mode, a node-graph fingerprint, and for objects how faces map to material slots. "
        "Reports only; no judgement. Procedural analysis."
    ),
    when="Before export to find missing or unlinked textures and wrong colour spaces, or to understand a material you imported.",
    returns="Per material and per object the measured facts listed above.",
    input_model=InspectMaterialInput,
    data_model=InspectMaterialData,
    hints=ToolHints(read_only=True, idempotent=True),
    engine="procedural",
    requires_blender=True,
    example={"objects": ["Body"]},
)  # fmt: skip
async def inspect_material(
    app: AppContext, params: InspectMaterialInput, ctx: ToolCallContext
) -> ToolOutput[InspectMaterialData]:
    data, warnings = await app.materials.inspect(params)
    textures = [t for m in data.materials for t in m.textures]
    missing = [t for t in textures if t.file_exists is False and not t.packed and not t.generated]
    summary = f"Inspected {len(data.materials)} material(s) with {len(textures)} image texture(s)"
    problems = []
    if missing:
        problems.append(f"{len(missing)} missing file(s)")
    unconnected = sum(1 for t in textures if not t.output_connected)
    if unconnected:
        problems.append(f"{unconnected} unconnected")
    summary += f"; {', '.join(problems)}." if problems else "; none missing or unconnected."
    return ToolOutput(
        summary=summary, data=data, warnings=warnings,
        next_steps=["forge_assign_texture", "forge_apply_material", "forge_set_texture_resolution"],
    )  # fmt: skip


@forge_tool(
    name="forge_set_texture_resolution",
    title="Set texture resolution",
    group="materials",
    what=(
        "Shrinks the image textures of materials (or of the materials on given objects) so no "
        "side exceeds max_size pixels, optionally rounding each side down to a power of two. "
        "Resized copies are written as new files next to a directory you choose (default: the "
        "project's textures/resized); originals are never overwritten and the materials are "
        "re-pointed to the copies. It only makes images smaller. dry_run reports the plan. "
        "Procedural resampling, no AI."
    ),
    when="To fit a texture budget (for example 2048 px for a game prop) or to make non-power-of-two images engine friendly.",
    returns="Per image: size before and after, colour space and the new file path.",
    input_model=SetTextureResolutionInput,
    data_model=SetTextureResolutionData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    example={"objects": ["Body"], "max_size": 1024, "dry_run": True},
)  # fmt: skip
async def set_texture_resolution(
    app: AppContext, params: SetTextureResolutionInput, ctx: ToolCallContext
) -> ToolOutput[SetTextureResolutionData]:
    data, warnings = await app.materials.set_resolution(params)
    changed = sum(1 for i in data.images if i.changed)
    prefix = "Would resize" if data.dry_run else "Resized"
    return ToolOutput(
        summary=f"{prefix} {changed} of {len(data.images)} image(s) to at most {params.max_size} px.",
        data=data, warnings=warnings,
        next_steps=["forge_inspect_material", "forge_undo"] if not data.dry_run else ["forge_inspect_material"],
    )  # fmt: skip


@forge_tool(
    name="forge_render_material_preview",
    title="Render material preview",
    group="materials",
    what=(
        "Renders a PNG of one material on a sphere, cube or plane in a temporary studio scene "
        "(your scene, camera, lights and render settings are not touched). Runs as a job. "
        "Default engine is Cycles on CPU, which works everywhere; Workbench and Eevee need OpenGL. "
        "Procedural rendering, no AI."
    ),
    when="To see what a material looks like, compare presets or check texture and normal-map direction before applying it.",
    returns="The image path (versioned, never overwritten), the engine used and measured image statistics (size, mean colour, whether it is non-blank).",
    input_model=RenderMaterialPreviewInput,
    data_model=RenderMaterialPreviewData,
    hints=ToolHints(),
    engine="procedural",
    requires_blender=True,
    example={"material": "BrushedSteel", "shape": "sphere", "width": 512, "height": 512},
)  # fmt: skip
async def render_material_preview(
    app: AppContext, params: RenderMaterialPreviewInput, ctx: ToolCallContext
) -> ToolOutput[RenderMaterialPreviewData]:
    data, record, artifacts, warnings = await app.materials.preview(params, ctx.report)
    if data.path:
        blank = data.image is not None and data.image.nonblank is False
        if blank:
            warnings = [*warnings, "The preview looks blank; check the material's values."]
        summary = f"Rendered {data.shape} preview of '{data.material}' to {data.path}."
    else:
        summary = (
            f"Preview job {record.id} is {record.state.value}; poll it with forge_get_job_status."
        )
    return ToolOutput(
        summary=summary, data=data, warnings=warnings, artifacts=artifacts, job_id=record.id,
        next_steps=["forge_apply_material", "forge_render_preview"] if data.path else ["forge_get_job_status", "forge_cancel_job"],
    )  # fmt: skip


@forge_tool(
    name="forge_material_library_save",
    title="Save material to library",
    group="materials",
    what=(
        "Stores a scene material in the library under FORGE_HOME/library/materials/<name>/ as a "
        "versioned material.json (node graph, values, links) plus a textures/ folder with a "
        "checksum for every image. Packed and generated images are written out as PNG. Only "
        "common shader, texture, vector and colour nodes are stored; materials with script or "
        "group nodes are refused. The entry is written to a staging folder and renamed into "
        "place. Procedural storage, no AI."
    ),
    when="To reuse a material in other projects or share it as a folder. Pair with forge_material_library_load.",
    returns="The library name, folder path, node and texture counts, size and graph fingerprint.",
    input_model=LibrarySaveInput,
    data_model=LibrarySaveData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    example={"material": "BrushedSteel", "library_name": "brushed-steel", "tags": ["metal"]},
)  # fmt: skip
async def material_library_save(
    app: AppContext, params: LibrarySaveInput, ctx: ToolCallContext
) -> ToolOutput[LibrarySaveData]:
    data, warnings = await app.materials.library_save(params)
    verb = "Replaced" if data.replaced else "Saved"
    return ToolOutput(
        summary=f"{verb} library entry '{data.library_name}' ({data.node_count} nodes, {data.texture_count} texture(s)).",
        data=data, warnings=warnings,
        next_steps=["forge_material_library_list", "forge_material_library_load"],
    )  # fmt: skip


@forge_tool(
    name="forge_material_library_list",
    title="List library materials",
    group="materials",
    what=(
        "Lists the material library: name, description, tags, creation time, Blender version, "
        "texture count and size. Entries whose files are missing or damaged are listed as "
        "invalid with the problem instead of being hidden. Reads the folder only. "
        "No 3D generation."
    ),
    when="To find a stored material before loading it, or to check what a shared library folder contains.",
    returns="The matching entries (up to the limit), the total count and the library folder.",
    input_model=LibraryListInput,
    data_model=LibraryListData,
    hints=ToolHints(read_only=True, idempotent=True),
    engine="none",
    requires_blender=False,
    example={"query": "metal"},
)  # fmt: skip
async def material_library_list(
    app: AppContext, params: LibraryListInput, ctx: ToolCallContext
) -> ToolOutput[LibraryListData]:
    data, warnings = await app.materials.library_list(params)
    return ToolOutput(
        summary=f"{data.total} library material(s) match; showing {len(data.entries)}.",
        data=data, warnings=warnings,
        next_steps=["forge_material_library_load", "forge_material_library_save"],
    )  # fmt: skip


@forge_tool(
    name="forge_material_library_load",
    title="Load library material",
    group="materials",
    what=(
        "Rebuilds a library material in the current scene. The entry is validated first: format "
        "version, only allowed node types, plain texture file names and a sha256 check of every "
        "texture. Textures are copied into the project (textures/<material name>/) so the "
        "project stays self-contained. A damaged entry is refused, nothing is loaded. "
        "Procedural rebuild, no AI."
    ),
    when="To bring a stored material into a project, or to make a variant by loading under another name.",
    returns="The loaded material's facts, the project texture folder, how many textures were copied and whether their checksums were verified.",
    input_model=LibraryLoadInput,
    data_model=LibraryLoadData,
    hints=ToolHints(destructive=True),
    engine="procedural",
    requires_blender=True,
    example={"library_name": "brushed-steel"},
)  # fmt: skip
async def material_library_load(
    app: AppContext, params: LibraryLoadInput, ctx: ToolCallContext
) -> ToolOutput[LibraryLoadData]:
    data, warnings = await app.materials.library_load(params)
    return ToolOutput(
        summary=f"Loaded '{params.library_name}' as material '{data.material.name}' ({data.textures_copied} texture(s) copied).",
        data=data, warnings=warnings,
        next_steps=["forge_apply_material", "forge_render_material_preview", "forge_undo"],
    )  # fmt: skip
