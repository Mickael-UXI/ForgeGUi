# Making a release

A release is always prepared as a draft. Only a person publishes it, on GitHub.

1. Set `__version__` in `src/forge_studio/__init__.py` and move the changelog's entries under `## [X.Y.Z] - date`.
   `python scripts/release_notes.py` shows the notes, or says what is missing.
2. Push to `main` and wait until `ci` and `windows` are green.
3. On GitHub: **Actions**, **release**, **Run workflow**. (Pushing a tag `vX.Y.Z` does the same.) It builds everything again,
   tries every Windows file, and creates the draft with checksums, a list of contents (SBOM) and build attestations.
4. Open the draft under **Releases**, download the installer, try it, and choose **Publish release**. This creates the tag.

An existing draft or release is never changed. To build a draft again, delete it yourself first.

## What the Windows build does

`scripts/build_app.py` runs PyInstaller with `packaging/forge.spec`; `packaging/windows/installer.iss` is the Inno Setup recipe.
Dependencies are pinned with hashes in `packaging/requirements-windows.txt`. Executables are not compressed with UPX, because
antivirus programs often distrust that. Blender is not included: it is large and has its own licence. The app fetches it.

`packaging/windows/art.py` draws the installer's pictures during the build, so the repository holds none. An unattended
installation uses no page: `ForgeStudio-Setup-X.Y.Z.exe /VERYSILENT /TASKS=desktopicon,addtopath`.

`.github/workflows/windows.yml` then tries the results on a Windows machine, with no Python on the path:

- each `forge`: version, number of tools, valid schemas, `doctor`, an MCP conversation over stdio, the app's page and every
  script it loads, and a search for private keys inside the files;
- the installer: no administrator rights, Start menu, PATH, and nothing left after uninstalling;
- the installed program with a real Blender 4.5: the whole scenario of `scripts/smoke_test.py`;
- the app's window: opens, has WebView2 inside, and ends the program when it is closed.

On your own computer:

```bash
pip install -e ".[studio]" pyinstaller jsonschema
python scripts/build_app.py folder
python scripts/smoke_exe.py dist/folder/ForgeStudio/forge
```

## Signing

The files are not signed yet. A certificate costs money and belongs to a person or a company, so the project's owner has to
get one. Until then the release notes say so and explain how to check a file, and Windows shows a warning at the first start.

Ways to get one:

- **[SignPath Foundation](https://signpath.org/)** signs open-source projects free of charge. The project applies, and its
  conditions have to be read there; the signature then names the foundation.
- **A paid certificate** from a certificate authority, or a cloud signing service. Prices and who may buy differ: look at the
  seller's page before you decide.

Whoever has one adds a signing step to `.github/workflows/windows.yml` in two places: after `build` for `ForgeStudio.exe` and
`forge.exe`, and after the installer is made. Keys belong in GitHub's encrypted secrets or in the signing service, never in
the repository. A signature removes the "unknown publisher"; Windows may still warn until the file has a reputation.
