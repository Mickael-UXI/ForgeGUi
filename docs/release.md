# Making a release

A release is always prepared as a draft. Only a person publishes it, on GitHub.

This repository is private, so people get the files from a public one that holds no source code:
[Mickael-UXI/ForgeStudio](https://github.com/Mickael-UXI/ForgeStudio). The app asks there for newer versions.

1. Set `__version__` in `src/forge_studio/__init__.py` and move the changelog's entries under `## [X.Y.Z] - date`.
   `python scripts/release_notes.py` shows the notes, or says what is missing.
2. Push to `main`. Then **Actions**, **ci**, **Run workflow**: a push tests only a part, this tests everything. Wait until it and
   `windows` are green.
3. **Actions**, **release**, **Run workflow**. It builds the Windows files again, tries each one, and creates the draft with checksums
   and a list of contents (SBOM).
4. Open the draft under **Releases** of the public repository, download the installer, try it, and choose **Publish release**. This
   creates the tag there.

An existing draft or release is never changed. To build a draft again, delete it yourself first.

A release never gets a wheel or a source archive: both hold the source code. The "Source code" files that GitHub adds to every release
by itself hold what the public repository holds, which is its page.

## The public repository, once

1. Create `ForgeStudio` as a **public** repository and copy the page into it, from the folder of this repository:

   ```bash
   cp -r packaging/public/. LICENSE THIRD_PARTY_NOTICES.md ../ForgeStudio/
   ```

2. Give the release workflow a way in. On GitHub, in your own **Settings, Developer settings, Personal access tokens, Fine-grained
   tokens**: only the repository `ForgeStudio`, permission **Contents: Read and write**, with a date on which it ends.
3. In this repository, **Settings, Secrets and variables, Actions, Secrets**: save it as `DOWNLOADS_TOKEN`. Never write it into a file
   or a message.

Without the secret the draft is made in this repository, where only its owner sees it. Then move the files by hand: download them from
the draft here and add them to a new release there.

## What the tests on GitHub cost

For private repositories GitHub counts the time of every job against a monthly allowance, by system: a minute of macOS costs about ten
times as much as one of Linux, and Windows a little less than twice as much
([prices](https://docs.github.com/en/billing/reference/actions-runner-pricing)). Measured on 2026-12-24, one push took about 107 minutes
of Linux, 32 of Windows and 45 or more of macOS. It now takes about 28 of Linux and 15 of Windows. When the allowance is used up, the
tests stop until the next month; the tests on your own computer are the same ones.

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

- **Not** the free signature of [SignPath Foundation](https://signpath.org/terms.html): it is for open-source projects only.
- **A paid certificate** from a certificate authority, or a cloud signing service. Prices and who may buy differ: look at the
  seller's page before you decide.

Whoever has one adds a signing step to `.github/workflows/windows.yml` in two places: after `build` for `ForgeStudio.exe` and
`forge.exe`, and after the installer is made. Keys belong in GitHub's encrypted secrets or in the signing service, never in
the repository. A signature removes the "unknown publisher"; Windows may still warn until the file has a reputation.
