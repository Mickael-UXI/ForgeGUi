# ADR 0010: closed source

- Status: accepted (2026-12-24, decided by the owner). Replaces decision 4 of [ADR 0001](0001-blender-backend-sdk-and-license.md)

## Decision

Forge Studio is no longer open source. The source code is private, the app stays free to use, and its terms are in
[`LICENSE`](../../LICENSE).

## What stays under the MIT licence, and why

`blender_runtime/` and the scripts of skills that import `bpy`. The Blender Foundation says that published scripts which use
Blender's Python API have to be under a licence compatible with the GPL ([licence page](https://www.blender.org/about/license/)).
They are also shipped as readable text, because Blender's own Python runs them. The rest of the app never imports `bpy`: it starts
Blender as a program of its own and sends it JSON over a local connection (ADR 0001, ADR 0002). A test watches over both.

This is the maintainers' reading of the licence and not legal advice.

## What follows

- **Downloads.** Nobody can download from a private repository, and the app could not ask it for newer versions. The finished files
  belong into a public repository without source code, `Mickael-UXI/ForgeStudio`. Its page is kept in `packaging/public/`.
- **No Python package.** A wheel and a source archive hold the source. Releases have neither, and the package is marked so that PyPI
  refuses it.
- **No build attestations.** GitHub offers them for private repositories only to enterprises. `SHA256SUMS.txt` stays.
- **No free signature.** SignPath Foundation signs only open-source projects ([terms](https://signpath.org/terms.html)).
- **Tests on GitHub cost minutes.** A push runs Linux, Windows and one Blender; everything else runs on request.
- **What was published stays free.** Copies made while the repository was public keep the MIT licence. It does not cover newer work.
- **A program can always be looked into.** The Python code is shipped compiled and the web page as plain JavaScript. That keeps honest
  people out and no one else, so nothing secret may be in the app, as before.
