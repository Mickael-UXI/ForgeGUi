"""Effect sheets: explosions, fire, magic and more, drawn frame by frame from a seed."""

from __future__ import annotations

import math
import random
from collections.abc import Callable

from forge_studio.media.pixels import Canvas, Color, mix

WHITE: Color = (1.0, 0.98, 0.92)
Draw = Callable[[Canvas, float, random.Random, Color, Color], None]


def _out(t: float) -> float:
    """Fast at first, then slow."""
    return 1 - (1 - t) ** 3


def _explosion(c: Canvas, t: float, rng: random.Random, main: Color, second: Color) -> None:
    grow, fade = _out(t), max(0.0, 1 - t) ** 0.8
    puffs = [
        (rng.uniform(0, 6.283), rng.uniform(0.05, 0.56), rng.uniform(0.20, 0.36)) for _ in range(22)
    ]
    for angle, far, size in puffs:
        x, y = math.cos(angle) * far * grow, math.sin(angle) * far * grow + 0.16 * t * t
        c.dot(x, y, size * (0.6 + 0.8 * grow), mix((0.34, 0.29, 0.26), (0.13, 0.12, 0.12), t), 0.75 * fade,
              hard=0.25, solid=0.85)  # fmt: skip
    for angle, far, size in puffs:
        heat = max(0.0, 1 - t * (1.2 + far * 1.6))
        x, y = math.cos(angle) * far * grow * 0.85, math.sin(angle) * far * grow * 0.85
        c.dot(x, y, size * (0.5 + grow * 0.55) * (0.4 + 0.6 * heat), mix(second, main, heat * 1.3), heat,
              hard=0.2, solid=0.6)  # fmt: skip
        c.dot(x, y, size * 0.45 * heat, WHITE, heat * 0.6)
    for _ in range(16):
        angle, speed = rng.uniform(0, 6.283), rng.uniform(0.6, 0.98)
        near, far = speed * _out(max(0, t - 0.08)), speed * grow
        c.line(math.cos(angle) * near, math.sin(angle) * near - 0.15 * t * t, math.cos(angle) * far,
               math.sin(angle) * far - 0.15 * t * t, 0.022, mix(WHITE, main, t * 2), fade)  # fmt: skip
    c.dot(0, 0, 0.75 * (0.5 + grow), WHITE, max(0.0, 1 - t * 5))
    c.ring(0, 0, 0.92 * grow, 0.06, main, max(0.0, 0.7 - t * 1.6))


def _fire(c: Canvas, t: float, rng: random.Random, main: Color, second: Color) -> None:
    c.dot(0, -0.62, 0.42, main, 0.5)
    for _ in range(46):
        life = (rng.random() + t * rng.choice((1, 1, 2))) % 1
        sway = math.sin(2 * math.pi * (t + rng.random())) * 0.07 * life
        x = rng.uniform(-0.36, 0.36) * (1 - life * 0.85) + sway
        size = rng.uniform(0.22, 0.36) * (1 - life * 0.75)
        color = mix(mix(mix(WHITE, main, 0.45), main, life * 3), second, life * 1.6 - 0.5)
        c.dot(
            x,
            -0.72 + life * 1.45,
            size,
            color,
            0.55 * math.sin(math.pi * min(1, life * 1.05 + 0.1)),
        )


def _smoke(c: Canvas, t: float, rng: random.Random, main: Color, second: Color) -> None:
    for _ in range(30):
        life = (rng.random() + t) % 1
        x = rng.uniform(-0.16, 0.16) + rng.uniform(-0.45, 0.45) * life
        c.dot(x, -0.75 + life * 1.45, 0.14 + 0.30 * life, mix(main, second, rng.random()),
              0.42 * math.sin(math.pi * life), hard=0.15, solid=0.8)  # fmt: skip


def _sparks(c: Canvas, t: float, rng: random.Random, main: Color, second: Color) -> None:
    for _ in range(34):
        angle, speed = rng.uniform(0, 6.283), rng.uniform(0.35, 1.0)

        def at(when: float, a: float = angle, s: float = speed) -> tuple[float, float]:
            far = s * _out(max(0.0, when))
            return math.cos(a) * far, math.sin(a) * far - 0.55 * max(0.0, when) ** 2

        (x0, y0), (x1, y1) = at(t - 0.09), at(t)
        c.line(x0, y0, x1, y1, 0.024 * (1.2 - t), mix(WHITE, mix(main, second, rng.random()), t * 2.5),
               max(0.0, 1 - t) ** 0.8, taper=True)  # fmt: skip
    c.dot(0, 0, 0.42, WHITE, max(0.0, 1 - t * 6))


