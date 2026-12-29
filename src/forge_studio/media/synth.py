"""One voice of a game sound: an oscillator, an envelope, filters and an echo.

Everything is computed from a recipe of plain numbers. The same recipe gives the same samples, so a
sound can be opened again and changed. ``sounds.py`` puts voices together to whole effects.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field, replace
from typing import Any

import numpy as np

from forge_studio.media.audio import RATE, Samples, at_peak, both, generator, seamless

MAX_SECONDS = 20.0
WAVES = (
    "sine", "triangle", "square", "sawtooth", "noise", "pink", "brown", "fm", "pluck", "metal", "throat",
)  # fmt: skip
# Partials of a struck bar or bell: not whole multiples, which is what makes it sound like metal.
_METAL = ((1.0, 1.0), (2.76, 0.62), (5.40, 0.40), (8.93, 0.24), (13.34, 0.14), (18.64, 0.08))
_VOWEL = ((620.0, 1.0, 110.0), (1150.0, 0.55, 160.0), (2500.0, 0.22, 260.0))


@dataclass(frozen=True)
class Recipe:
    wave: str = "square"
    pitch: float = 440.0  # Hz at the start
    slide: float = 0.0  # semitones until the end
    notes: tuple[tuple[float, float], ...] = field(default=())  # (second, semitones)
    attack: float = 0.004
    hold: float = 0.08
    release: float = 0.18
    punch: float = 0.0  # louder at the start of the hold
    duty: float = 0.5  # of the square wave
    duty_slide: float = 0.0
    vibrato: float = 0.0  # semitones
    vibrato_speed: float = 6.0
    tremolo: float = 0.0
    tremolo_speed: float = 8.0
    noise: float = 0.0  # share of noise that is mixed in
    sub: float = 0.0  # share of a sine one octave lower
    unison: int = 1  # voices side by side, a little out of tune
    detune: float = 0.12  # semitones between the outer ones
    fm_ratio: float = 2.0  # of the wave "fm": pitch of the second oscillator
    fm_depth: float = 3.0  # how much it bends the first; fades out with the sound
    lowpass: float = 20_000.0
    lowpass_end: float | None = None
    resonance: float = 0.0  # a peak at the lowpass
    highpass: float = 20.0
    drive: float = 0.0
    crush: int = 0  # 0 is off, 1 to 12 holds samples and lowers the resolution
    echo: float = 0.0
    echo_time: float = 0.12
    volume: float = 0.8
    seed: int = 1
    loop: bool = False

    @property
    def seconds(self) -> float:
        tail = self.echo_time * 4 if self.echo > 0 and not self.loop else 0.0
        return min(MAX_SECONDS, self.attack + self.hold + self.release + tail)


def _corner(phase: Samples, step: Samples) -> Samples:
    """Rounds the jump of a wave over two samples (polyBLEP), so that it does not whistle."""
    out = np.zeros_like(phase)
    start = phase < step
    x = phase[start] / step[start]
    out[start] = 2 * x - x * x - 1
    end = phase > 1 - step
    x = (phase[end] - 1) / step[end]
    out[end] = x * x + 2 * x + 1
    return out


def coloured(size: int, tilt: float, rng: np.random.Generator) -> Samples:
    """Noise whose power falls with frequency: 0 white, 1 pink, 2 brown. It repeats without a seam."""
    f = np.fft.rfftfreq(size, 1 / RATE)
    shape = np.where(f > 18, np.maximum(f, 18.0) ** (-tilt / 2), 0.0)
    spin = np.exp(2j * np.pi * rng.random(len(f)))
    out = np.fft.irfft(shape * spin, size)
    return np.asarray(out / (np.sqrt((out**2).mean()) * 3 + 1e-12))


def pluck(
    pitch: float, size: int, rng: np.random.Generator, *, soft: float = 0.5, ring: float = 0.996
) -> Samples:
    """A plucked string (Karplus and Strong): noise that goes round and loses its edge."""
    period = max(2, round(RATE / pitch))
    loop = rng.uniform(-1, 1, period)
    for _ in range(int(soft * 6)):
        loop = (loop + np.roll(loop, 1)) / 2
    loop -= loop.mean()
    out = np.empty((size // period + 1) * period)
    for start in range(0, len(out), period):
        out[start : start + period] = loop
        loop = ring * (loop + np.roll(loop, 1)) / 2
    # The mean of two neighbours comes half a sample late in every round, and the period is a whole
    # number of samples: stretch both away, to the exact pitch.
    where = np.arange(size) * (pitch * (period + 0.5) / RATE)
    found = np.interp(where, np.arange(len(out)), out, right=0.0)
    return np.asarray(found / (np.max(np.abs(found), initial=0) + 1e-9))


def _oscillator(r: Recipe, step: Samples, rng: np.random.Generator) -> Samples:
    size = len(step)
    if r.wave in ("noise", "pink", "brown"):
        if r.wave != "noise":
            return coloured(size, {"pink": 1.0, "brown": 2.0}[r.wave], rng)
        # Noise has a pitch too: it is drawn anew several times in every period.
        which = np.minimum(np.cumsum(step * 16), size * 1.0).astype(np.int64)
        return np.asarray(rng.uniform(-1, 1, int(which[-1]) + 1)[which])
    if r.wave == "pluck":
        return pluck(float(step[0] * RATE), size, rng)
    turned = np.cumsum(step)
    if r.wave == "metal":
        t = np.arange(size) / RATE
        long = max(0.02, r.hold + r.release)
        parts = [
            loud * np.sin(2 * np.pi * (turned * times + rng.random())) * np.exp(-t * (0.6 + 0.9 * k) * 3 / long)
            for k, (times, loud) in enumerate(_METAL) if r.pitch * times < RATE * 0.45
        ]  # fmt: skip
        return np.asarray(sum(parts) / 1.8)
    if r.wave == "throat":
        # A rough low voice: harmonics through the shape of a throat, never quite steady.
        shake = np.interp(
            np.arange(size),
            np.arange(0, size + 900, 900),
            rng.uniform(-1, 1, size // 900 + 2)[: len(np.arange(0, size + 900, 900))],
        )
        turned = np.cumsum(step * (1 + 0.035 * shake))
        out = np.zeros(size)
        for k in range(1, 48):
            f = r.pitch * k
            if f > 6000:
                break
            loud = (
                sum(g * math.exp(-(((f - at) / (width * 2)) ** 2)) for at, g, width in _VOWEL)
                + 0.10 / k
            )
            out += loud * np.sin(2 * np.pi * (turned * k + rng.random()))
        return np.asarray(out / (np.max(np.abs(out), initial=0) + 1e-9) * (0.8 + 0.2 * shake))
    if r.wave == "fm":
        fade = np.linspace(1, 0, size) ** 2
        return np.asarray(
            np.sin(2 * np.pi * turned + r.fm_depth * fade * np.sin(2 * np.pi * turned * r.fm_ratio))
        )
    phase = turned % 1
    if r.wave == "sine":
        return np.asarray(np.sin(2 * np.pi * phase))
    if r.wave == "triangle":
        return np.asarray(4 * np.abs(phase - 0.5) - 1)
    if r.wave == "sawtooth":
        return np.asarray(2 * phase - 1 - _corner(phase, step))
    duty = np.clip(r.duty + r.duty_slide * np.linspace(0, 1, size), 0.05, 0.95)
    raw = np.where(phase < duty, 1.0, -1.0)
    return np.asarray(raw + _corner(phase, step) - _corner((phase - duty) % 1, step))


def _filtered(samples: Samples, r: Recipe) -> Samples:
    size = len(samples)
    end = r.lowpass if r.lowpass_end is None else r.lowpass_end
    if r.lowpass < RATE * 0.45 or end < RATE * 0.45:
        part = np.linspace(0, 1, size)
        cut = np.minimum(r.lowpass * (max(20.0, end) / r.lowpass) ** part, RATE * 0.45)
        # A state-variable filter. It remembers, so it goes sample by sample.
        g = np.tan(np.pi * cut / RATE)
        k = 2 - 1.9 * min(1.0, max(0.0, r.resonance)) if r.resonance else 1.414
        a1 = 1 / (1 + g * (g + k))
        a2, a3 = g * a1, g * g * a1
        one, two = 0.0, 0.0
        out: list[float] = []
        keep = out.append
        for x, c1, c2, c3 in zip(
            samples.tolist(), a1.tolist(), a2.tolist(), a3.tolist(), strict=True
        ):
            v3 = x - two
            v1 = c1 * one + c2 * v3
            v2 = two + c2 * one + c3 * v3
            one, two = 2 * v1 - one, 2 * v2 - two
            keep(v2)
        samples = np.array(out)
    if r.highpass > 25:
        hold = math.exp(-2 * math.pi * r.highpass / RATE)
        high, previous = 0.0, 0.0
        out = []
        keep = out.append
        for x in samples.tolist():
            high = hold * (high + x - previous)
            previous = x
            keep(high)
        samples = np.array(out)
    return samples


def _envelope(r: Recipe, t: Samples) -> Samples:
    hold = max(r.hold, 1e-6)
    level = np.where(
        t < r.attack,
        t / max(r.attack, 1e-6),
        1 + r.punch * (1 - np.clip((t - r.attack) / hold, 0, 1)),
    )
    gone = np.clip((t - r.attack - r.hold) / max(r.release, 1e-6), 0, 1)
    level = level * (1 - gone) ** 1.6
    if r.tremolo:
        level = level * (1 - r.tremolo * (0.5 + 0.5 * np.sin(2 * np.pi * r.tremolo_speed * t)))
    return np.asarray(level)


def voice(recipe: Recipe) -> Samples:
    """The samples of a recipe before its volume. Two channels when it has several voices."""
    r, rng = recipe, generator(recipe.seed)
    total = max(1, int(r.seconds * RATE))
    size = min(total, max(1, int((r.attack + r.hold + r.release) * RATE)))
    t = np.arange(size) / RATE
    semitones = r.slide * np.linspace(0, 1, size)
    for at, jump in sorted(r.notes):
        semitones = np.where(t >= at, r.slide * t / t[-1] + jump if size > 1 else jump, semitones)
    if r.vibrato:
        semitones = semitones + r.vibrato * np.sin(2 * np.pi * r.vibrato_speed * t)
    voices, level = [], _envelope(r, t)
    count = max(1, r.unison)
    for index in range(count):
        place = 0.0 if count == 1 else 2 * index / (count - 1) - 1
        pitch = np.maximum(10.0, r.pitch * 2 ** ((semitones + place * r.detune / 2) / 12))
        step = np.minimum(0.5, pitch / RATE)
        value = _oscillator(r, step, rng)
        if r.noise and r.wave != "noise":
            value = value * (1 - r.noise) + rng.uniform(-1, 1, size) * r.noise
        if r.sub:
            value = value * (1 - r.sub / 2) + np.sin(np.pi * np.cumsum(step)) * r.sub
        value = _filtered(value * level, r)
        if r.drive:
            value = np.tanh(value * (1 + r.drive * 9))
        voices.append(value if count == 1 else both(value, place * 0.8) / math.sqrt(count))
    out = np.zeros((total, *voices[0].shape[1:]))
    out[:size] = sum(voices)
    if r.crush:
        every, steps = 1 + r.crush, 2 ** max(2, 13 - r.crush)
        out = np.rint(out[np.arange(total) // every * every] * steps) / steps
    if r.echo:
        delay = max(1, int(r.echo_time * RATE))
        for start in range(delay, total, delay):
            stop = min(total, start + delay)
            out[start:stop] += out[start - delay : stop - delay] * r.echo
    return seamless(out, 0.25 if r.wave in ("noise", "pink", "brown") else 0.01) if r.loop else out


def render(recipe: Recipe) -> Samples:
    return at_peak(voice(recipe), recipe.volume, 0 if recipe.loop else int(0.003 * RATE))


def varied(recipe: Recipe, seed: int) -> Recipe:
    """The same kind of sound with other numbers. Seed 1 is the recipe itself."""
    if seed == 1:
        return recipe
    rng = generator(seed)

    def near(value: float, share: float) -> float:
        return float(value * (1 + rng.uniform(-share, share)))

    return replace(
        recipe, seed=recipe.seed + seed, pitch=near(recipe.pitch, 0.14), slide=near(recipe.slide, 0.22),
        hold=near(recipe.hold, 0.16), release=near(recipe.release, 0.22),
        duty=min(0.9, max(0.1, recipe.duty + float(rng.uniform(-0.12, 0.12)))),
        lowpass=min(20_000.0, near(recipe.lowpass, 0.18)),
        noise=min(1.0, max(0.0, near(recipe.noise, 0.3))),
    )  # fmt: skip


def as_dict(recipe: Recipe) -> dict[str, Any]:
    return asdict(recipe)
