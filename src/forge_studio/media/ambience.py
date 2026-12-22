"""Places that sound: rain, forest, cave, sea and others, as beds that repeat without a seam.

Noise is made from its spectrum, so it is periodic by nature. Everything that moves takes a whole
number of turns per loop, and what rings past the end is heard at the start.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from forge_studio.media import audio
from forge_studio.media.audio import RATE, Samples
from forge_studio.media.synth import Recipe, coloured, voice

Element = Callable[[int, np.random.Generator], Samples]
R = Recipe


def _bed(
    size: int, rng: np.random.Generator, tilt: float, *, below: float, above: float
) -> Samples:
    """Wide noise: another one on each side."""
    sides = np.stack([coloured(size, tilt, rng) for _ in range(2)], axis=1)
    return audio.passing(sides, below=below, above=above, wrap=True)


def _waves(size: int, rng: np.random.Generator, turns: tuple[int, ...], low: float) -> Samples:
    """A slow rise and fall between ``low`` and 1 that ends as it began."""
    t = np.linspace(0, 2 * np.pi, size, endpoint=False)
    total = sum(np.sin(t * max(1, n) + rng.uniform(0, 6.28)) / (k + 1) for k, n in enumerate(turns))
    moved = np.asarray(total)
    moved = (moved - moved.min()) / (np.ptp(moved) + 1e-9)
    return np.asarray(low + (1 - low) * moved)[:, None]


def _scattered(
    size: int, rng: np.random.Generator, per_second: float, make: Callable[[np.random.Generator], Samples],
    *, loud: tuple[float, float] = (0.3, 1.0), kinds: int = 9,
) -> Samples:  # fmt: skip
    """The same few sounds again and again, at no regular time and from everywhere."""
    out = np.zeros((size, 2))
    pool = [make(rng) for _ in range(kinds)]
    for _ in range(max(1, round(size / RATE * per_second))):
        sound = pool[int(rng.integers(len(pool)))]
        audio.add(out, audio.both(sound, float(rng.uniform(-0.95, 0.95))), int(rng.integers(size)),
                  float(rng.uniform(*loud)), wrap=True)  # fmt: skip
    return out


def _turns(size: int, seconds: float) -> int:
    return max(1, round(size / RATE / seconds))


def _wind(size: int, rng: np.random.Generator) -> Samples:
    low = _bed(size, rng, 1.6, below=420, above=60) * _waves(
        size, rng, (_turns(size, 9), _turns(size, 4)), 0.25
    )
    high = (
        _bed(size, rng, 1.0, below=1500, above=500)
        * _waves(size, rng, (_turns(size, 7), _turns(size, 3)), 0.0) ** 2
    )
    return low * 2.2 + high * 0.6


def _rain(size: int, rng: np.random.Generator) -> Samples:
    drops = _scattered(size, rng, 55, lambda g: voice(R("sine", float(g.uniform(1800, 5200)), slide=8, attack=0.0008, hold=0.002, release=0.016)), loud=(0.05, 0.5), kinds=16)  # fmt: skip
    return (
        _bed(size, rng, 0.7, below=9500, above=700) * 1.3
        + _bed(size, rng, 1.6, below=500, above=90) * 0.5
        + drops * 0.35
    )


def _thunder(size: int, rng: np.random.Generator) -> Samples:
    from forge_studio.media.sounds import SOUNDS, mixed, take  # noqa: PLC0415 - only this one needs it

    out = np.zeros((size, 2))
    for _ in range(max(1, round(size / RATE / 14))):
        far = audio.passing(
            mixed(take(SOUNDS["thunder"], int(rng.integers(2, 10_000))), stereo=True), below=700
        )
        audio.add(out, far, int(rng.integers(size)), float(rng.uniform(0.6, 1.2)), wrap=True)
    return out


def _sea(size: int, rng: np.random.Generator) -> Samples:
    swell = _waves(size, rng, (_turns(size, 8),), 0.0)
    late = np.roll(swell, int(0.9 * RATE), axis=0)
    return (_bed(size, rng, 1.5, below=500, above=50) * (0.4 + 0.6 * swell) * 2
            + _bed(size, rng, 0.8, below=7000, above=600) * late**2.2 * 1.6)  # fmt: skip


def _river(size: int, rng: np.random.Generator) -> Samples:
    def bubble(g: np.random.Generator) -> Samples:
        return voice(R("sine", float(g.uniform(320, 1300)), slide=float(g.uniform(3, 12)), attack=0.004, hold=0.012, release=float(g.uniform(0.03, 0.09))))  # fmt: skip

    return (
        _bed(size, rng, 1.0, below=2600, above=250) * 1.1
        + _scattered(size, rng, 34, bubble, loud=(0.05, 0.4), kinds=24) * 0.7
    )


def _fire(size: int, rng: np.random.Generator) -> Samples:
    def crack(g: np.random.Generator) -> Samples:
        return voice(R("noise", float(g.uniform(2500, 9000)), attack=0.0004, hold=0.002, release=float(g.uniform(0.006, 0.04)), highpass=900, seed=int(g.integers(1, 9999))))  # fmt: skip

    return (_bed(size, rng, 1.8, below=380, above=40) * _waves(size, rng, (_turns(size, 2.1), _turns(size, 0.8)), 0.55) * 2
            + _scattered(size, rng, 11, crack, loud=(0.1, 1.0), kinds=30) * 0.8)  # fmt: skip


def _birds(size: int, rng: np.random.Generator) -> Samples:
    def song(g: np.random.Generator) -> Samples:
        base, out = float(g.uniform(2100, 4600)), np.zeros(int(1.6 * RATE))
        at, steps = 0.0, [float(g.uniform(-7, 9)) for _ in range(int(g.integers(1, 4)))]
        for k in range(int(g.integers(3, 9))):
            note = voice(R("sine", base * 2 ** (steps[k % len(steps)] / 24), slide=float(g.uniform(-7, 8)), attack=0.006,
                           hold=0.02, release=0.05, vibrato=float(g.uniform(0, 0.9)), vibrato_speed=float(g.uniform(22, 44))))  # fmt: skip
            audio.add(out, note, int(at * RATE), 0.8)
            at += float(g.uniform(0.09, 0.19))
        return audio.in_space(out, "outside", 0.4)

    return _scattered(size, rng, 0.55, song, loud=(0.15, 0.8), kinds=8)


def _crickets(size: int, rng: np.random.Generator) -> Samples:
    out = np.zeros((size, 2))
    for _ in range(5):
        pitch, pan = float(rng.uniform(3900, 5200)), float(rng.uniform(-0.9, 0.9))
        chirp = voice(
            R(
                "sine",
                pitch,
                attack=0.01,
                hold=0.10,
                release=0.04,
                tremolo=1.0,
                tremolo_speed=float(rng.uniform(27, 36)),
            )
        )
        count = max(1, round(size / RATE * float(rng.uniform(1.1, 2.0))))
        for k in range(count):
            audio.add(
                out,
                audio.both(chirp, pan),
                int((k + rng.uniform(-0.06, 0.06)) * size / count),
                float(rng.uniform(0.2, 0.4)),
                wrap=True,
            )
    return out


def _drips(size: int, rng: np.random.Generator) -> Samples:
    def drip(g: np.random.Generator) -> Samples:
        sound = voice(
            R(
                "sine",
                float(g.uniform(500, 1500)),
                slide=float(g.uniform(7, 16)),
                attack=0.001,
                hold=0.008,
                release=0.05,
            )
        )
        return audio.in_space(sound, "cave", 0.7)

    return _scattered(size, rng, 0.8, drip, loud=(0.2, 1.0), kinds=7)


def _hum(size: int, rng: np.random.Generator, notes: tuple[float, ...], rough: float) -> Samples:
    """A low tone that stays. Every partial has a whole number of periods in the loop."""
    t, out = np.arange(size) / size, np.zeros((size, 2))
    for note in notes:
        for k in range(1, 7):
            turns = round(note * k * size / RATE)
            wave = np.sin(2 * np.pi * (turns * t + rng.random())) / k**1.5
            out += audio.both(wave, float(rng.uniform(-0.7, 0.7)))
    return out * _waves(size, rng, (_turns(size, 6), _turns(size, 3.5)), 1 - rough) * 0.3


def _deep(size: int, rng: np.random.Generator) -> Samples:
    return (
        _hum(size, rng, (49.0, 73.5, 98.4), 0.6) + _bed(size, rng, 2.0, below=300, above=30) * 0.9
    )


def _machines(size: int, rng: np.random.Generator) -> Samples:
    beeps = _scattered(size, rng, 0.35, lambda g: audio.in_space(voice(R("sine", float(g.choice([880, 1174, 1568])), hold=0.05, release=0.04)), "room", 0.4), loud=(0.05, 0.18))  # fmt: skip
    return (
        _hum(size, rng, (60.0, 120.0, 181.0), 0.15)
        + _bed(size, rng, 1.0, below=1800, above=200) * 0.35
        + beeps
    )


def _leaves(size: int, rng: np.random.Generator) -> Samples:
    gusts = _waves(size, rng, (_turns(size, 6), _turns(size, 2.5)), 0.05) ** 1.7
    return _bed(size, rng, 0.6, below=9000, above=2200) * gusts


def _city(size: int, rng: np.random.Generator) -> Samples:
    def car(g: np.random.Generator) -> Samples:
        long = float(g.uniform(2.5, 4.5))
        return audio.passing(
            voice(
                R(
                    "brown",
                    200,
                    attack=long * 0.45,
                    hold=0.1,
                    release=long * 0.5,
                    lowpass=500,
                    lowpass_end=1300,
                )
            ),
            above=90,
        )

    return _bed(size, rng, 1.8, below=600, above=45) * 1.5 + _scattered(
        size, rng, 0.3, car, loud=(0.3, 1.0), kinds=6
    )


ELEMENTS: dict[str, Element] = {
    "wind": _wind, "leaves": _leaves, "rain": _rain, "thunder": _thunder, "sea": _sea, "river": _river,
    "fire": _fire, "birds": _birds, "crickets": _crickets, "drips": _drips, "deep": _deep,
    "machines": _machines, "city": _city,
}  # fmt: skip
PLACES: dict[str, dict[str, float]] = {
    "forest": {"leaves": 0.45, "birds": 0.7, "wind": 0.3}, "jungle": {"birds": 0.9, "crickets": 0.4, "river": 0.35, "leaves": 0.3},
    "night": {"crickets": 0.8, "wind": 0.25, "leaves": 0.15}, "storm": {"rain": 0.9, "thunder": 0.8, "wind": 0.6},
    "beach": {"sea": 1.0, "wind": 0.2, "birds": 0.12}, "river": {"river": 1.0, "birds": 0.4, "leaves": 0.2},
    "cave": {"deep": 0.6, "drips": 0.8}, "dungeon": {"deep": 0.7, "drips": 0.35, "fire": 0.35, "wind": 0.2},
    "campfire": {"fire": 1.0, "crickets": 0.35, "wind": 0.15}, "spaceship": {"machines": 1.0, "deep": 0.4},
    "city": {"city": 1.0, "wind": 0.15}, "desert": {"wind": 1.0, "deep": 0.12}, "swamp": {"crickets": 0.7, "drips": 0.4, "deep": 0.35, "river": 0.2},
}  # fmt: skip


def ambience(elements: dict[str, float], seconds: float, seed: int) -> Samples:
    size = int(seconds * RATE)
    out = np.zeros((size, 2))
    for index, (name, level) in enumerate(sorted(elements.items())):
        if level <= 0:
            continue
        made = ELEMENTS[name](size, audio.generator(seed * 101 + index))
        power = float(np.sqrt((made**2).mean()))
        # Beds are set by their power. Single sounds would get far too loud that way.
        crest = audio.peak_of(made) / max(power, 1e-9)
        out += made / max(power, 1e-9) * level * min(1.0, 5.0 / crest)
    return audio.at_loudness(out, -23.0, wrap=True)
