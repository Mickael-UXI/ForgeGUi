# Working on Forge Studio

The source code is private ([why, and what stays open](docs/decisions/0010-closed-source.md)); do not pass it on. The two rules that matter most: **never claim something works unless you ran
it**, and **security comes before features**.

## Setup

In the folder of the repository:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,bpy]"      # drop ,bpy if you have a Blender 4.2+ executable instead
pre-commit install               # optional: runs ruff, mypy and the docs check before each commit
```

## Before you open a pull request

```bash
ruff check . && ruff format --check .
mypy                              # strict
pytest -q                         # add -m "not blender" if you have no Blender
python scripts/gen_tool_docs.py --check
python scripts/smoke_test.py      # the end-to-end scenario
```

- Blender-backed tests run once per launcher found (binary and/or `bpy`). Say in the PR which you ran.
- New or changed behaviour needs a test that would fail without it. For a security guard, check that
  removing the guard makes the test fail.
- Never weaken or delete a test to get green. If a test is wrong, explain why in the PR.
- Update [`docs/SUPPORT_MATRIX.md`](docs/SUPPORT_MATRIX.md) in the same PR. Use **Verified** only when a
  named test or command passed; otherwise **Implemented, unverified**.
- A tool's public contract is snapshotted. If you changed it on purpose, regenerate with
  `FORGE_UPDATE_SNAPSHOTS=1 pytest tests/protocol -k snapshot` and review the diff.

## Rules for code

- Python 3.11+, fully typed (`mypy --strict`), Pydantic v2 models for every tool input and output.
- `blender_runtime/` runs inside Blender's Python: no imports from `forge_studio`, nothing newer than
  Python 3.10 syntax, no `print` to stdout except through the worker protocol.
- Nothing writes to **stdout** in the server (it is the stdio protocol channel); use `logging`.
- No `shell=True`, `eval`, `exec`, or a tool that accepts code. Paths go through `security/paths.py`.
- No stubs: do not advertise a tool that raises `NotImplementedError` or returns canned data.
- Distinguish **procedural** from **AI** generation in code, docs and tool descriptions.
- Do not copy code, assets or branding from proprietary products.

How to add a tool: [`docs/writing-a-tool.md`](docs/writing-a-tool.md).

## Commits and PRs

Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`, `chore:`, `refactor:`), small and focused.
PR description: what changed, how you verified it (exact commands and results), and what you could
not verify.

## Security issues

Never in a public issue; see [`SECURITY.md`](SECURITY.md).
