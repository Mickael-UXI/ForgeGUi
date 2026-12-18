# Writing a tool

A tool is one async function plus metadata. The MCP SDK is not imported anywhere in `tools/`, so a
tool survives SDK changes. Use an existing module as a template (`forge_studio/tools/objects.py`
for a Blender-backed tool, `tools/jobs.py` for a pure one).

## 1. Input and output models (`forge_studio/models/`)

```python
class ScaleAllInput(ToolInput):               # ToolInput forbids unknown fields
    factor: float = Field(gt=0, le=1000, description="Uniform scale factor.")

class ScaleAllData(BaseModel):
    objects: int
```

Rules: every field has a `description` (a test fails otherwise); bounds and `max_length` on every
number/string/list; IDs and names validated; no free-form dicts; no paths unless they go through
`PathPolicy`.

## 2. Blender command, if the tool touches the scene (`blender_runtime/commands/`)

```python
@command("modeling.scale_all", {"factor": S.num(required=True, minimum=0.0001, maximum=1000)}, mutating=True)
def scale_all(ctx: CommandContext, params: dict[str, Any]) -> dict[str, Any]:
    ...
    return {"objects": n}
```

Commands are named, schema-checked and registered; there is deliberately no way to send code.
`blender_runtime` must not import `forge_studio` and must stay compatible with Blender's bundled
Python (avoid syntax newer than 3.10). Resolve every path with `check_path`.

## 3. Service (`forge_studio/services/`)

Validation against limits, project/active-scene state, calls to `backend.execute("modeling.scale_all", ...)`,
backups before destructive actions, audit rows after success. Slow work is a job via
`submit_and_wait` (progress, cancel, timeout, persistence for free).

## 4. The tool (`forge_studio/tools/`)

```python
@forge_tool(
    name="forge_scale_all_objects",          # forge_<verb>_<noun>
    title="Scale all objects",
    group="modeling",                        # must exist in scripts/gen_tool_docs.py GROUP_TITLES
    what="Uniformly scales every object in the live scene.",
    when="Use to resize a whole scene at once. Not for one object: use forge_transform_object.",
    returns="How many objects were scaled.",
    input_model=ScaleAllInput,
    data_model=ScaleAllData,
    hints=ToolHints(),                       # read_only / destructive / idempotent / open_world, honestly
    engine="procedural",                     # "none", "procedural" or "ai"
    requires_blender=True,
    example={"factor": 2.0},
)
async def scale_all_objects(app: AppContext, params: ScaleAllInput, ctx: ToolCallContext) -> ToolOutput[ScaleAllData]:
    data = await app.scene.scale_all(params.factor)
    return ToolOutput(summary=f"Scaled {data.objects} object(s).", data=data,
                      next_steps=["forge_render_preview"])
```

Modules in `tools/` are auto-discovered; there is no registry line to add. `next_steps` may only
name tools that exist (a test checks it). Raise a `ForgeError` subclass with a stable `code` and a
`hint`; never return or log a raw traceback.

## 5. Tests

- A real-Blender test in `tests/blender/` (it runs once per available launcher). Assert real
  results (counts, dimensions, file contents), not just `ok`.
- Negative tests: bad input, missing object, limit exceeded, state unchanged after failure.
- Security-relevant behaviour gets a test that fails if the guard is removed (try it).

## 6. Docs and snapshot

```bash
python scripts/gen_tool_docs.py                      # docs/tools/
FORGE_UPDATE_SNAPSHOTS=1 pytest tests/protocol -k snapshot   # public contract snapshot, review the diff
```

Add the feature to [`docs/SUPPORT_MATRIX.md`](SUPPORT_MATRIX.md) with the proving test, and remove it
from the [roadmap](ROADMAP.md). If you cannot verify something, say so in the matrix.
