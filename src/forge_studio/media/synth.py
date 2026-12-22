"""A small synthesizer for game sounds: one oscillator, an envelope, filters and an echo.

Everything is computed from a recipe of plain numbers. The same recipe gives the same samples, so a
sound can be opened again and changed.
"""

from __future__ import annotations

import io
import math
import random
import sys
import wave
from array import array
from dataclasses import asdict, dataclass, field, replace
from typing import Any

RATE = 44_100
MAX_SECONDS = 20.0
WAVES = ("sine", "triangle", "square", "sawtooth", "noise")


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
    lowpass: float = 20_000.0
    lowpass_end: float | None = None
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


def _shape(kind: str, phase: float, duty: float) -> float:
    if kind == "sine":
        return math.sin(2 * math.pi * phase)
    if kind == "triangle":
        return 4 * abs(phase - 0.5) - 1
    if kind == "sawtooth":
        return 2 * phase - 1
    return 1.0 if phase < duty else -1.0


def render(recipe: Recipe, rate: int = RATE) -> array[float]:
    r = recipe
    rng = random.Random(r.seed)
    body = r.attack + r.hold + r.release
    total, voiced = max(1, int(r.seconds * rate)), max(1, int(body * rate))
    out = array("d", bytes(8 * total))
    phase, grain, held = 0.0, 0.0, 0.0
    low = previous = high = 0.0
    steps = sorted(r.notes)
    for i in range(min(voiced, total)):
        t = i / rate
        part = i / voiced
        semitones = r.slide * part
        for at, step in steps:
            if t < at:
                break
            semitones = r.slide * part + step
        if r.vibrato:
            semitones += r.vibrato * math.sin(2 * math.pi * r.vibrato_speed * t)
        step_size = min(0.5, max(10.0, r.pitch * 2 ** (semitones / 12)) / rate)
        phase += step_size
        # Noise has a pitch too: it is drawn anew several times in every period.
        grain += step_size * 16
        if phase >= 1:
            phase -= 1
        if grain >= 1:
            grain %= 1
            held = rng.uniform(-1, 1)
        if r.wave == "noise":
            value = held
        else:
            duty = min(0.95, max(0.05, r.duty + r.duty_slide * part))
            value = _shape(r.wave, phase, duty)
            if r.noise:
                value = value * (1 - r.noise) + held * r.noise
        # envelope
        if t < r.attack:
            level = t / r.attack
        elif t < r.attack + r.hold:
            level = 1 + r.punch * (1 - (t - r.attack) / r.hold)
        else:
            level = max(0.0, 1 - (t - r.attack - r.hold) / max(r.release, 1e-6)) ** 1.6
        if r.tremolo:
            level *= 1 - r.tremolo * (0.5 + 0.5 * math.sin(2 * math.pi * r.tremolo_speed * t))
        value *= level
        # filters
        cut = r.lowpass
        if r.lowpass_end is not None:
            cut = r.lowpass * (max(20.0, r.lowpass_end) / r.lowpass) ** part
        if cut < rate * 0.45:
            low += (1 - math.exp(-2 * math.pi * cut / rate)) * (value - low)
            value = low
        if r.highpass > 25:
            keep = math.exp(-2 * math.pi * r.highpass / rate)
            high = keep * (high + value - previous)
            previous = value
            value = high
        if r.drive:
            value = math.tanh(value * (1 + r.drive * 9))
        out[i] = value
    if r.crush:
        hold, steps_of = 1 + r.crush, 2 ** max(2, 13 - r.crush)
        for i in range(total):
            out[i] = out[i - 1] if i % hold else round(out[i] * steps_of) / steps_of
    if r.echo:
        delay = max(1, int(r.echo_time * rate))
        for i in range(delay, total):
            out[i] += out[i - delay] * r.echo
    if r.loop:
        out = _seamless(out, 0.25 if r.wave == "noise" else 0.01, rate)
    return normalise(out, r.volume, fade=0 if r.loop else int(0.003 * rate))


