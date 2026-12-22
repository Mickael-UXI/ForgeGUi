"""Interface kits and screens, from a request to the files."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from forge_studio.errors import ValidationFailed
from forge_studio.media import draw, screen, screen_code, screens, uikit
from forge_studio.models.ui import CreateUiKitInput, CreateUiScreenInput, UiFinding, UiPart

SCALE = 2
Finder = Callable[[str], draw.Pixels]


def kit(params: CreateUiKitInput) -> tuple[bytes, dict[str, Any], dict[str, bytes]]:
    look = uikit.look_of(params.style, {str(k): v for k, v in params.colors.items()})
    parts = uikit.parts(look, params.scale)
    overview = draw.png(uikit.specimen(look, params.title))
    files = {f"{p.name}.png": draw.png(p.pixels) for p in parts}
    files["kit.json"] = screen_code.kit_facts(look, params.scale, parts)
    files |= _fonts([look.font, look.text_font])
    info = {
        **params.model_dump(mode="json", exclude={"name"}),
        "parts": len(parts), "contrast": uikit.readability(look),
    }  # fmt: skip
    return overview, info, files


def _fonts(names: list[str]) -> dict[str, bytes]:
    """Each font with its licence, which has to go wherever the font goes."""
    out = {}
    for name in names:
        out[f"{name}.ttf"] = (draw.FONTS / f"{name}.ttf").read_bytes()
        out[f"{name}-OFL.txt"] = (draw.FONTS / f"{name}-OFL.txt").read_bytes()
    return out


def parts_of(params: CreateUiScreenInput) -> list[UiPart]:
    """The parts of the template with the changes in place."""
    if params.template is None:
        return list(params.parts)
    width, height, _ = screen.DEVICES[params.device]
    base = screens.template(
        params.template, portuguese=params.language == "pt", wide=width > height
    )
    # The sizes in the templates suit a font of usual width. These two are wider.
    wider = {"PressStart2P": 0.66, "Cinzel": 0.9}.get(uikit.LOOKS[params.style].font, 1.0)
    parts = [
        UiPart(**{**part, "size": round(part["size"] * wider)})
        if "size" in part and part["kind"] != "icon"
        else UiPart(**part)
        for part in base
    ]
    known = {part.id for part in parts}
    unknown = sorted((set(params.remove) | set(params.texts)) - known)
    if unknown:
        raise ValidationFailed(
            f"The template '{params.template}' has no part called {', '.join(unknown)}.",
            hint=f"It has: {', '.join(part.id for part in parts)}.",
        )
    gone = set(params.remove)
    for part in parts:  # what holds something comes before it
        if part.inside in gone:
            gone.add(part.id)
    changed = {part.id: part for part in params.parts}
    out = [changed.pop(part.id, part) for part in parts if part.id not in gone]
    out += changed.values()
    return [
        part.model_copy(update={"text": params.texts[part.id]}) if part.id in params.texts else part
        for part in out
    ]


def tree(
    params: CreateUiScreenInput, picture: Finder
) -> tuple[screen.Node, uikit.Look, list[UiPart]]:
    look = uikit.look_of(params.style, {str(k): v for k, v in params.colors.items()})
    parts = parts_of(params)
    nodes = []
    for part in parts:
        fields = part.model_dump(exclude={"inside", "picture", "items", "color"})
        node = screen.Node(**fields, color=part.color or "", items=tuple(part.items))
        if part.picture:
            node.picture = picture(part.picture)
        nodes.append(node)
    try:
        root = screen.tree_of(nodes, {part.id: part.inside for part in parts})
    except screen.BadScreen as exc:
        raise ValidationFailed(f"This does not make a screen: {exc}.") from exc
    screen.lay_out(root, look, params.device)
    return root, look, parts


@dataclass(frozen=True)
class Design:
    """A screen that is laid out and drawn, before any file is written."""

    root: screen.Node
    look: uikit.Look
    parts: list[UiPart]
    drawn: draw.Pixels
    found: list[screen.Finding]

    @property
    def findings(self) -> list[UiFinding]:
        return [UiFinding(level=f.level, part=f.part, rule=f.rule, says=f.says) for f in self.found]

    @property
    def places(self) -> list[dict[str, Any]]:
        return [
            {"id": n.id, "kind": n.kind, "rect": [round(v) for v in n.rect], **({"text": n.text} if n.text else {})}
            for n in self.root.all() if n is not self.root
        ]  # fmt: skip

    @property
    def written(self) -> list[dict[str, Any]]:
        """The parts as they are given to make this screen again."""
        return [part.model_dump(mode="json", exclude_defaults=True) for part in self.parts]


def designed(params: CreateUiScreenInput, picture: Finder) -> Design:
    root, look, parts = tree(params, picture)
    back = picture(params.backdrop) if params.backdrop else None
    drawn = screen.preview(root, look, params.device, SCALE, back)
    return Design(root, look, parts, drawn, screen.check(root, look, params.device))


def made(
    params: CreateUiScreenInput, picture: Finder
) -> tuple[Design, dict[str, Any], dict[str, bytes]]:
    """The screen, its recipe, and the files that belong to it."""
    it = designed(params, picture)
    facts = uikit.in_words(it.look, SCALE, [p for p in uikit.parts(it.look, SCALE) if p.slice])[
        "parts"
    ]
    page, fonts = screen_code.web(it.root, it.look, params.device, params.name)
    request = params.model_dump(
        mode="json", exclude={"name", "template", "remove", "texts", "parts"}
    )
    recipe = {"name": params.name, **request, "parts": it.written}
    files = {
        "screen.luau": screen_code.roblox(it.root, it.look, params.device, params.name, facts, SCALE).encode(),
        "screen.html": page.encode(),
        "screen.json": json.dumps(recipe, indent=1, ensure_ascii=False).encode(),
        **_fonts(fonts),
    }  # fmt: skip
    if it.found:
        files["checks.png"] = draw.png(screen.marked(it.drawn, it.root, it.found, SCALE))
    findings = [f.model_dump() for f in it.findings]
    info = {**request, "template": params.template, "parts": len(it.parts), "findings": findings}
    return it, info, files
