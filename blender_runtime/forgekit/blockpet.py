"""Parts of a block pet, in cells. Head as big as the body, eyes painted on the plane of the face, few raised studs. See blender/creatures/lobo_guara.py.
Measures that work with a cell of .17: head 14 x 12 x 10, eye 3 x 4 with 4 cells between, legs 4 wide, whole pet about 30 cells tall."""
from .voxel import Vox

INK, SHINE, BLUSH = "#17121c", "#ffffff", "#ff9db0"
CELL = .17


def eyes(v: Vox, z, y, gap=4, w=3, h=4, iris=None, blush=BLUSH, lid=None):
    """z: first layer of the face. The light comes from the same side in both eyes, that is what makes them look at you.
    iris: color inside a dark frame; it needs w = 4, or the frame does not close and the color spills into the face."""
    w = max(w, 4) if iris else w
    for left in (0, 1):
        x0 = -gap // 2 - w if left else gap // 2
        for i in range(w):
            for j in range(h):
                v.put(x0 + i, y + j, z, iris if iris and 0 < i < w - 1 and 0 <= j < h - 1 else INK, "plain")
        g = x0 + w - (2 if iris else 1)
        v.put(g, y + h - 1, z, SHINE, "plain").put(g, y + h - 2, z, SHINE, "plain").put(x0 + (1 if iris else 0), y, z, "#6a6078" if not iris else SHINE, "plain")
        if lid:
            v.box(x0, y + h, z, w, 1, 1, lid)
        if blush:
            v.box(x0 - 1 if left else x0 + w - 1, y - 2, z, 2, 1, 1, blush, "plain")
    return v


def snout(v: Vox, z, y, w, h, d, color, nose=INK, mouth=True):
    """Block in front of the face whose layer is z, with nose on top and a small mouth."""
    v.pillow(-w // 2, y, z - d, w, h, d, color, 1)
    v.box(-1, y + h - 2, z - d, 2, 1, 1, nose, "plain").box(-1, y + h - 1, z - d, 2, 1, 1, nose, "plain")
    if mouth and h > 3:
        v.box(-1, y + h - 3, z - d, 2, 1, 1, "#5a3a3a", "plain")
    return v


def ear(v: Vox, x, y, z, rows, color, inner=None, tip=None, depth=2):
    """rows: width of each row from the base up, as (5, 5, 4, 3, 2). Built on the right side; call v.mirror() or pass through both()."""
    c = x + rows[0] / 2
    for j, w in enumerate(rows):
        x0 = int(round(c - w / 2))
        v.box(x0, y + j, z, w, 1, depth, tip if tip and j >= len(rows) - 2 else color)
        if inner and w > 2 and j < len(rows) - 2:
            v.box(x0 + 1, y + j, z, w - 2, 1, 1, inner, "plain")
    return v


def both(v: Vox, part) -> Vox:
    """Adds part, built on the right side, on both sides."""
    for (x, y, z), look in part.d.items():
        v.d[x, y, z] = look
        v.d[-1 - x, y, z] = look
    return v


def paw(v: Vox, x, z, w, h, d, color, foot=None, toes=True):
    """Leg standing on the ground, with dark lines between the toes."""
    v.box(x, 0, z, w, h, d, color).box(x, 0, z - 1, w, 2, 1, foot or color)
    if foot:
        v.box(x, 0, z, w, 2, d, foot)
    if toes and w > 2:
        for i in range(1, w - 1, 2) if w % 2 else (1, w - 2):
            v.put(x + i, 0, z - 1, INK, "plain")
    return v
