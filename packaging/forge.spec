# PyInstaller recipe. Run it through scripts/build_app.py, which sets FORGE_SHAPE:
#   folder  dist/ForgeStudio/ with forge and, on Windows, ForgeStudio.exe sharing one set of files
#   single  one portable `forge` file, which unpacks itself at every start
# No UPX: compressed executables are often taken for malware.
import os
import re
import sys
from importlib.metadata import PackageNotFoundError, files
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT / "src"))
from forge_studio import __version__

WINDOWS = sys.platform == "win32"
SINGLE = os.environ.get("FORGE_SHAPE") == "single"
ICON = str(ROOT / "packaging/windows/forge.ico") if WINDOWS else None


def licences() -> list[tuple[str, str]]:
    """The licence texts of the libraries that go into the program: each asks for that."""
    pinned = (ROOT / "packaging/requirements-windows.txt").read_text(encoding="utf-8")
    found = []
    for name in re.findall(r"^([A-Za-z0-9_.-]+)==", pinned, re.M):
        try:
            inside = files(name) or []
        except PackageNotFoundError:  # belongs to Windows, and this is another system
            continue
        found += [
            (str(file.locate()), f"licences/{name}")
            for file in inside
            if ".dist-info" in str(file) and re.search(r"licen[cs]e|copying|notice", file.name, re.I)
        ]
    return found


datas = [
    *licences(),
    *collect_data_files("forge_studio", excludes=["**/__pycache__/**"]),
    # With its Python scripts, which collect_data_files leaves out.
    (str(ROOT / "src/forge_studio/skillpack"), "forge_studio/skillpack"),
    # Runs inside Blender's own Python, so it has to stay readable source.
    (str(ROOT / "blender_runtime"), "blender_runtime"),
    (str(ROOT / "LICENSE"), "."),
    (str(ROOT / "THIRD_PARTY_NOTICES.md"), "."),
    *copy_metadata("keyring"),  # its password stores are found through entry points
    *copy_metadata("mcp"),
]
hidden = [
    *collect_submodules("forge_studio"),  # the tools are found by looking through the package
    "keyring.backends.Windows", "keyring.backends.macOS", "keyring.backends.SecretService",
    "anthropic", "openai",
]  # fmt: skip
if WINDOWS:
    hidden += ["webview.platforms.winforms", "webview.platforms.edgechromium", "clr"]
left_out = ["bpy", "tkinter", "pytest", "IPython", "matplotlib", "blender_runtime",
            "hypothesis", "mypy", "Cython", "setuptools"]


def version_file(name: str, description: str) -> str | None:
    """The details Windows shows under Properties."""
    if not WINDOWS:
        return None
    numbers = (*(int(n) for n in __version__.split(".")[:3]), 0)
    strings = {
        "CompanyName": "Mickael-UXI",
        "FileDescription": description,
        "FileVersion": __version__,
        "InternalName": name,
        "LegalCopyright": "Copyright (c) 2026 Mickael-UXI. All rights reserved.",
        "OriginalFilename": f"{name}.exe",
        "ProductName": "Forge Studio",
        "ProductVersion": __version__,
    }
    table = ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in strings.items())
    path = Path(workpath) / f"{name}.version.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"VSVersionInfo(ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3F, flags=0,"
        " OS=0x40004, fileType=1, subtype=0, date=(0, 0)), kids=["
        f"StringFileInfo([StringTable('040904B0', [{table}])]),"
        " VarFileInfo([VarStruct('Translation', [1033, 1200])])])",
        encoding="utf-8",
    )
    return str(path)


def analysed(script: str) -> Analysis:
    return Analysis(
        [str(ROOT / "packaging" / script)],
        pathex=[str(ROOT / "src")],
        datas=datas,
        hiddenimports=hidden,
        excludes=left_out,
        noarchive=False,
    )


cli = analysed("forge_cli.py")
cli_name = f"forge-{__version__}" if SINGLE else "forge"
common = {"debug": False, "strip": False, "upx": False, "icon": ICON}
if SINGLE:
    EXE(
        PYZ(cli.pure), cli.scripts, cli.binaries, cli.datas, name=cli_name, console=True,
        version=version_file("forge", "Forge Studio command line"), **common,
    )  # fmt: skip
else:
    programs = [
        EXE(
            PYZ(cli.pure), cli.scripts, exclude_binaries=True, name="forge", console=True,
            version=version_file("forge", "Forge Studio command line"), **common,
        )
    ]  # fmt: skip
    parts = [cli.binaries, cli.datas]
    if WINDOWS:
        app = analysed("forge_app.py")
        programs.append(
            EXE(
                PYZ(app.pure), app.scripts, exclude_binaries=True, name="ForgeStudio",
                console=False, version=version_file("ForgeStudio", "Forge Studio"), **common,
            )
        )  # fmt: skip
        parts += [app.binaries, app.datas]
    COLLECT(*programs, *parts, strip=False, upx=False, name="ForgeStudio")
