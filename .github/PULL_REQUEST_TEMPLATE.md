## What changed


## How it was verified
<!-- Exact commands and results. Say which Blender launcher(s) you ran: binary / bpy. -->

## What could not be verified


## Checklist
- [ ] `ruff check . && ruff format --check . && mypy` pass
- [ ] `pytest -q` passes (or `-m "not blender"` with the reason)
- [ ] `python scripts/gen_tool_docs.py --check` passes
- [ ] `docs/SUPPORT_MATRIX.md` updated (Verified only with a named passing test)
- [ ] No new shell/eval/exec path, no secret in logs/args, paths go through `security/paths.py`