def _magic(c: Canvas, t: float, rng: random.Random, main: Color, second: Color) -> None:
    glow = math.sin(math.pi * t)
    c.dot(0, 0, 0.62, main, 0.34 * glow)
    for arm in range(3):
        for k in range(16):
            part = k / 16
            angle = arm * 2.094 + part * 3.2 + t * 5.5
            far = (0.12 + part * 0.75) * _out(min(1, t * 1.6))
            c.dot(math.cos(angle) * far, math.sin(angle) * far, 0.13 * (1 - part * 0.65),
                  mix(WHITE, mix(main, second, part), 0.35 + part), 0.7 * glow)  # fmt: skip
    for _ in range(14):
        angle, far, blink = rng.uniform(0, 6.283), rng.uniform(0.3, 0.9), rng.random()
        shine = max(0.0, math.sin(2 * math.pi * (t * 1.5 + blink))) * glow
        x, y = math.cos(angle) * far, math.sin(angle) * far + 0.15 * t
        for dx, dy in ((0.07, 0), (0, 0.07)):
            c.line(x - dx, y - dy, x + dx, y + dy, 0.014, WHITE, shine)


def _heal(c: Canvas, t: float, rng: random.Random, main: Color, second: Color) -> None:
    fade = math.sin(math.pi * t)
    c.ring(0, -0.62, 0.62 * _out(min(1, t * 1.8)), 0.09, main, 0.8 * fade, squash=0.34)
    for _ in range(13):
        life = min(1.0, max(0.0, t * 1.5 - rng.uniform(0, 0.5)))
        if not 0 < life < 1:
            continue
        x, y, size = rng.uniform(-0.6, 0.6), -0.65 + life * 1.35, rng.uniform(0.05, 0.10)
        shine = math.sin(math.pi * life)
        c.dot(x, y, size * 2.3, main, 0.35 * shine)
        for dx, dy in ((size, 0), (0, size)):
            c.line(x - dx, y - dy, x + dx, y + dy, size * 0.42, mix(WHITE, second, 0.25), shine)


def _slash(c: Canvas, t: float, rng: random.Random, main: Color, second: Color) -> None:
    head = -2.3 + _out(min(1, t * 1.7)) * 4.2
    fade = max(0.0, 1 - max(0.0, t - 0.35) / 0.65)
    for k in range(46):
        part = k / 45
        angle = 1.57 - (head - part * 2.5 * (1 - t * 0.35))
        if angle > 1.57 + 2.3:
            continue
        wide = 0.15 * math.sin(math.pi * min(1, part * 0.9 + 0.06)) * fade
        x, y = math.cos(angle) * 0.66, math.sin(angle) * 0.66
        c.dot(x, y, wide * 1.9, main, 0.35 * fade * (1 - part))
        c.dot(x, y, wide, mix(WHITE, second, part), 0.8 * fade * (1 - part * 0.7), hard=0.35)


def _portal(c: Canvas, t: float, rng: random.Random, main: Color, second: Color) -> None:
    c.dot(0, 0, 0.62, mix(second, (0, 0, 0), 0.55), 0.75, hard=0.5, solid=1)
    for arm in range(4):
        for k in range(18):
            part = k / 18
            angle = arm * 1.571 + part * 3.6 - t * 1.571  # a quarter turn, then it repeats
            far = 0.72 * (1 - part * 0.9)
            c.dot(math.cos(angle) * far, math.sin(angle) * far, 0.115 * (1 - part * 0.6),
                  mix(main, WHITE, part * 0.7), 0.5)  # fmt: skip
    c.ring(0, 0, 0.74, 0.10, main, 0.9)
    c.ring(0, 0, 0.74, 0.035, WHITE, 0.8)


def _lightning(c: Canvas, t: float, rng: random.Random, main: Color, second: Color) -> None:
    flash = random.Random(rng.randrange(10**6) + int(t * 7))  # a new path a few times
    power = max(0.0, 1 - t) ** 0.7 * flash.uniform(0.7, 1)
    for branch in range(4):
        x, y = 0.0, 0.95
        reach = 1.0 if branch == 0 else flash.uniform(0.35, 0.7)
        while y > 0.95 - 1.85 * reach:
            nx, ny = x + flash.uniform(-0.19, 0.19), y - flash.uniform(0.12, 0.24)
            thin = 1.0 if branch == 0 else 0.45
            c.line(x, y, nx, ny, 0.13 * thin, main, 0.42 * power)
            c.line(x, y, nx, ny, 0.035 * thin, WHITE, power)
            x, y = nx, ny
    c.dot(0, -0.9, 0.5, second, 0.6 * power)