def _seamless(samples: array[float], seconds: float, rate: int) -> array[float]:
    """Blend the end into the start, so that a repeat has no click."""
    size = len(samples)
    blend = min(size // 3, int(seconds * rate))
    if blend < 2:
        return samples
    out = samples[: size - blend]
    for i in range(blend):
        part = i / blend
        out[i] = samples[i] * math.sqrt(part) + samples[size - blend + i] * math.sqrt(1 - part)
    return out


def normalise(samples: array[float], volume: float, fade: int = 0) -> array[float]:
    peak = max((abs(s) for s in samples), default=0.0)
    factor = volume * 0.89 / peak if peak > 1e-9 else 0.0  # leaves 1 dB of room
    size = len(samples)
    out = array("d", (s * factor for s in samples))
    for i in range(min(fade, size)):
        out[size - 1 - i] *= i / fade
    return out


def to_wav(samples: array[float], rate: int = RATE) -> bytes:
    """16-bit mono."""
    pcm = array("h", (max(-32767, min(32767, round(s * 32767))) for s in samples))
    if pcm.itemsize != 2:  # pragma: no cover - every supported platform has 16-bit shorts
        raise RuntimeError("this platform has no 16-bit samples")
    if sys.byteorder == "big":  # pragma: no cover
        pcm.byteswap()
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(pcm.tobytes())
    return buffer.getvalue()


PRESETS: dict[str, Recipe] = {
    "coin": Recipe("square", 988, notes=((0.07, 5),), hold=0.10, release=0.26, punch=0.4, lowpass=9000),
    "jump": Recipe("square", 220, slide=15, hold=0.08, release=0.16, duty=0.35, lowpass=6000),
    "laser": Recipe("sawtooth", 1500, slide=-34, hold=0.05, release=0.17, lowpass=9000, punch=0.3),
    "explosion": Recipe("noise", 260, slide=-30, hold=0.14, release=0.95, punch=0.8, lowpass=5200,
                        lowpass_end=180, drive=0.45),
    "hit": Recipe("noise", 700, slide=-18, hold=0.02, release=0.13, punch=0.8, lowpass=6500, drive=0.2),
    "hurt": Recipe("sawtooth", 360, slide=-14, hold=0.05, release=0.19, noise=0.25, lowpass=3800),
    "powerup": Recipe("square", 330, notes=((0.08, 4), (0.16, 7), (0.24, 12), (0.32, 16)), hold=0.36,
                      release=0.28, duty=0.3, vibrato=0.25, lowpass=7000),
    "click": Recipe("triangle", 1400, slide=-8, attack=0.001, hold=0.008, release=0.03),
    "blip": Recipe("square", 620, hold=0.035, release=0.05, duty=0.25, lowpass=7000),
    "whoosh": Recipe("noise", 900, attack=0.14, hold=0.05, release=0.26, lowpass=900, lowpass_end=3400,
                     highpass=260),
    "sword": Recipe("noise", 2400, attack=0.03, hold=0.03, release=0.30, lowpass=9000, lowpass_end=2600,
                    highpass=1500),
    "footstep": Recipe("noise", 240, attack=0.002, hold=0.018, release=0.09, lowpass=950, punch=0.6),
    "door": Recipe("sawtooth", 74, slide=9, attack=0.05, hold=0.45, release=0.25, vibrato=1.6,
                   vibrato_speed=13, noise=0.28, lowpass=1300),
    "magic": Recipe("sine", 660, notes=((0.06, 7), (0.12, 12), (0.18, 19), (0.24, 24)), hold=0.30,
                    release=0.55, vibrato=0.4, vibrato_speed=9, echo=0.42, echo_time=0.11),
    "heal": Recipe("triangle", 523, notes=((0.10, 4), (0.20, 7), (0.30, 12)), attack=0.02, hold=0.36,
                   release=0.60, echo=0.35, echo_time=0.14, vibrato=0.12),
    "drop": Recipe("sine", 420, slide=22, hold=0.02, release=0.09, echo=0.2, echo_time=0.09),
    "alarm": Recipe("square", 740, notes=((0.25, -5), (0.50, 0), (0.75, -5)), hold=0.98, release=0.02,
                    duty=0.4, lowpass=5000, loop=True),
    "win": Recipe("square", 523, notes=((0.12, 4), (0.24, 7), (0.36, 12), (0.60, 7), (0.72, 12)), hold=0.95,
                  release=0.50, duty=0.3, lowpass=7000, echo=0.22),
    "lose": Recipe("triangle", 392, notes=((0.22, -1), (0.44, -3), (0.66, -8)), hold=0.80, release=0.60,
                   vibrato=0.3, lowpass=4000),
    "engine": Recipe("sawtooth", 62, attack=0.02, hold=1.75, release=0.02, noise=0.30, lowpass=700,
                     tremolo=0.35, tremolo_speed=24, loop=True),
    "rain": Recipe("noise", 7000, attack=0.02, hold=3.70, release=0.02, lowpass=6200, highpass=900, loop=True),
    "wind": Recipe("noise", 1500, attack=0.02, hold=4.70, release=0.02, lowpass=620, highpass=90, tremolo=0.55,
                   tremolo_speed=0.44, loop=True),
}  # fmt: skip


def varied(recipe: Recipe, seed: int) -> Recipe:
    """The same kind of sound with other numbers. Seed 1 is the preset itself."""
    if seed == 1:
        return recipe
    rng = random.Random(seed)

    def near(value: float, share: float) -> float:
        return value * (1 + rng.uniform(-share, share))

    return replace(
        recipe, seed=seed, pitch=near(recipe.pitch, 0.22), slide=near(recipe.slide, 0.30),
        hold=near(recipe.hold, 0.20), release=near(recipe.release, 0.30),
        duty=min(0.9, max(0.1, recipe.duty + rng.uniform(-0.15, 0.15))),
        lowpass=min(20_000.0, near(recipe.lowpass, 0.25)),
        noise=min(1.0, max(0.0, near(recipe.noise, 0.4))),
    )  # fmt: skip


def as_dict(recipe: Recipe) -> dict[str, Any]:
    return asdict(recipe)
