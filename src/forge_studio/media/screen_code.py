"""A laid out screen as code: a Roblox module and a web page."""

from __future__ import annotations

import base64
import html
import json
from pathlib import Path
from typing import Any

from forge_studio.media import draw, screen, uikit
from forge_studio.media.icons import ICONS, icon
from forge_studio.media.screen import DEVICES, EDGE, HEAD, Node
from forge_studio.media.uikit import Look

_CODE = Path(__file__).parent / "code"
# Roblox has none of our fonts; these are its own that look the most alike.
_ROBLOX_FONTS = {
    "LilitaOne": "FredokaOne", "Fredoka": "FredokaOne", "Bungee": "LuckiestGuy", "RussoOne": "Michroma",
    "Cinzel": "Merriweather", "PressStart2P": "Arcade", "Creepster": "Creepster", "Inter": "BuilderSansMedium",
}  # fmt: skip
# ruff: noqa: RUF001
# Signs that stand in until the icons are uploaded.
_SIGNS = {
    "close": "✕", "check": "✓", "plus": "+", "minus": "–", "arrow_left": "‹", "arrow_right": "›", "arrow_up": "▲",
    "arrow_down": "▼", "play": "▶", "pause": "❚❚", "menu": "☰", "settings": "⚙️", "home": "🏠", "heart": "❤️", "star": "⭐",
    "coin": "🪙", "gem": "💎", "lock": "🔒", "unlock": "🔓", "bag": "🎒", "cart": "🛒", "sword": "⚔️", "shield": "🛡️",
    "trophy": "🏆", "gift": "🎁", "clock": "🕒", "bolt": "⚡", "search": "🔍", "sound_on": "🔊", "sound_off": "🔇",
    "music": "🎵", "person": "👤", "friends": "👥", "map": "🗺️", "quest": "📜", "egg": "🥚", "paw": "🐾", "trash": "🗑️",
    "edit": "✏️", "info": "ℹ️", "warning": "⚠️", "sparkles": "✨", "skull": "💀", "potion": "🧪", "leaf": "🍃", "fire": "🔥",
    "chat": "💬", "crown": "👑", "bell": "🔔", "camera": "📷",
}  # fmt: skip


def _hex(color: str) -> str:
    return color.lstrip("#").upper()


