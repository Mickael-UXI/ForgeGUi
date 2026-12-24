"""Check a built executable the way a user's computer meets it: ``smoke_exe.py PATH_TO_FORGE``.

The program gets an almost empty environment (no Python, no virtual environment, an empty home), so
anything that was forgotten in the build shows up here. Every line of the output is something that
was really run. Exit code 0 means that all checks passed.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from http.cookiejar import CookieJar
from pathlib import Path
from typing import Any

import jsonschema

from forge_studio import __version__
from forge_studio.clients.handshake import handshake

KEPT = ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "TEMP", "TMP", "USERPROFILE", "HOME",
        "LOCALAPPDATA", "APPDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMDATA", "USERNAME",
        "FORGE_BLENDER_PATH")  # fmt: skip
SYSTEM_PATH = r"C:\Windows\System32;C:\Windows" if sys.platform == "win32" else "/usr/bin:/bin"
FEWEST_TOOLS = 87
SKILLS = Path(__file__).parents[1] / "src/forge_studio/skillpack"
# The source code is private. Blender and the skills need theirs as text; the rest is compiled.
OPEN = ("blender_runtime", "skillpack")
PRIVATE = [
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----\s+[A-Za-z0-9+/]{40}"),
    re.compile(rb"sk-ant-api\d\d-[A-Za-z0-9_-]{20}"),
    re.compile(rb"gh[pousr]_[A-Za-z0-9]{36}"),
]


class Checks:
    def __init__(self, program: Path, home: Path) -> None:
        self.program = program
        self.env = {k: v for k, v in os.environ.items() if k.upper() in KEPT}
        self.env |= {"PATH": SYSTEM_PATH, "FORGE_HOME": str(home)}
        self.failed = 0

    def check(self, name: str, passed: bool, detail: object = "") -> None:
        self.failed += not passed
        print(f"{'ok  ' if passed else 'FAIL'} {name}  {detail}", flush=True)

    def run(self, *args: str) -> tuple[int, str, float]:
        started = time.monotonic()
        done = subprocess.run(
            [str(self.program), *args], env=self.env, capture_output=True, timeout=120, check=False
        )
        out = done.stdout.decode("utf-8", "replace")
        if done.returncode:
            print(out[-1500:], done.stderr.decode("utf-8", "replace")[-1500:], sep="\n")
        return done.returncode, out, time.monotonic() - started

    def data(self, *args: str) -> tuple[Any, float]:
        _, out, seconds = self.run(*args, "--json")
        return json.loads(out)["data"], seconds

    def command_line(self) -> None:
        code, out, seconds = self.run("--version")
        self.check("version", code == 0 and out.strip() == f"forge {__version__}",
                   f"{out.strip()} in {seconds:.1f} s")  # fmt: skip
        tools, seconds = self.data("tools", "list")
        self.check("tools", tools["count"] >= FEWEST_TOOLS, f"{tools['count']} in {seconds:.1f} s")
        schemas, _ = self.data("schema", "export", "--format", "jsonschema")
        bad = 0
        for schema in _schemas(schemas):
            try:
                jsonschema.Draft202012Validator.check_schema(schema)
            except jsonschema.SchemaError:
                bad += 1
        self.check("schemas", bad == 0, f"{bad} not valid")
        doctor, _ = self.data("doctor")
        states = {c["name"]: c["status"] for c in doctor["checks"]}
        broken = [n for n, s in states.items() if s == "fail" and "blender" not in n]
        self.check("doctor", not broken, states)

    def protocol(self) -> None:
        entry = {"command": str(self.program), "args": ["serve"], "env": self.env}
        result = asyncio.run(handshake(entry, 90))
        self.check("MCP over stdio", result.ok and result.tools > 0,
                   result.error or f"{result.server}, {result.tools} tools, {result.elapsed_ms} ms")  # fmt: skip

    def studio(self) -> None:
        """The app's page and everything it loads, over its real access control."""
        process = subprocess.Popen(
            [str(self.program), "studio", "--no-open"], env=self.env, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
        )  # fmt: skip
        try:
            address, said = "", ""
            assert process.stdout is not None
            for line in process.stdout:
                said += line
                if found := re.search(r"http://127\.0\.0\.1:\d+\S*", line):
                    address = found[0]
                    break
            self.check("Studio starts", bool(address), "" if address else said[-1500:])
            if address:
                self._page(address)
        finally:
            process.kill()
            process.wait(30)

    def _page(self, address: str) -> None:
        root = re.match(r"http://[^/]+", address)[0]  # type: ignore[index]
        try:
            urllib.request.urlopen(f"{root}/", timeout=10)
            refused = False
        except urllib.error.HTTPError as exc:
            refused = exc.code in (401, 403)
        self.check("Studio refuses strangers", refused)
        browser = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
        page = browser.open(address, timeout=30).read().decode()
        wanted = set(re.findall(r'(?:src|href)="(/?[\w./-]+\.(?:js|css|svg))"', page))
        seen: set[str] = set()
        while wanted - seen:
            path = min(wanted - seen)
            seen.add(path)
            text = browser.open(f"{root}/{path.lstrip('/')}", timeout=30).read().decode()
            if path.endswith(".js"):
                folder = path.rpartition("/")[0]
                for name in re.findall(r'(?:from|import)\s*"(\.[^"]+)"', text):
                    wanted.add(os.path.normpath(f"{folder}/{name}").replace("\\", "/"))
        self.check("Studio's page and scripts", len(seen) >= 10, f"{len(seen)} files")

    def contents(self, folder: Path) -> None:
        found = [p for p in _files(folder) if any(r.search(p.read_bytes()) for r in PRIVATE)]
        self.check("no keys inside", not found, found or "")
        source = [p for p in folder.rglob("*.py") if not set(OPEN) & set(p.parts)]
        self.check("no source code of ours", not source, source[:3] or "")
        for pack in folder.rglob("forge_studio/skillpack"):  # the single file hides its contents
            texts = {p.name for p in (pack.parents[1] / "licences").iterdir()}
            self.check("licences of the libraries", {"numpy", "mcp"} <= texts, len(texts))
            missing = _names(SKILLS) - _names(pack)
            self.check(
                "skills are whole", not missing, sorted(missing) or f"{len(_names(pack))} files"
            )


def _names(folder: Path) -> set[str]:
    return {
        p.relative_to(folder).as_posix()
        for p in folder.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }


def _schemas(value: Any) -> Iterator[dict[str, Any]]:
    """Every tool's input schema, wherever the export puts it."""
    if isinstance(value, dict):
        if "properties" in value and value.get("type") == "object":
            yield value
            return
        value = list(value.values())
    if isinstance(value, list):
        for item in value:
            yield from _schemas(item)


def _files(folder: Path) -> Iterator[Path]:
    return (p for p in ([folder] if folder.is_file() else folder.rglob("*")) if p.is_file())


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("program", type=Path)
    parser.add_argument("--contents", type=Path, help="also search this folder or file for keys")
    args = parser.parse_args()
    program = args.program.resolve()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        checks = Checks(program, Path(home) / "a folder with spaces")
        checks.command_line()
        checks.protocol()
        checks.studio()
        if args.contents:
            checks.contents(args.contents)
    print(f"{checks.failed} failed" if checks.failed else "All checks passed")
    return 1 if checks.failed else 0


if __name__ == "__main__":
    sys.exit(main())
