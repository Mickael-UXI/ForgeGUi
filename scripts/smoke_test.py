#!/usr/bin/env python3
"""End-to-end smoke test: the Phase 1 and Phase 2 gate scenarios over a real MCP stdio connection.

    Phase 1: "A red cube and a sphere, render a preview, export GLB."
    Phase 2: a modeled prop with a boolean cutout, bevelled edges, UVs and a PBR material is
             validated (a real, stored QC report) and exported with a verified round trip.

It starts ``python -m forge_studio serve`` as a subprocess (exactly what Claude Desktop does),
drives it with the official MCP client, and then checks the produced files *itself* (PNG header,
GLB header and length, SHA-256) instead of trusting the server's own report.

Exit code 0 = every step passed, 1 = a step failed, 2 = could not start (for example no Blender).
Uses a throw-away FORGE_HOME unless --home is given. Nothing is sent over the network.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import shutil
import struct
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from mcp.client import Client
from mcp.client.stdio import StdioServerParameters

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@dataclass
class Step:
    name: str
    ok: bool
    detail: str
    seconds: float


class Smoke:
    def __init__(self, client: Client) -> None:
        self.client = client
        self.steps: list[Step] = []

    async def call(self, tool: str, **arguments: Any) -> dict[str, Any]:
        result = await self.client.call_tool(tool, arguments)
        envelope = result.structured_content
        if envelope is None:  # rejected by the SDK layer before reaching our code
            return {
                "ok": False,
                "summary": str(result.content[0].text),
                "data": None,
                "error": None,
            }
        return dict(envelope)

    async def step(self, label: str, tool: str, check: Any, /, **arguments: Any) -> dict[str, Any]:
        started = time.monotonic()
        env = await self.call(tool, **arguments)
        error = env.get("error") or {}
        problem = None if env["ok"] else f"{error.get('code', 'ERROR')}: {env['summary']}"
        for name, value in (error.get("details") or {}).items():
            problem = f"{problem}\n       {name}: {value}"
        if problem is None:
            problem = check(env["data"], env)
        self.steps.append(
            Step(
                label,
                problem is None,
                env["summary"] if problem is None else problem,
                time.monotonic() - started,
            )
        )
        return env


def check_png(path: Path, width: int, height: int) -> str | None:
    blob = path.read_bytes()
    if blob[:8] != PNG_SIGNATURE:
        return f"{path.name} is not a PNG"
    w, h = struct.unpack(">II", blob[16:24])
    if (w, h) != (width, height):
        return f"PNG is {w}x{h}, expected {width}x{height}"
    return None


def check_glb(path: Path, sha256: str) -> str | None:
    blob = path.read_bytes()
    magic, version, length = struct.unpack("<4sII", blob[:12])
    if magic != b"glTF" or version != 2:
        return f"{path.name} is not a glTF 2 binary"
    if length != len(blob):
        return f"GLB header says {length} bytes, file has {len(blob)}"
    if hashlib.sha256(blob).hexdigest() != sha256:
        return "SHA-256 of the file differs from the one the server reported"
    return None


async def run(
    home: Path, mode: str, width: int, height: int, verbose: bool, program: Path | None = None
) -> list[Step]:
    kept = ("FORGE_BLENDER_PATH",)
    env = {k: v for k, v in os.environ.items() if k in kept or not k.startswith("FORGE_")}
    env["FORGE_HOME"] = str(home)
    env["FORGE_LOG_LEVEL"] = "INFO" if verbose else "WARNING"  # the server logs to stderr
    if mode != "auto":
        env["FORGE_BLENDER_MODE"] = mode
    if mode == "bpy":
        env["FORGE_BPY_PYTHON"] = sys.executable
    command = [str(program)] if program else [sys.executable, "-m", "forge_studio"]
    params = StdioServerParameters(command=command[0], args=[*command[1:], "serve"], env=env)

    async with Client(params) as client:
        smoke = Smoke(client)
        tools = (await client.list_tools()).tools
        smoke.steps.append(Step("list tools", len(tools) >= 52, f"{len(tools)} tools", 0.0))

        def blender_ok(data: dict[str, Any], _env: dict[str, Any]) -> str | None:
            return (
                None
                if data.get("found") and (data.get("worker") or {}).get("responsive")
                else f"Blender unusable: {data}"
            )

        await smoke.step("check Blender", "forge_check_blender", blender_ok)
        if not smoke.steps[-1].ok:  # nothing else can work without a live worker
            return smoke.steps

        await smoke.step(
            "create project", "forge_create_project", lambda d, e: None, name="Smoke Test"
        )
        await smoke.step(
            "create red cube", "forge_create_3d_object",
            lambda d, e: None if d["object"]["name"] == "RedCube" else "wrong object name",
            primitive="cube", name="RedCube", color="red",
        )  # fmt: skip
        await smoke.step(
            "create blue sphere", "forge_create_3d_object",
            lambda d, e: None if d["object"]["tris"] > 0 else "sphere has no triangles",
            primitive="uv_sphere", name="Ball", color="blue", location=[2, 0, 0.5],
        )  # fmt: skip
        await smoke.step(
            "inspect scene", "forge_inspect_scene",
            lambda d, e: None if {o["name"] for o in d["objects"]} == {"RedCube", "Ball"} else f"unexpected objects {d['objects']}",
        )  # fmt: skip

        def render_check(data: dict[str, Any], _env: dict[str, Any]) -> str | None:
            if not data["image"]["nonblank"]:
                return "the rendered image is blank"
            return check_png(Path(data["path"]), width, height)

        await smoke.step(
            "render preview", "forge_render_preview", render_check, width=width, height=height
        )

        def export_check(data: dict[str, Any], _env: dict[str, Any]) -> str | None:
            if not data["roundtrip"]["ok"]:
                return f"re-import verification failed: {data['roundtrip']}"
            main = data["files"][0]
            return check_glb(Path(main["path"]), main["sha256"])

        await smoke.step(
            "export GLB",
            "forge_export_asset",
            export_check,
            format="glb",
            name="red_cube_and_sphere",
        )
        await smoke.step(
            "list assets", "forge_list_assets",
            lambda d, e: None if [a["name"] for a in d["assets"]] == ["red_cube_and_sphere"] else f"assets: {d['assets']}",
        )  # fmt: skip
        await smoke.step(
            "save project", "forge_save_project",
            lambda d, e: None if Path(d["blend_file"]).is_file() else "blend file missing",
        )  # fmt: skip
        await smoke.step(
            "job history", "forge_list_jobs",
            lambda d, e: None if {"forge_render_preview", "forge_export_asset"} <= {j["tool"] for j in d["jobs"]} else "jobs missing",
        )  # fmt: skip
        await phase2_gate(smoke)
    return smoke.steps


async def phase2_gate(smoke: Smoke) -> None:
    """A modeled prop: boolean cutout, bevel, UVs, PBR material, QC verdict, verified export."""

    def need(condition: bool, problem: str) -> str | None:
        return None if condition else problem

    await smoke.step(
        "p2 create project", "forge_create_project", lambda d, e: None, name="Phase 2 Gate"
    )
    await smoke.step(
        "p2 create body", "forge_create_3d_object",
        lambda d, e: need(d["object"]["name"] == "Body", "wrong object name"),
        primitive="cube", name="Body", dimensions=[0.8, 0.5, 0.4],
    )  # fmt: skip
    await smoke.step(
        "p2 create cutter", "forge_create_3d_object", lambda d, e: None,
        primitive="cylinder", name="Hole", dimensions=[0.2, 0.2, 1.0],
    )  # fmt: skip
    await smoke.step(
        "p2 boolean cutout", "forge_boolean_operation",
        lambda d, e: need(d["watertight"] is True, f"cutout is not watertight: {d}"),
        target="Body", cutters=["Hole"], operation="difference",
    )  # fmt: skip
    await smoke.step(
        "p2 bevel edges", "forge_bevel_edges",
        lambda d, e: need(bool(d["objects"]), "no object came back"),
        objects=["Body"], width=0.01, segments=2,
    )  # fmt: skip
    await smoke.step(
        "p2 generate UVs", "forge_generate_uv",
        lambda d, e: need(
            all(r["metrics"]["islands"] >= 1 for r in d["reports"]), f"no UV islands: {d['reports']}"
        ),
        objects=["Body"], overwrite=True, texture_size=1024, margin_px=4,
    )  # fmt: skip
    await smoke.step(
        "p2 PBR material", "forge_create_pbr_material", lambda d, e: None,
        name="Painted", base_color="#CC3319", metallic=0.2, roughness=0.5,
    )  # fmt: skip
    await smoke.step(
        "p2 apply material", "forge_apply_material", lambda d, e: None,
        objects=["Body"], material="Painted",
    )  # fmt: skip

    verdict: dict[str, Any] = {}

    def qc_check(data: dict[str, Any], _env: dict[str, Any]) -> str | None:
        verdict.update(data)
        if not (data["stored"] and data["report_id"]):
            return "the verdict was not stored"
        if data["status"] not in ("PASS", "WARN"):
            return f"the finished prop fails QC: {[f['message'] for f in data['findings']]}"
        if data["rules_run"] < 30 or data["stats"]["triangles"] <= 12:
            return f"the report looks empty: {data['rules_run']} rules, {data['stats']}"
        return None

    await smoke.step(
        "p2 QC validate", "forge_validate_asset", qc_check,
        objects=["Body"], asset="Prop", asset_class="prop_medium", profile="generic",
    )  # fmt: skip

    def report_check(data: dict[str, Any], _env: dict[str, Any]) -> str | None:
        if data["report_id"] != verdict.get("report_id"):
            return "a different report came back"
        saved = [Path(f) for f in data["files"]]
        if len(saved) != 2 or not all(f.is_file() for f in saved):
            return f"report files missing: {data['files']}"
        document = json.loads(next(f for f in saved if f.suffix == ".json").read_text("utf-8"))
        if document["id"] != data["report_id"] or document["status"] != verdict["status"]:
            return "the saved JSON does not match the stored verdict"
        if "# QC report" not in next(f for f in saved if f.suffix == ".md").read_text("utf-8"):
            return "the saved Markdown is not a QC report"
        return None

    await smoke.step("p2 QC report", "forge_qc_report", report_check, asset="Prop")

    def export_check(data: dict[str, Any], _env: dict[str, Any]) -> str | None:
        if not data["roundtrip"]["ok"]:
            return f"re-import verification failed: {data['roundtrip']}"
        exports = data["asset"]["exports"]
        if not exports or exports[-1]["qc_report_id"] != verdict.get("report_id"):
            return f"the export does not record the QC report: {exports}"
        main = data["files"][0]
        return check_glb(Path(main["path"]), main["sha256"])

    await smoke.step(
        "p2 export GLB", "forge_export_asset", export_check,
        format="glb", name="Prop", objects=["Body"],
    )  # fmt: skip


def _leaves(group: BaseException) -> list[BaseException]:
    """MCP clients run in task groups; unwrap nested exception groups to the real errors."""
    if isinstance(group, BaseExceptionGroup):
        return [leaf for sub in group.exceptions for leaf in _leaves(sub)]
    return [group]


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--mode",
        choices=["auto", "binary", "bpy"],
        default="auto",
        help="Blender launcher to force",
    )
    parser.add_argument(
        "--home",
        type=Path,
        help="FORGE_HOME to use (default: a temporary directory, deleted afterwards)",
    )
    parser.add_argument("--program", type=Path, help="a built `forge` executable to test instead")
    parser.add_argument("--size", default="256x192", help="preview resolution, WIDTHxHEIGHT")
    parser.add_argument(
        "--verbose", action="store_true", help="show the server's INFO log on stderr"
    )
    parser.add_argument("--json", action="store_true", help="print a machine-readable report")
    args = parser.parse_args()
    width, height = (int(x) for x in args.size.lower().split("x"))

    temporary = args.home is None
    home = args.home or Path(tempfile.mkdtemp(prefix="forge-smoke-"))
    home.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    try:
        steps = asyncio.run(run(home, args.mode, width, height, args.verbose, args.program))
    except BaseExceptionGroup as group:
        for exc in _leaves(group):
            print(f"smoke test could not run: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"smoke test could not run: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    finally:
        if temporary:
            shutil.rmtree(home, ignore_errors=True)

    ok = all(s.ok for s in steps)
    if args.json:
        print(
            json.dumps(
                {
                    "ok": ok,
                    "seconds": round(time.monotonic() - started, 1),
                    "steps": [asdict(s) for s in steps],
                },
                indent=2,
            )
        )
    else:
        for s in steps:
            print(f"[{'PASS' if s.ok else 'FAIL'}] {s.name:<20} {s.seconds:5.1f}s  {s.detail}")
        print(
            f"\n{'SMOKE TEST PASSED' if ok else 'SMOKE TEST FAILED'} in {time.monotonic() - started:.1f}s"
        )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