def _lua(value: Any) -> str:
    """A value as Luau. Text from people never becomes code: it is quoted here and nowhere else."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float | int):
        return f"{round(value, 2):g}"
    if isinstance(value, list | tuple):
        return "{ " + ", ".join(map(_lua, value)) + " }"
    out = ['"']
    for char in str(value):
        if char in '"\\':
            out.append("\\" + char)
        elif ord(char) < 32 or ord(char) == 127:
            out.append(f"\\{ord(char):03d}")
        else:
            out.append(char)
    return "".join(out) + '"'


def _table(fields: dict[str, Any]) -> str:
    return "{ " + ", ".join(f"{k} = {_lua(v)}" for k, v in fields.items() if v is not None) + " }"


def _entry(node: Node, holder: Node, look: Look, path: list[Node]) -> dict[str, Any]:
    """What both kinds of code need to know about a part."""
    _, _, wide, high = node.rect
    back = screen.behind(path, look)
    out: dict[str, Any] = {
        "id": node.id,
        "kind": "text" if node.kind == "title" else node.kind,
        "inside": holder.id,
        "w": "fill"
        if node.width == "fill" or (holder.kind == "grid") or _stretched(node, holder, across=True)
        else wide,
        "h": "fill"
        if node.height == "fill"
        or (holder.kind == "grid")
        or _stretched(node, holder, across=False)
        else high,
    }
    if holder.kind == "stack":
        x, y = screen.anchor_of(node.place)
        out["place"] = [x, y, node.x, node.y]
    if node.kind in screen.HOLDERS:
        out["flow"] = {"window": "column", "card": "column"}.get(node.kind, node.kind)
        out["gap"], out["pad"] = node.gap, list(screen.pad_of(node, look))
        out["align"] = {None: "center" if node.kind == "row" else "start", "stretch": "start"}.get(
            node.align, node.align
        )
        out["justify"] = node.justify
        if node.kind == "grid":
            out["columns"], out["cell"] = (
                node.columns,
                node.children[0].rect[3] if node.children else 60,
            )
    if node.text:
        out["text"] = node.text
    if node.kind in ("text", "title", "button", "bar", "badge", "field", "tabs", "window"):
        out["font"] = "title" if node.kind in ("title", "button", "window") else "text"
        out["size"] = screen.text_size(node, look) if node.kind != "window" else (node.size or 24)
    color = node.color
    if node.kind in ("text", "title", "icon"):
        ink, strong = screen.ink_of(node, look, back)
        out["ink"], out["outlined"] = (
            _hex(draw.hex_of(ink)),
            (look.text_stroke and (strong or node.kind == "icon")) or None,
        )
        if node.kind != "icon":
            out["align"] = {"start": "start", "stretch": "start", None: "start"}.get(
                node.align, node.align
            )
        color = ""
    elif node.kind in ("button", "window", "badge", "tabs", "slot", "picture", "field", "bar"):
        plate = {"slot": uikit.shade_of(look, 0.24), "picture": uikit.shade_of(look, 0.2), "field": uikit.field_color(look), "bar": "#000000"}.get(
            node.kind, screen.color_in(look, node.color, "danger" if node.kind == "badge" else "primary"))  # fmt: skip
        ink = uikit.ink_on(look, plate) if node.kind != "bar" else (1.0, 1.0, 1.0)
        out["ink"], out["outlined"] = (
            _hex(draw.hex_of(ink)),
            (look.text_stroke and node.kind != "field") or None,
        )
        if node.kind == "field":
            out["ink"] = _hex(
                draw.hex_of(
                    draw.readable_on(draw.color_of(plate), draw.color_of(look.ink), (1, 1, 1))
                )
            )
        color = node.color or {
            "button": "primary",
            "window": "primary",
            "badge": "danger",
            "tabs": "primary",
            "bar": "good",
        }.get(node.kind, "")
    if node.kind == "button" and color in ("primary", "secondary", "good", "danger"):
        out["role"] = color
    if color and node.kind != "slot":
        out["color"] = _hex(screen.color_in(look, color, "primary"))
    if node.kind == "slot" and node.color:
        out["ink"] = _hex(screen.color_in(look, node.color, "ink"))
    if node.icon:
        size = screen.text_size(node, look)
        out["icon"] = node.icon
        out["iconSize"] = {
            "icon": min(wide, high),
            "slot": min(wide, high) * 0.56,
            "picture": min(wide, high) * 0.4,
        }.get(node.kind, size * 1.25)
    if node.kind in ("bar", "toggle", "check", "tabs"):
        out["value"] = node.value
    if node.state == "selected":
        out["selected"] = True
    if node.state == "disabled":
        out["disabled"] = True
    if node.scroll:
        out["scroll"] = True
    if node.items:
        out["items"] = list(node.items)
    if node.kind == "window" and node.text:
        out["cell"] = screen.head_width(node, look)
    return out


def _stretched(node: Node, holder: Node, *, across: bool) -> bool:
    if holder.align != "stretch" or holder.kind == "stack":
        return False
    along = holder.kind == "row"
    return isinstance(node.width if across else node.height, str) and across != along


def entries(root: Node, look: Look) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []

    def walk(node: Node, path: list[Node]) -> None:
        for child in node.children:
            out.append(_entry(child, node, look, [*path, node]))
            walk(child, [*path, node])
            if child.badge:
                mark = Node(
                    "badge", f"{child.id}_badge", child.badge, place="top_right", x=10, y=-8
                )
                mark.rect = (0, 0, screen.badge_width(child.badge, look), 24)
                made = _entry(mark, Node("stack", child.id), look, [*path, node])
                out.append({**made, "over": True})
        if node.corner:
            made = _entry(node.corner, Node("stack", f"{node.id}/corner"), look, [*path, node])
            out.append({**made, "place": [1, 0, 8, 4]})

    walk(root, [])
    return out


def roblox(
    root: Node, look: Look, device: str, name: str, slices: dict[str, dict[str, Any]], scale: float
) -> str:
    width, height, (left, top, right, low) = DEVICES[device]
    made = entries(root, look)
    icons = sorted({str(e["icon"]) for e in made if "icon" in e} | {"check"})
    lines = []
    for e in made:
        fields = {
            k: v for k, v in e.items() if k != "over" and not (k == "inside" and v == "screen")
        }
        lines.append(f"\t{_table(fields)},")
    cuts = []
    for part in (
        "window",
        "header",
        "card",
        "slot",
        "slot_selected",
        *(f"button_{r}_normal" for r in ("primary", "secondary", "good", "danger")),
    ):
        fact = slices[part]
        cut = fact["slice"]
        cuts.append(
            f"\t{part} = {_lua([cut['left'], cut['top'], cut['right'], cut['bottom'], *fact['size']])},"
        )
    values = {
        "TITLE": _plain(name), "NAME": _plain(name), "WIDTH": width - left - right, "HEIGHT": height - top - low,
        "EDGE": f"{EDGE:g}", "HEAD": f"{HEAD:g}", "CORNER": f"{look.radius:g}", "LINE": f"{look.border:g}", "LIP": f"{look.lip:g}",
        "GLOSS": f"{look.gloss:g}", "OUTLINE": _hex(look.outline), "PANEL": _hex(look.panel),
        "CARD": _hex(uikit.shade_of(look, 0.10)), "SLOT": _hex(uikit.shade_of(look, 0.24)), "TRACK": _hex(uikit.track_color(look)),
        "FIELD": _hex(uikit.field_color(look)), "HINT": _hex(draw.hex_of(uikit.hint_ink(look))), "ACCENT": _hex(look.accent), "GOOD": _hex(look.good),
        "TITLE_FONT": f"Font.fromEnum(Enum.Font.{_ROBLOX_FONTS[look.font]})", "TEXT_FONT": f"Font.fromEnum(Enum.Font.{_ROBLOX_FONTS[look.text_font]})",
        "SLICES": "\n".join(cuts), "PICTURE_SCALE": f"{scale:g}", "ICONS": "\n".join(f'\t{i} = "",' for i in icons),
        "SIGNS": "\n".join(f"\t{i} = {_lua(_SIGNS[i])}," for i in icons), "PARTS": "\n".join(lines),
    }  # fmt: skip
    return _filled((_CODE / "roblox_screen.luau").read_text(encoding="utf-8"), values)


def _plain(name: str) -> str:
    """A name that can stand in a comment and in a string."""
    return "".join(c for c in name if c.isalnum() or c in " _-") or "Screen"


def _filled(text: str, values: dict[str, Any]) -> str:
    """Fill the marks in one pass, so that a text that looks like a mark stays a text."""
    out = []
    for i, piece in enumerate(text.split("{{")):
        if i:
            key, rest = piece.split("}}", 1)
            out.append(str(values[key]) + rest)
        else:
            out.append(piece)
    return "".join(out)


# --- the web -------------------------------------------------------------------------------------


TICK = '<i class="i i-check" style="--s:24px"></i>'


def _style(**rules: str | None) -> str:
    return ";".join(f"{k.replace('_', '-')}:{v}" for k, v in rules.items() if v)


def web(root: Node, look: Look, device: str, name: str) -> tuple[str, list[str]]:
    """One page, and the font files that belong next to it."""
    made = entries(root, look)
    inside: dict[str, list[dict[str, Any]]] = {}
    for e in made:
        inside.setdefault(e["inside"], []).append(e)
    flows = {e["id"]: e.get("flow", "stack") for e in made} | {"screen": "stack"}
    names = sorted({str(e["icon"]) for e in made if "icon" in e} | {"check"})
    icons = "\n".join(f".i-{n}{{--i:url(data:image/png;base64,{_mask(n)})}}" for n in names)

    def size(e: dict[str, Any], flow: str) -> dict[str, str | None]:
        wide, high = e["w"], e["h"]
        out: dict[str, str | None] = {
            "width": None if wide == "fill" else f"{wide:g}px",
            "height": None if high == "fill" else f"{high:g}px",
        }
        if flow == "stack":
            x, y, dx, dy = e["place"]
            out["left"], out["top"] = (
                f"calc({x * 100:g}% + {dx:g}px)",
                f"calc({y * 100:g}% + {dy:g}px)",
            )
            out["transform"] = f"translate({-x * 100:g}%,{-y * 100:g}%)"
            out["width"], out["height"] = out["width"] or "100%", out["height"] or "100%"
        elif flow == "row":
            out["flex"] = (
                "1 1 0" if wide == "fill" else "0 1 auto" if e["kind"] == "text" else "0 0 auto"
            )
            out["align-self"] = "stretch" if high == "fill" else None
        elif flow == "column":
            out["flex"] = "1 1 0" if high == "fill" else "0 0 auto"
            out["align-self"] = "stretch" if wide == "fill" else None
        if e["kind"] == "text" and wide != "fill":
            out["width"] = f"{wide + 3:g}px"  # browsers measure letters a little differently
        if e["kind"] == "text" and high != "fill":
            out["min-height"], out["height"] = out["height"], None
        return out

    def part(e: dict[str, Any], flow: str) -> str:
        kind, rules = e["kind"], size(e, flow)
        children = "".join(
            part(c, e.get("flow", "stack")) for c in inside.get(e["id"], ()) if not c.get("over")
        )
        marks = "".join(part(c, "stack") for c in inside.get(e["id"], ()) if c.get("over"))
        words, spoken = html.escape(e.get("text", "")), html.escape(e["id"].replace("_", " "))
        classes = [kind, *(k for k in ("selected", "outlined") if e.get(k))]
        rules["color"] = f"#{e['ink']}" if "ink" in e else None
        rules["font-size"] = f"{e['size']:g}px" if "size" in e else None
        rules["--c"] = f"#{e['color']}" if "color" in e else None
        if e.get("font") == "title":
            classes.append("titled")
        if kind == "text":
            rules["text-align"] = {"center": "center", "end": "right"}.get(e["align"])
            if e["h"] != "fill" and e["h"] < e["size"] * 2:  # it was measured as one line
                rules["white-space"] = "pre"
        sign = (
            f'<i class="i i-{e["icon"]}" style="--s:{e["iconSize"]:g}px"></i>'
            if "icon" in e
            else ""
        )
        tag, more, inner = "div", f' id="{html.escape(e["id"])}"', words
        if "flow" in e:
            pad = " ".join(f"{e['pad'][i]:g}px" for i in (1, 2, 3, 0))
            how = {
                "start": "flex-start",
                "end": "flex-end",
                "center": "center",
                "between": "space-between",
            }
            if e["flow"] == "grid":
                rules |= {
                    "display": "grid",
                    "grid-template-columns": f"repeat({e['columns']},1fr)",
                    "gap": f"{e['gap']:g}px",
                    "padding": pad,
                }
            elif e["flow"] != "stack":
                rules |= {"display": "flex", "flex-direction": e["flow"], "gap": f"{e['gap']:g}px", "padding": pad,
                          "align-items": how[e["align"]], "justify-content": how[e["justify"]]}  # fmt: skip
            if e.get("scroll"):
                classes.append("scroll")
            head = (
                f'<div class="head titled{" outlined" if e.get("outlined") else ""}" style="width:{e["cell"]:g}px">{words}</div>'
                if kind == "window" and words
                else ""
            )
            corner = "".join(part(c, "stack") for c in inside.get(f"{e['id']}/corner", ()))
            inner = head + children + corner
        elif kind == "button":
            tag, inner = "button", f"{sign}{words}"
            label = "" if words else f' aria-label="{spoken}"'
            more += ' type="button"' + label + (" disabled" if e.get("disabled") else "")
        elif kind == "slot":
            tag, inner = "button", f"{sign}<b>{words}</b>"
            more += ' type="button"' + ("" if words else f' aria-label="{spoken}"')
        elif kind in ("icon", "picture"):
            inner = sign
        elif kind == "bar":
            inner = f'<span class="fill" style="width:{max(0, min(1, e["value"])) * 100:g}%"></span><b>{words}</b>'
            more += f' role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="{e["value"] * 100:.0f}"'
        elif kind in ("toggle", "check"):
            tag, on = "button", "true" if e["value"] >= 0.5 else "false"
            more += f' type="button" role="switch" aria-checked="{on}" aria-label="{spoken}"'
            inner = f"<span>{TICK if kind == 'check' else ''}</span>"
        elif kind == "field":
            tag, more, inner = "input", more + f' placeholder="{words}" aria-label="{words}"', ""
        elif kind == "tabs":
            more += ' role="tablist"'
            inner = "".join(
                f'<button type="button" role="tab" aria-selected="{"true" if i == int(e["value"]) else "false"}">{html.escape(t)}</button>'
                for i, t in enumerate(e["items"])
            )
        if marks:
            classes.append("holds")
        if flow == "stack":
            classes.append("at")
        style = html.escape(_style(**rules), quote=True)
        if tag == "input":
            return f'<input{more} class="{" ".join(classes)}" style="{style}">'
        return f'<{tag}{more} class="{" ".join(classes)}" style="{style}">{inner}{marks}</{tag}>'

    body = "".join(part(e, flows["screen"]) for e in inside.get("screen", ()))
    page = draw.color_of(look.page)
    fonts: list[str] = sorted({look.font, look.text_font})
    faces = "\n".join(
        f'@font-face{{font-family:"{f}";src:local("{f}"),url("{f}.ttf");font-weight:300 900}}'
        for f in fonts
    )
    values = {
        "TITLE": html.escape(_plain(name)), "FACES": faces, "ICONS": icons, "BODY": body, "EDGE": f"{EDGE:g}",
        "TITLE_FONT": look.font, "TEXT_FONT": look.text_font, "PAGE_TOP": draw.hex_of(draw.lighter(page, 0.12)),
        "PAGE_LOW": draw.hex_of(draw.lighter(page, -0.16)), "PANEL": look.panel, "INK": look.ink, "OUTLINE": look.outline,
        "ACCENT": look.accent, "GOOD": look.good, "CARD": uikit.shade_of(look, 0.10), "SLOT": uikit.shade_of(look, 0.24),
        "TRACK": uikit.track_color(look), "FIELD": uikit.field_color(look), "HINT": draw.hex_of(uikit.hint_ink(look)),
        "RADIUS": f"{look.radius:g}", "LINE": f"{look.border:g}", "LIP": f"{look.lip:g}", "GLOSS": f"{look.gloss * 100:g}",
        "TABINK": draw.hex_of(uikit.ink_on(look, uikit.shade_of(look, 0.30))), "PRIMARY": look.primary, "WEIGHT": {"Inter": 650, "Cinzel": 800, "Fredoka": 600}.get(look.text_font, 400),
        "PIXEL": "-webkit-font-smoothing:none" if look.pixel else "",
    }  # fmt: skip
    return _filled((_CODE / "web_screen.html").read_text(encoding="utf-8"), values), fonts


def _mask(name: str) -> str:
    return base64.b64encode(draw.png(draw.tinted(icon(name, 96), (1, 1, 1)))).decode()


def kit_facts(look: Look, scale: float, parts: list[uikit.Part]) -> bytes:
    return json.dumps(uikit.in_words(look, scale, parts), indent=1).encode()


assert _SIGNS.keys() == ICONS.keys(), "every icon needs a sign"
