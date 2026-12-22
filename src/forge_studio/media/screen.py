"""A game screen as a tree of parts: where everything goes, how it looks, and whether it can be used.

Sizes are units of the device (what designers call points): 44 of them are about as wide as a
fingertip on every phone.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from forge_studio.media import draw, uikit
from forge_studio.media.draw import Color, Pixels
from forge_studio.media.icons import ICONS
from forge_studio.media.uikit import Look

# Width, height, and what notches and gesture bars take: left, top, right, bottom.
DEVICES: dict[str, tuple[int, int, tuple[int, int, int, int]]] = {
    "phone_landscape": (844, 390, (47, 0, 47, 21)),
    "phone_portrait": (390, 844, (0, 47, 0, 34)),
    "tablet": (1024, 768, (0, 24, 0, 20)),
    "desktop": (1280, 720, (0, 0, 0, 0)),
}
HOLDERS = ("stack", "row", "column", "grid", "window", "card")
TOUCHED = ("button", "slot", "toggle", "check", "field", "tabs")
KINDS = (*HOLDERS, "text", "title", "button", "icon", "slot", "bar", "toggle", "check", "field", "tabs", "badge", "line", "space", "picture")  # fmt: skip
PLACES = (
    "top_left", "top", "top_right", "left", "center", "right", "bottom_left", "bottom", "bottom_right",
)  # fmt: skip
# Icons that people know without a word next to them.
PLAIN_ICONS = frozenset(
    [
        "close",
        "check",
        "settings",
        "home",
        "search",
        "plus",
        "minus",
        "arrow_left",
        "arrow_right",
        "arrow_up",
        "arrow_down",
        "play",
        "pause",
        "menu",
        "bag",
        "cart",
        "map",
        "bell",
        "chat",
        "gift",
        "trash",
        "edit",
        "sound_on",
        "sound_off",
        "music",
        "camera",
        "info",
        "lock",
    ]
)
LEAST_TOUCH, LEAST_GAP, LEAST_TEXT = 44.0, 8.0, 12.0
HEAD = 56.0  # height of a window's header
CLOSER = (46.0, 50.0)  # size of the button that closes a window
_SUNK = 28.0  # how far the header sticks out of the window
EDGE = 14.0  # free space around the screen's content


class BadScreen(ValueError):
    """The parts do not make a screen."""


@dataclass
class Node:
    kind: str
    id: str
    text: str = ""
    icon: str | None = None
    color: str = ""  # a role of the look, or #RRGGBB
    width: float | str = "fit"
    height: float | str = "fit"
    padding: float | None = None
    gap: float = 10
    align: str | None = None
    justify: str = "start"
    columns: int = 4
    place: str = "center"
    x: float = 0
    y: float = 0
    size: float | None = None
    value: float = 0
    state: str = "normal"
    badge: str = ""
    opacity: float = 1.0
    scroll: bool = False
    items: tuple[str, ...] = ()
    close: bool = True  # a window gets a button that closes it
    children: list[Node] = field(default_factory=list)
    corner: Node | None = None  # that button: on the corner, not in the flow
    picture: Pixels | None = None
    # Filled in by the layout.
    rect: tuple[float, float, float, float] = (0, 0, 0, 0)

    def all(self) -> Iterator[Node]:
        yield self
        for child in (*self.children, *([self.corner] if self.corner else ())):
            yield from child.all()


def tree_of(parts: list[Node], inside: dict[str, str | None]) -> Node:
    """Parts in a list, each with the name of what it is in, as a tree under the screen."""
    root = Node("stack", "screen", padding=0)
    known: dict[str, Node] = {}
    for part in parts:
        if part.id in known or part.id == "screen":
            raise BadScreen(f"two parts are called '{part.id}'")
        known[part.id] = part
    for part in parts:
        if part.kind == "window" and part.close and "close" not in known:
            part.corner = known["close"] = Node(
                "button", "close", icon="close", color="danger", width=CLOSER[0], height=CLOSER[1]
            )
        holder = inside.get(part.id)
        if holder is None or holder == "screen":
            root.children.append(part)
            continue
        if holder not in known:
            raise BadScreen(f"'{part.id}' is inside '{holder}', and there is no part with that id")
        if known[holder].kind not in HOLDERS:
            raise BadScreen(f"'{part.id}' is inside '{holder}', which is a {known[holder].kind} and holds nothing. Use one of: {', '.join(HOLDERS)}")  # fmt: skip
        known[holder].children.append(part)
    if sum(1 for _ in root.all()) != len(known) + 1:
        raise BadScreen("some parts are inside of each other in a circle")
    return root


# --- how large things are ------------------------------------------------------------------------


def text_size(node: Node, look: Look) -> float:
    base = {"title": 26.0, "badge": 13.0, "bar": 14.0, "field": 16.0, "tabs": 16.0}.get(
        node.kind, 16.0
    )
    if node.kind == "button":
        base = 18.0
    size = node.size or base
    return size * (0.66 if _face(node, look) == "PressStart2P" and node.size is None else 1)


def _face(node: Node, look: Look) -> str:
    return look.font if node.kind in ("title", "button", "window") else look.text_font


def _words(node: Node, look: Look, text: str | None = None) -> tuple[float, float]:
    size = text_size(node, look)
    wide, high = draw.size_of(
        node.text if text is None else text, _face(node, look), round(size * 4)
    )
    return wide / 4, high / 4


def pad_of(node: Node, look: Look) -> tuple[float, float, float, float]:
    """Left, top, right, bottom."""
    if node.kind == "window":
        side = 18.0 if node.padding is None else node.padding
        return side + look.border, HEAD + side * 0.7, side + look.border, side + look.border
    side = (
        (10.0 + look.border if node.kind == "card" else 0.0)
        if node.padding is None
        else node.padding
    )
    return side, side, side, side


def _own_width(node: Node, look: Look) -> float:
    if not isinstance(node.width, str):
        return node.width
    kind, pad = node.kind, pad_of(node, look)
    if kind in ("text", "title"):
        return _words(node, look)[0] + 1
    if kind == "button":
        size = text_size(node, look)
        words = _words(node, look)[0] if node.text else 0
        mark = size * 1.25 if node.icon else 0
        return max(
            LEAST_TOUCH + 4,
            words + mark + (size * 0.4 if words and mark else 0) + 2 * (18 if node.text else 11),
        )
    if kind in ("icon", "picture"):
        return node.size or (28 if kind == "icon" else 96)
    if kind == "badge":
        return max(24.0, _words(node, look)[0] + 14)
    if kind == "tabs":
        return sum(max(72.0, _words(node, look, t)[0] + 32) for t in node.items) + 6 * max(
            0, len(node.items) - 1
        )
    fixed = {
        "slot": 68.0,
        "bar": 180.0,
        "toggle": 72.0,
        "check": 44.0,
        "field": 220.0,
        "line": 60.0,
        "space": 0.0,
    }
    if kind in fixed:
        return fixed[kind]
    wide = [_own_width(c, look) for c in node.children]
    if kind == "row":
        inner = sum(wide) + node.gap * max(0, len(wide) - 1)
    elif kind == "grid":
        inner = max(wide, default=0) * node.columns + node.gap * (node.columns - 1)
    else:
        inner = max(wide, default=0)
    if kind == "window":
        title = Node("window", "", node.text, size=24)
        inner = max(inner, _words(title, look)[0] + 150)
    return inner + pad[0] + pad[2]


def _own_height(node: Node, look: Look, width: float) -> float:
    if not isinstance(node.height, str):
        return node.height
    kind, pad = node.kind, pad_of(node, look)
    if kind in ("text", "title"):
        size = text_size(node, look)
        lines = (
            draw.wrapped(node.text, _face(node, look), round(size * 4), width * 4 + 2).count("\n")
            + 1
        )
        return lines * size * 1.25
    if kind in ("icon", "picture"):
        return node.size or width
    fixed = {
        "button": 50.0,
        "slot": width,
        "bar": 26.0,
        "toggle": 44.0,
        "check": 44.0,
        "field": 46.0,
        "tabs": 46.0,
        "badge": 24.0,
        "line": 2.0,
        "space": 0.0,
    }
    if kind in fixed:
        return fixed[kind]
    inner = max(0.0, width - pad[0] - pad[2])
    if kind == "row":
        high = max(
            (
                _own_height(c, look, w)
                for c, w in zip(node.children, _widths(node, look, inner), strict=True)
            ),
            default=0,
        )
    elif kind == "grid":
        cell = _cell(node, inner)
        rows = -(-len(node.children) // node.columns)
        tall = max((_own_height(c, look, cell) for c in node.children), default=0)
        high = rows * tall + node.gap * max(0, rows - 1)
    elif kind in ("column", "window", "card"):
        high = sum(
            _own_height(c, look, _across(node, c, look, inner)) for c in node.children
        ) + node.gap * max(0, len(node.children) - 1)
    else:
        high = max(
            (_own_height(c, look, _across(node, c, look, inner)) for c in node.children), default=0
        )
    return high + pad[1] + pad[3]


def _cell(node: Node, inner: float) -> float:
    return (inner - node.gap * (node.columns - 1)) / node.columns


def _across(node: Node, child: Node, look: Look, inner: float) -> float:
    """Width of a part in something that puts its parts below each other."""
    if child.width == "fill" or (isinstance(child.width, str) and node.align == "stretch"):
        return inner
    own = _own_width(child, look)
    return own if not isinstance(child.width, str) else min(own, inner)


def _shared(sizes: list[float | None], gap: float, room: float) -> list[float]:
    """Sizes along a row or column. None takes an equal part of what is left."""
    taken = sum(s for s in sizes if s is not None) + gap * max(0, len(sizes) - 1)
    free = sizes.count(None)
    each = max(0.0, room - taken) / free if free else 0.0
    return [each if s is None else s for s in sizes]


def _widths(node: Node, look: Look, inner: float) -> list[float]:
    sizes = [None if c.width == "fill" else _own_width(c, look) for c in node.children]
    out = _shared(sizes, node.gap, inner)
    # Text gives way, so that a long name wraps instead of pushing a button out.
    over = sum(out) + node.gap * max(0, len(out) - 1) - inner
    texts = [
        i for i, c in enumerate(node.children) if c.kind in ("text", "title") and c.width == "fit"
    ]
    if over > 0 and texts:
        for i in texts:
            out[i] = max(40.0, out[i] - over / len(texts))
    return out


def _along(node: Node, sizes: list[float], start: float, room: float) -> list[float]:
    """Where each part begins."""
    gap, free = node.gap, room - sum(sizes) - node.gap * max(0, len(sizes) - 1)
    at = start
    if free > 0:
        if node.justify == "between" and len(sizes) > 1:
            gap += free / (len(sizes) - 1)
        elif node.justify in ("center", "end"):
            at += free * (0.5 if node.justify == "center" else 1)
    out = []
    for size in sizes:
        out.append(at)
        at += size + gap
    return out


def _side(align: str, start: float, room: float, size: float) -> float:
    return start + {"start": 0.0, "stretch": 0.0, "center": 0.5, "end": 1.0}[align] * (room - size)


def _arrange(node: Node, look: Look, x: float, y: float, w: float, h: float) -> None:
    node.rect = (x, y, w, h)
    if node.corner:
        node.corner.rect = (x + w - CLOSER[0] + 8, y + 4, *CLOSER)
    if not node.children:
        return
    left, top, right, low = pad_of(node, look)
    x, y, w, h = x + left, y + top, w - left - right, h - top - low
    if node.kind == "row":
        align = node.align or "center"
        widths = _widths(node, look, w)
        for child, at, wide in zip(node.children, _along(node, widths, x, w), widths, strict=True):
            tall = (
                h
                if child.height == "fill" or (align == "stretch" and isinstance(child.height, str))
                else _own_height(child, look, wide)
            )
            _arrange(child, look, at, _side(align, y, h, tall), wide, tall)
    elif node.kind == "grid":
        cell = _cell(node, w)
        tall = max(_own_height(c, look, cell) for c in node.children)
        for i, child in enumerate(node.children):
            _arrange(
                child,
                look,
                x + i % node.columns * (cell + node.gap),
                y + i // node.columns * (tall + node.gap),
                cell,
                tall,
            )
    elif node.kind == "stack":
        for child in node.children:
            wide = w if child.width == "fill" else _own_width(child, look)
            tall = h if child.height == "fill" else _own_height(child, look, wide)
            across, down = anchor_of(child.place)
            _arrange(
                child,
                look,
                x + across * (w - wide) + child.x,
                y + down * (h - tall) + child.y,
                wide,
                tall,
            )
    else:
        align = node.align or "start"
        wides = [_across(node, c, look, w) for c in node.children]
        sizes = [
            None if c.height == "fill" else _own_height(c, look, wide)
            for c, wide in zip(node.children, wides, strict=True)
        ]
        talls = _shared(sizes, node.gap, h)
        for child, at, wide, tall in zip(
            node.children, _along(node, talls, y, h), wides, talls, strict=True
        ):
            _arrange(child, look, _side(align, x, w, wide), at, wide, tall)


def anchor_of(place: str) -> tuple[float, float]:
    index = PLACES.index(place)
    return index % 3 / 2, index // 3 / 2


def lay_out(root: Node, look: Look, device: str) -> None:
    width, height, (left, top, right, low) = DEVICES[device]
    root.padding = 0
    root.rect = (0, 0, width, height)
    x, y = left + EDGE, top + EDGE
    _arrange(root, look, x, y, width - x - right - EDGE, height - y - low - EDGE)


# --- drawing -------------------------------------------------------------------------------------

ROLES = ("primary", "secondary", "accent", "good", "danger", "panel", "ink")


def color_in(look: Look, color: str, default: str) -> str:
    value = color or default
    return str(getattr(look, value)) if value in ROLES else value


def behind(path: list[Node], look: Look) -> str | None:
    """The colour that a part is drawn on, if it is one of ours."""
    for holder in reversed(path):
        if holder.kind == "window" or (holder.kind == "card" and not holder.color):
            return uikit.shade_of(look, 0.10) if holder.kind == "card" else look.panel
        if holder.kind == "card":
            return color_in(look, holder.color, "panel")
    return None


def ink_of(node: Node, look: Look, back: str | None) -> tuple[Color, bool]:
    """Colour of a text, and whether it needs an outline because anything may be behind it."""
    if node.color:
        return draw.color_of(color_in(look, node.color, "ink")), back is None
    if back is None:
        return (1.0, 1.0, 1.0), True
    return draw.readable_on(draw.color_of(back), draw.color_of(look.ink), (1, 1, 1)), False


def preview(
    root: Node, look: Look, device: str, scale: float = 2.0, back: Pixels | None = None
) -> Pixels:
    width, height, _ = DEVICES[device]
    page = draw.color_of(look.page)
    out = draw.filled(
        round(width * scale),
        round(height * scale),
        draw.lighter(page, 0.12),
        draw.lighter(page, -0.16),
    )
    if back is not None:
        draw.over(out, covering(back, out.shape[1], out.shape[0]))
    _draw(out, root, look, scale, [])
    return out


def covering(pixels: Pixels, width: int, height: int) -> Pixels:
    """Resized and cut so that it fills the whole box."""
    high, wide = pixels.shape[:2]
    by = max(width / wide, height / high)
    made = draw.resized(pixels, round(wide * by + 0.499), round(high * by + 0.499))
    x, y = (made.shape[1] - width) // 2, (made.shape[0] - height) // 2
    return made[y : y + height, x : x + width]


def _head_size(node: Node, look: Look) -> float:
    return node.size or (24.0 if look.font != "PressStart2P" else 15.0)


def head_width(node: Node, look: Look) -> float:
    words = _words(Node("window", "", node.text, size=_head_size(node, look)), look)[0]
    return min(node.rect[2] - 104, max(node.rect[2] * 0.6, words + 60))


def badge_width(text: str, look: Look) -> float:
    return _own_width(Node("badge", "", text), look)


def _draw(out: Pixels, node: Node, look: Look, s: float, path: list[Node]) -> None:
    x, y, w, h = node.rect
    kind, back = node.kind, behind(path, look)
    size = text_size(node, look)

    def lay(pixels: Pixels, at: float = x, down: float = y) -> None:
        draw.over(out, pixels, round(at * s), round(down * s), node.opacity)

    if kind == "window":
        lay(uikit.plate(look, w, h - _SUNK, look.panel, scale=s, raised=False), x, y + _SUNK)
        if node.text:
            wide = head_width(node, look)
            color = color_in(look, node.color, "primary")
            plate = uikit.plate(look, wide, HEAD, color, scale=s)
            uikit.write(
                plate,
                look,
                node.text,
                wide / 2,
                (HEAD - look.lip) / 2,
                _head_size(node, look),
                uikit.ink_on(look, color),
                scale=s,
                align="center",
                title=True,
                strong=True,
                middle=True,
            )
            lay(plate, x + (w - wide) / 2)
    elif kind == "card":
        chosen = node.state == "selected"
        color = color_in(look, node.color, "") if node.color else uikit.shade_of(look, 0.10)
        lay(
            uikit.plate(
                look,
                w,
                h,
                color,
                scale=s,
                raised=False,
                radius=look.radius * 0.75,
                border=max(1, look.border * (1.4 if chosen else 0.6)),
                rim_color=look.accent if chosen else None,
            )
        )
    elif kind in ("text", "title"):
        ink, strong = ink_of(node, look, back)
        text = draw.wrapped(node.text, _face(node, look), round(size * 4), w * 4 + 2)
        align = {
            "start": "left",
            "stretch": "left",
            None: "left",
            "center": "center",
            "end": "right",
        }[node.align]
        at = {"left": x, "center": x + w / 2, "right": x + w}[align]
        uikit.write(
            out,
            look,
            text,
            at * s / s,
            y + h / 2,
            size,
            ink,
            scale=s,
            align=align,
            title=kind == "title",
            strong=strong,
            middle=True,
        )
    elif kind == "button":
        lay(
            uikit.button(
                look,
                w,
                h,
                node.text,
                color=color_in(look, node.color, "primary"),
                state=node.state if node.state != "selected" else "pressed",
                symbol=node.icon,
                scale=s,
                size=size,
            )
        )
    elif kind == "icon":
        ink, strong = ink_of(node, look, back)
        uikit.put_icon(
            out,
            look,
            node.icon or "star",
            x,
            y,
            min(w, h),
            ink,
            scale=s,
            strong=strong or look.text_stroke,
        )
    elif kind == "slot":
        chosen = node.state == "selected"
        base = uikit.shade_of(look, 0.14 if chosen else 0.24)
        cell = uikit.plate(
            look,
            w,
            h,
            base,
            scale=s,
            raised=False,
            sunken=True,
            radius=look.radius * 0.7,
            rim_color=look.accent if chosen else None,
            border=look.border * (1.4 if chosen else 1),
        )
        lay(cell)
        inner = min(w, h) * 0.56
        if node.picture is not None:
            lay(_fitted(node.picture, w * 0.8 * s, h * 0.8 * s), x + w * 0.1, y + h * 0.1)
        elif node.icon:
            ink = (
                draw.color_of(color_in(look, node.color, ""))
                if node.color
                else uikit.ink_on(look, base)
            )
            uikit.put_icon(
                out,
                look,
                node.icon,
                x + (w - inner) / 2,
                y + (h - inner) / 2,
                inner,
                ink,
                scale=s,
                strong=True,
            )
        if node.text:
            uikit.write(
                out,
                look,
                node.text,
                x + w - 7,
                y + h - 12,
                min(13, size),
                (1, 1, 1),
                scale=s,
                align="right",
                strong=True,
                middle=True,
            )
    elif kind == "bar":
        color = color_in(look, node.color, "good")
        lay(uikit.bar(look, w, h, node.value, color, s))
        if node.text:
            uikit.write(
                out,
                look,
                node.text,
                x + w / 2,
                y + h / 2,
                min(size, h * 0.62),
                (1, 1, 1),
                scale=s,
                align="center",
                strong=True,
                middle=True,
            )
    elif kind == "toggle":
        lay(uikit.toggle(look, node.value >= 0.5, s), x + (w - 72) / 2, y + (h - 38) / 2)
    elif kind == "check":
        lay(uikit.checkbox(look, node.value >= 0.5, s), x + (w - 40) / 2, y + (h - 40) / 2)
    elif kind == "field":
        lay(
            uikit.plate(
                look,
                w,
                h,
                uikit.field_color(look),
                scale=s,
                raised=False,
                sunken=True,
                radius=look.radius * 0.6,
            )
        )
        uikit.write(
            out,
            look,
            node.text,
            x + 14 + look.border,
            y + h / 2,
            size,
            uikit.hint_ink(look),
            scale=s,
            middle=True,
        )
    elif kind == "tabs":
        wide = (w - 6 * (len(node.items) - 1)) / max(1, len(node.items))
        for i, words in enumerate(node.items):
            on = i == int(node.value)
            color = color_in(look, node.color, "primary") if on else uikit.shade_of(look, 0.30)
            tab = uikit.plate(look, wide, h, color, scale=s, raised=on)
            uikit.write(
                tab,
                look,
                words,
                wide / 2,
                (h - (look.lip if on else 0)) / 2,
                size,
                uikit.ink_on(look, color),
                scale=s,
                align="center",
                strong=True,
                middle=True,
            )
            lay(tab, x + i * (wide + 6))
    elif kind == "badge":
        color = color_in(look, node.color, "danger")
        lay(
            uikit.plate(
                look,
                w,
                h,
                color,
                scale=s,
                raised=False,
                radius=h / 2,
                border=max(1, look.border * 0.6),
            )
        )
        uikit.write(
            out,
            look,
            node.text,
            x + w / 2,
            y + h / 2,
            size,
            uikit.ink_on(look, color),
            scale=s,
            align="center",
            strong=True,
            middle=True,
        )
    elif kind == "line":
        solid = draw.color_of(look.outline)
        lay(draw.filled(max(1, round(w * s)), max(1, round(h * s)), solid))
    elif kind == "picture" and node.picture is not None:
        lay(_fitted(node.picture, w * s, h * s))
    elif kind == "picture":
        lay(
            uikit.plate(
                look,
                w,
                h,
                uikit.shade_of(look, 0.2),
                scale=s,
                raised=False,
                sunken=True,
                radius=look.radius * 0.6,
            )
        )
        inner = min(w, h) * 0.4
        uikit.put_icon(
            out,
            look,
            node.icon or "camera",
            x + (w - inner) / 2,
            y + (h - inner) / 2,
            inner,
            uikit.ink_on(look, uikit.shade_of(look, 0.2)),
            scale=s,
            strong=True,
        )
    for child in (*node.children, *([node.corner] if node.corner else ())):
        _draw(out, child, look, s, [*path, node])
    if node.badge and kind != "badge":
        mark = Node("badge", "", node.badge)
        wide = _own_width(mark, look)
        mark.rect = (x + w - wide * 0.72, y - 8, wide, 24)
        _draw(out, mark, look, s, path)


def _fitted(pixels: Pixels, width: float, height: float) -> Pixels:
    """Resized to fit, in the middle of a clear box."""
    high, wide = pixels.shape[:2]
    by = min(width / wide, height / high)
    small = draw.resized(
        pixels, round(wide * by), round(high * by), sharp=by >= 2 and max(high, wide) <= 128
    )
    out = draw.empty(round(width), round(height))
    draw.over(
        out, small, (out.shape[1] - small.shape[1]) // 2, (out.shape[0] - small.shape[0]) // 2
    )
    return out


# --- can it be used ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Finding:
    level: str  # wrong: people will fail with it; look: worth a look
    part: str
    rule: str
    says: str


def _touches(a: Node, b: Node) -> bool:
    ax, ay, aw, ah = a.rect
    bx, by, bw, bh = b.rect
    return ax + 0.5 < bx + bw and bx + 0.5 < ax + aw and ay + 0.5 < by + bh and by + 0.5 < ay + ah


def _gap(a: Node, b: Node) -> float:
    ax, ay, aw, ah = a.rect
    bx, by, bw, bh = b.rect
    return max(ax - bx - bw, bx - ax - aw, ay - by - bh, by - ay - ah)


def check(root: Node, look: Look, device: str) -> list[Finding]:
    """What a person would stumble over, found by measuring."""
    out: list[Finding] = []
    width, height, (left, top, right, low) = DEVICES[device]
    touch = device != "desktop"
    found = _paths(root)

    def say(level: str, node: Node, rule: str, says: str) -> None:
        out.append(Finding(level, node.id, rule, says))

    for node, path in found:
        x, y, w, h = node.rect
        if node.kind in TOUCHED and touch and node.state != "disabled":
            wide = w / max(1, len(node.items)) if node.kind == "tabs" else w
            if min(wide, h) < LEAST_TOUCH - 0.5:
                say(
                    "wrong",
                    node,
                    "touch size",
                    f"{round(wide)} by {round(h)} is too small for a finger; make it at least 44 by 44",
                )
        if (
            x < left - 0.5
            or y < top - 0.5
            or x + w > width - right + 0.5
            or y + h > height - low + 0.5
        ):
            say(
                "wrong",
                node,
                "off the screen",
                f"it reaches from {round(x)},{round(y)} to {round(x + w)},{round(y + h)}, outside of the area that is safe on this device ({left},{top} to {width - right},{height - low})",
            )
        holder = path[-1] if path else None
        if (
            holder is not None
            and holder.kind not in ("stack",)
            and holder.id != "screen"
            and not any(p.scroll for p in path)
        ):
            hx, hy, hw, hh = holder.rect
            if x + w > hx + hw + 1 or y + h > hy + hh + 1 or x < hx - 1 or y < hy - 1:
                say(
                    "wrong",
                    node,
                    "does not fit",
                    f"it sticks out of '{holder.id}' by {round(max(x + w - hx - hw, y + h - hy - hh, hx - x, hy - y))}; make it smaller, or give '{holder.id}' scroll or more room",
                )
        words = _texts(node)
        size = text_size(node, look)
        if words and size < LEAST_TEXT and not look.pixel:
            say(
                "wrong",
                node,
                "text size",
                f"text of {size:g} is hard to read; use {LEAST_TEXT:g} or more",
            )
        if words:
            _check_text(node, look, behind(path, look), size, say)
        if node.kind == "button" and node.icon and not node.text and node.icon not in PLAIN_ICONS:
            say(
                "look",
                node,
                "icon alone",
                f"a new player may not know what the {node.icon} means; add a word, or a badge that explains itself",
            )
    active = [(n, p) for n, p in found if n.kind in TOUCHED and n.state != "disabled"]
    for i, (a, pa) in enumerate(active):
        for b, pb in active[i + 1 :]:
            if any(p.scroll for p in (*pa, *pb)):
                continue
            if _touches(a, b):
                out.append(
                    Finding(
                        "wrong",
                        a.id,
                        "overlap",
                        f"it lies on '{b.id}'; one of them cannot be touched there",
                    )
                )
            elif touch and _gap(a, b) < LEAST_GAP - 0.5 and a.kind != "slot":
                out.append(
                    Finding(
                        "look",
                        a.id,
                        "too close",
                        f"only {_gap(a, b):.0f} away from '{b.id}'; leave {LEAST_GAP:g} or more against wrong taps",
                    )
                )
    primary = [
        n
        for n, _ in active
        if n.kind == "button" and (n.color or "primary") == "primary" and n.text
    ]
    if len(primary) > 1:
        out.append(
            Finding(
                "look",
                primary[1].id,
                "one main action",
                f"{len(primary)} buttons have the main colour ({', '.join(n.id for n in primary[:4])}); keep it for the one thing people should do here",
            )
        )
    windows = [n for n, _ in found if n.kind == "window"]
    if windows and not any(n.kind == "button" for n, _ in active):
        out.append(
            Finding(
                "wrong",
                windows[0].id,
                "no way out",
                "the window has no button; add one that closes it",
            )
        )
    if len(active) > 24:
        out.append(
            Finding(
                "look",
                "screen",
                "too much at once",
                f"{len(active)} things can be touched; split the screen with tabs, or let a list scroll",
            )
        )
    return out


def _texts(node: Node) -> list[str]:
    return [t for t in (node.text, *node.items) if t]


def _check_text(node: Node, look: Look, back: str | None, size: float, say: Any) -> None:
    w = node.rect[2]
    if node.kind in ("text", "title"):
        color, strong = ink_of(node, look, back)
        if not strong and back is not None:
            least = 3.0 if size >= 24 else 4.5
            got = draw.contrast(color, draw.color_of(back))
            if got < least:
                say(
                    "wrong",
                    node,
                    "contrast",
                    f"{got:.1f} to 1 against what is behind it; it needs {least:g}",
                )
        longest = max(node.text.split(), key=len, default="")
        if _words(node, look, longest)[0] > w + 1:
            say("wrong", node, "text cut", f"'{longest}' is wider than its place")
    elif node.kind == "button":
        plate = color_in(look, node.color, "primary")
        if not look.text_stroke:
            got = draw.contrast(uikit.ink_on(look, plate), draw.color_of(plate))
            if got < 3:
                say(
                    "wrong",
                    node,
                    "contrast",
                    f"{got:.1f} to 1 on this button; choose a darker or lighter colour",
                )
        mark = size * 1.65 if node.icon else 0
        need = _words(node, look)[0] + mark
        if need > w - 12:
            say(
                "wrong",
                node,
                "text cut",
                f"'{node.text}' needs {round(need + 24)} and has {round(w)}",
            )
        elif need * 1.3 > w - 12:
            say(
                "look",
                node,
                "room for translation",
                f"'{node.text}' fits, but words that are 30% longer in another language would not",
            )
    elif node.kind == "tabs":
        wide = (w - 6 * (len(node.items) - 1)) / max(1, len(node.items))
        for words in node.items:
            if _words(node, look, words)[0] > wide - 10:
                say(
                    "wrong",
                    node,
                    "text cut",
                    f"the tab '{words}' needs {round(_words(node, look, words)[0] + 20)} and has {round(wide)}",
                )
    elif node.kind in ("bar", "badge") and _words(node, look)[0] > w - 6:
        say("wrong", node, "text cut", f"'{node.text}' is wider than its {node.kind}")


def _paths(root: Node) -> list[tuple[Node, list[Node]]]:
    out: list[tuple[Node, list[Node]]] = []

    def walk(node: Node, path: list[Node]) -> None:
        for child in node.children:
            out.append((child, [*path, node]))
            walk(child, [*path, node])
        if node.corner:  # it stands on the edge on purpose, so the screen holds it
            out.append((node.corner, [root]))

    walk(root, [])
    return out


def marked(picture: Pixels, root: Node, findings: list[Finding], scale: float) -> Pixels:
    """The preview with a frame around each part that has a finding."""
    out = picture.copy()
    places = {n.id: n.rect for n in root.all()}
    for number, item in enumerate(findings, 1):
        x, y, w, h = places[item.part]
        color: Color = (1.0, 0.16, 0.25) if item.level == "wrong" else (1.0, 0.72, 0.1)
        wide, high = out.shape[1], out.shape[0]
        field_ = draw.distance(
            wide, high, (x * scale, y * scale, (x + w) * scale, (y + h) * scale), 4 * scale
        )
        draw.over(out, draw.tinted(draw.rim(field_, 2.5 * scale, 1.5 * scale), color))
        spot = draw.tinted(
            draw.inside(
                draw.distance(
                    round(20 * scale), round(20 * scale), (0, 0, 20 * scale, 20 * scale), 10 * scale
                )
            ),
            color,
        )
        ink = draw.letters(
            spot.shape[1],
            spot.shape[0],
            str(number),
            "Inter",
            round(12 * scale),
            10 * scale,
            3.1 * scale,
            align="center",
        )
        draw.over(spot, draw.tinted(ink, (0.05, 0.03, 0.05)))
        draw.over(out, spot, max(0, round((x - 6) * scale)), max(0, round((y - 6) * scale)))
    return out


def known_icon(name: str | None) -> bool:
    return name is None or name in ICONS