def _splash(c: Canvas, t: float, rng: random.Random, main: Color, second: Color) -> None:
    for delay in (0.0, 0.22):
        part = max(0.0, t - delay)
        c.ring(0, -0.62, 0.85 * _out(part), 0.07, mix(main, WHITE, 0.4), 0.8 * max(0.0, 1 - part * 1.4),
               squash=0.28)  # fmt: skip
    for _ in range(24):
        side, up = rng.uniform(-0.62, 0.62), rng.uniform(0.9, 2.1)
        x, y = side * t * 1.3, -0.62 + up * t - 1.9 * t * t
        if y > -0.66:
            c.dot(x, y, rng.uniform(0.035, 0.085), mix(main, WHITE, rng.uniform(0.1, 0.7)), 0.95, hard=0.6,
                  solid=1)  # fmt: skip


def _shockwave(c: Canvas, t: float, rng: random.Random, main: Color, second: Color) -> None:
    fade = max(0.0, 1 - t)
    c.ring(0, 0, 0.88 * _out(t), 0.03 + 0.14 * fade, main, fade)
    c.ring(0, 0, 0.88 * _out(t), 0.03 + 0.04 * fade, WHITE, fade)
    c.ring(0, 0, 0.60 * _out(max(0.0, t - 0.12)), 0.08 * fade + 0.01, second, 0.6 * fade)
    c.dot(0, 0, 0.5, WHITE, max(0.0, 1 - t * 5))


def _muzzle(c: Canvas, t: float, rng: random.Random, main: Color, second: Color) -> None:
    power = max(0.0, 1 - t) ** 1.5
    for _ in range(9):
        angle, far = rng.gauss(0, 0.30), rng.uniform(0.7, 1.7) * (0.55 + 0.45 * _out(t))
        c.line(
            -0.85 + far * math.cos(angle),
            far * math.sin(angle),
            -0.85,
            0,
            0.13,
            main,
            0.55 * power,
            taper=True,
        )
    c.dot(-0.72, 0, 0.36, WHITE, power)
    for _ in range(5):
        c.dot(-0.6 + t * rng.uniform(0.3, 1.2), rng.uniform(-0.2, 0.2) + 0.2 * t, 0.12 + 0.2 * t, second,
              0.25 * math.sin(math.pi * t), solid=0.5)  # fmt: skip


# name -> (drawing, main colour, second colour, repeats, frames per second)
EFFECTS: dict[str, tuple[Draw, str, str, bool, int]] = {
    "explosion": (_explosion, "#FFB02E", "#D8401A", False, 24),
    "fire": (_fire, "#FF9A2A", "#C2280F", True, 20),
    "smoke": (_smoke, "#B9BCC4", "#6E727C", True, 16),
    "sparks": (_sparks, "#FFD25E", "#FF7A2E", False, 24),
    "magic": (_magic, "#A66BFF", "#4FC3FF", False, 24),
    "heal": (_heal, "#4BE38A", "#C8FFD9", False, 20),
    "slash": (_slash, "#6FB7FF", "#D8ECFF", False, 30),
    "portal": (_portal, "#7C5CFF", "#22124F", True, 20),
    "lightning": (_lightning, "#7FB4FF", "#3D6BFF", False, 24),
    "splash": (_splash, "#3FA7E8", "#1C6FB8", False, 24),
    "shockwave": (_shockwave, "#8FD3FF", "#4A7DFF", False, 24),
    "muzzle_flash": (_muzzle, "#FFC247", "#8A8A92", False, 30),
}


def draw_frames(
    effect: str, frames: int, size: int, main: Color, second: Color, seed: int
) -> list[bytes]:
    draw, _, _, repeats, _ = EFFECTS[effect]
    made = []
    for index in range(frames):
        canvas = Canvas(size)
        # A repeating effect leaves out the last moment, because it is the first one again.
        t = index / frames if repeats else index / max(1, frames - 1)
        draw(canvas, t, random.Random(seed), main, second)
        made.append(canvas.rgba())
    return made
