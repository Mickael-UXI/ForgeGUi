"""Instruments for the game's music. Each gives the samples of one note at a pitch."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from forge_studio.media import audio
from forge_studio.media.audio import RATE, Samples
from forge_studio.media.synth import Recipe, pluck, voice

Play = Callable[[float, float, np.random.Generator], Samples]  # pitch, seconds, chance


@dataclass(frozen=True)
class Instrument:
    play: Play
    volume: float
    low: int  # the MIDI notes where it sounds right
    high: int
    family: str


def _time(seconds: float) -> Samples:
    return np.arange(max(1, int(seconds * RATE))) / RATE


def _let_go(samples: Samples, seconds: float, release: float) -> Samples:
    """Held for ``seconds``, then fading out."""
    t = np.arange(len(samples)) / RATE
    fade = np.exp(-np.maximum(0, t - seconds) * 5 / release)
    return np.asarray(samples * (fade if samples.ndim == 1 else fade[:, None]))


def _struck(
    partials: tuple[tuple[float, float, float], ...], click: float = 0.0, dark: float = 0.0
) -> Play:
    """Something that is hit: partials of (times the pitch, loudness, seconds until it is gone)."""

    def play(pitch: float, seconds: float, rng: np.random.Generator) -> Samples:
        long = max(p[2] for p in partials) * min(1.6, max(0.35, (260 / pitch) ** 0.4))
        t = _time(min(6.0, seconds + 0.6, long * 1.2))
        out = np.zeros(len(t))
        for times, loud, ring in partials:
            if pitch * times < 16_000:
                gone = np.exp(-t * 6.9 / (ring * min(1.6, max(0.35, (260 / pitch) ** 0.4))))
                out += (
                    loud
                    / (1 + dark * pitch * times / 3000)
                    * gone
                    * np.sin(2 * np.pi * pitch * times * t)
                )
        if click:
            size = min(len(out), int(0.012 * RATE))
            out[:size] += rng.uniform(-1, 1, size) * np.linspace(click, 0, size)
        out *= np.minimum(1, t / 0.0015)
        return _let_go(out, seconds, 0.35)

    return play


def _piano(pitch: float, seconds: float, rng: np.random.Generator) -> Samples:
    ring = min(5.5, 4.2 * (260 / pitch) ** 0.45)
    t = _time(min(seconds + 0.35, ring))
    out = np.zeros((len(t), 2))
    for k in range(1, 15):
        f = pitch * k * math.sqrt(1 + 0.00035 * k * k)  # stiff strings: the high ones are sharp
        if f > 13_000:
            break
        loud = 1 / k**1.15 * math.exp(-f / 5200) * (0.35 if k % 7 == 0 else 1)
        gone = np.exp(-t * (1.3 + 0.55 * k) * 3 / ring)
        for side, tune in ((-0.45, 0.9997), (0.45, 1.0003)):
            out += audio.both(
                loud * gone * np.sin(2 * np.pi * f * tune * t + rng.uniform(0, 0.4)), side
            )
    size = min(len(t), int(0.02 * RATE))
    out[:size] += audio.both(
        audio.passing(rng.uniform(-1, 1, size), below=1800) * np.linspace(0.25, 0, size)
    )
    return _let_go(out * np.minimum(1, t / 0.002)[:, None], seconds, 0.3)


def _bowed(
    *,
    attack: float,
    bright: float,
    count: int,
    spread: float,
    vibrato: float = 0.0,
    release: float = 0.4,
    swell: float = 0.0,
) -> Play:
    """Many voices that are not quite together: strings, pads, brass."""

    def play(pitch: float, seconds: float, rng: np.random.Generator) -> Samples:
        t = _time(seconds + release)
        out = np.zeros((len(t), 2))
        shake = np.minimum(1, t / 0.5) * vibrato
        opening = min(1.0, attack * 4 + 0.05)
        for index in range(count):
            place = 0.0 if count == 1 else 2 * index / (count - 1) - 1
            tune = 2 ** ((place * spread + float(rng.uniform(-0.02, 0.02))) / 12)
            f = (
                pitch
                * tune
                * 2 ** (shake * np.sin(2 * np.pi * (5.1 + place * 0.4) * t + index) / 12)
            )
            turned = np.cumsum(f) / RATE + float(rng.random())
            voices = np.zeros(len(t))
            first = np.exp(2j * np.pi * turned)
            spin = np.ones(len(t), dtype=np.complex128)
            for k in range(1, 28):
                loud = math.exp(-pitch * k / bright) / k
                if pitch * k > 12_000 or loud < 0.0015:
                    break
                spin *= first  # the k-th partial, without another sine
                # Bright partials come later, like a bow or breath that grows.
                voices += spin.imag * loud * np.minimum(1, t / (opening * (1 + swell * k / 6)))
            out += audio.both(voices, place * 0.75)
        level = (
            np.minimum(1, t / attack) ** 1.2
            * np.clip((seconds + release - t) / release, 0, 1) ** 1.5
        )
        return out * level[:, None] / math.sqrt(count)

    return play


def _wind_pipe(*, breath: float, odd: bool, vibrato: float) -> Play:
    def play(pitch: float, seconds: float, rng: np.random.Generator) -> Samples:
        t = _time(seconds + 0.12)
        shake = np.clip((t - 0.25) / 0.4, 0, 1) * vibrato * np.sin(2 * np.pi * 5.3 * t)
        turned = np.cumsum(pitch * 2 ** (shake / 12)) / RATE
        parts = (
            ((1, 1.0), (3, 0.32), (5, 0.12), (7, 0.05))
            if odd
            else ((1, 1.0), (2, 0.28), (3, 0.10), (4, 0.04))
        )
        out = np.asarray(sum(loud * np.sin(2 * np.pi * turned * k) for k, loud in parts))
        air = audio.passing(
            rng.standard_normal(len(t)), below=min(12_000, pitch * 5), above=pitch * 1.5
        )
        chiff = np.exp(-t * 28) * 2.2 + 0.5
        level = np.minimum(1, t / 0.045) * np.clip((seconds + 0.12 - t) / 0.12, 0, 1)
        return np.asarray((out + air * breath * chiff) * level)

    return play


def _choir(pitch: float, seconds: float, rng: np.random.Generator) -> Samples:
    t = _time(seconds + 0.5)
    out = np.zeros((len(t), 2))
    for index in range(5):
        place = index / 2 - 1
        shake = 0.16 * np.sin(2 * np.pi * (4.6 + 0.35 * index) * t + index * 1.7)
        turned = np.cumsum(pitch * 2 ** ((place * 0.14 + shake) / 12)) / RATE
        singing = np.zeros(len(t))
        for k in range(1, 26):
            f = pitch * k
            if f > 5000:
                break
            loud = sum(g * math.exp(-(((f - at) / wide) ** 2)) for at, g, wide in ((700, 1.0, 230), (1180, 0.5, 260), (2700, 0.16, 420))) + 0.25 / k**2  # fmt: skip
            singing += loud * np.sin(2 * np.pi * (turned * k + rng.random()))
        out += audio.both(singing, place * 0.8)
    level = np.minimum(1, t / 0.28) * np.clip((seconds + 0.5 - t) / 0.5, 0, 1) ** 1.4
    return np.asarray(out * level[:, None] / 3)


def _string(
    *, soft: float, ring: float, drive: float = 0.0, body: float = 0.0, bright: float = 9000
) -> Play:
    def play(pitch: float, seconds: float, rng: np.random.Generator) -> Samples:
        size = max(1, int(min(seconds + 0.5, 5.0) * RATE))
        # Every string is a little different and plucked elsewhere.
        out = pluck(pitch, size, rng, soft=soft, ring=ring)
        if body:
            low = audio.passing(out, below=260, above=70)
            out = out + low * body
        if drive:
            power = pluck(pitch * 1.0015, size, rng, soft=soft, ring=ring)
            out = np.tanh((out + power) * (1 + drive * 14)) * 0.7
        out = audio.passing(out, below=bright)
        return _let_go(out, seconds, 0.25 if drive else 0.4)

    return play


def _synth(**settings: object) -> Play:
    base = Recipe(**settings)  # type: ignore[arg-type]

    def play(pitch: float, seconds: float, rng: np.random.Generator) -> Samples:
        from dataclasses import replace  # noqa: PLC0415 - one line

        hold = max(0.01, seconds - base.attack)
        keep = {"hold": hold, "pitch": pitch, "seed": int(rng.integers(1, 1 << 30))}
        if base.lowpass < 20_000:  # the filter follows the note a little
            follow = (pitch / 261.6) ** 0.35
            keep["lowpass"] = min(18_000.0, base.lowpass * follow)
            if base.lowpass_end is not None:
                keep["lowpass_end"] = min(18_000.0, base.lowpass_end * follow)
        return voice(replace(base, **keep))  # type: ignore[arg-type]

    return play


def _organ(pitch: float, seconds: float, rng: np.random.Generator) -> Samples:
    t = _time(seconds + 0.08)
    turning = 0.03 * np.sin(2 * np.pi * 6.4 * t)
    turned = np.cumsum(pitch * 2 ** (turning / 12)) / RATE
    bars = ((0.5, 0.5), (1, 1.0), (1.5, 0.45), (2, 0.6), (3, 0.35), (4, 0.3), (6, 0.12), (8, 0.14))
    out = np.asarray(sum(v * np.sin(2 * np.pi * turned * k) for k, v in bars if pitch * k < 14_000))
    level = np.minimum(1, t / 0.008) * np.clip((seconds + 0.08 - t) / 0.08, 0, 1)
    wide = 0.12 * np.sin(2 * np.pi * 6.4 * t)
    return np.stack([out * level * (1 + wide), out * level * (1 - wide)], axis=1)


INSTRUMENTS: dict[str, Instrument] = {
    "piano": Instrument(_piano, 0.119, 28, 96, "keys"),
    "electric_piano": Instrument(_synth(wave="fm", attack=0.003, release=0.5, fm_ratio=1, fm_depth=1.7, sub=0.1, tremolo=0.18, tremolo_speed=4.6), 0.21, 36, 88, "keys"),
    "organ": Instrument(_organ, 0.104, 36, 91, "keys"),
    "accordion": Instrument(_bowed(attack=0.05, bright=5200, count=3, spread=0.13, release=0.1), 0.148, 48, 88, "keys"),
    "harpsichord": Instrument(_string(soft=0.1, ring=0.994, bright=12_000), 0.872, 41, 88, "keys"),
    "strings": Instrument(_bowed(attack=0.16, bright=3600, count=5, spread=0.16, vibrato=0.10), 0.322, 36, 91, "orchestra"),
    "short_strings": Instrument(_bowed(attack=0.02, bright=4400, count=4, spread=0.12, release=0.14), 0.138, 36, 88, "orchestra"),
    "brass": Instrument(_bowed(attack=0.05, bright=3000, count=3, spread=0.09, release=0.16, swell=1.2), 0.181, 36, 79, "orchestra"),
    "flute": Instrument(_wind_pipe(breath=0.10, odd=False, vibrato=0.22), 0.14, 60, 96, "orchestra"),
    "clarinet": Instrument(_wind_pipe(breath=0.03, odd=True, vibrato=0.10), 0.142, 50, 88, "orchestra"),
    "pan_flute": Instrument(_wind_pipe(breath=0.30, odd=True, vibrato=0.15), 0.136, 60, 91, "orchestra"),
    "choir": Instrument(_choir, 0.188, 43, 84, "orchestra"),
    "harp": Instrument(_string(soft=0.75, ring=0.9975, bright=6500), 0.721, 36, 96, "orchestra"),
    "timpani": Instrument(_struck(((1, 1, 1.6), (1.5, 0.6, 1.0), (1.98, 0.4, 0.8), (2.44, 0.2, 0.5)), click=0.25), 0.319, 36, 60, "orchestra"),
    "guitar": Instrument(_string(soft=0.45, ring=0.9965, body=0.7), 0.601, 40, 84, "strings"),
    "electric_guitar": Instrument(_string(soft=0.25, ring=0.9985, drive=0.75, bright=4200), 0.172, 40, 86, "strings"),
    "ukulele": Instrument(_string(soft=0.5, ring=0.990, body=0.3), 1.006, 55, 88, "strings"),
    "bass": Instrument(_string(soft=0.8, ring=0.9975, body=0.9, bright=2200), 0.505, 28, 57, "bass"),
    "synth_bass": Instrument(_synth(wave="sawtooth", attack=0.004, release=0.08, sub=0.5, lowpass=1500, lowpass_end=420, resonance=0.35, drive=0.1), 0.227, 24, 57, "bass"),
    "sub_bass": Instrument(_synth(wave="sine", attack=0.004, release=0.18, slide=0.0, drive=0.12), 0.19, 24, 52, "bass"),
    "marimba": Instrument(_struck(((1, 1, 0.9), (3.93, 0.35, 0.25), (9.2, 0.10, 0.08)), click=0.12), 0.551, 45, 96, "mallets"),
    "kalimba": Instrument(_struck(((1, 1, 1.4), (5.4, 0.22, 0.22), (8.9, 0.06, 0.1)), click=0.16), 0.517, 53, 91, "mallets"),
    "bells": Instrument(_struck(((0.5, 0.25, 2.2), (1, 1, 2.6), (2.0, 0.55, 1.7), (3.01, 0.32, 1.1), (4.17, 0.2, 0.7), (5.43, 0.12, 0.5))), 0.313, 60, 103, "mallets"),
    "music_box": Instrument(_struck(((1, 1, 1.5), (3.0, 0.18, 0.5), (6.2, 0.14, 0.2)), click=0.08), 0.471, 65, 103, "mallets"),
    "steel_drum": Instrument(_struck(((1, 1, 0.8), (2, 0.7, 0.6), (3.01, 0.35, 0.3), (4.1, 0.2, 0.18)), click=0.06), 0.504, 53, 89, "mallets"),
    "lead": Instrument(_synth(wave="sawtooth", attack=0.008, release=0.14, unison=3, detune=0.16, lowpass=5200, resonance=0.15, vibrato=0.06), 0.183, 48, 96, "synths"),
    "pad": Instrument(_bowed(attack=0.45, bright=2300, count=7, spread=0.22, release=0.9), 0.563, 36, 88, "synths"),
    "pluck_synth": Instrument(_synth(wave="sawtooth", attack=0.002, release=0.22, unison=3, detune=0.12, lowpass=6500, lowpass_end=700), 0.196, 41, 96, "synths"),
    "cowbell_lead": Instrument(_synth(wave="square", attack=0.001, release=0.16, duty=0.42, highpass=420, lowpass=5600, drive=0.35), 0.117, 53, 89, "synths"),
    "pulse": Instrument(_synth(wave="square", attack=0.003, release=0.06, duty=0.25, lowpass=9000, vibrato=0.05), 0.112, 45, 100, "chip"),
    "square": Instrument(_synth(wave="square", attack=0.003, release=0.06, lowpass=8000), 0.104, 36, 96, "chip"),
    "triangle": Instrument(_synth(wave="triangle", attack=0.003, release=0.05), 0.197, 24, 84, "chip"),
}  # fmt: skip


def _kick(
    rng: np.random.Generator,
    *,
    pitch: float = 52,
    long: float = 0.34,
    click: float = 0.5,
    drive: float = 0.0,
) -> Samples:
    t = _time(long)
    f = pitch + 150 * np.exp(-t * 48)
    out = (
        np.sin(2 * np.pi * np.cumsum(f) / RATE)
        * np.exp(-t * 5.2 / long * 1.1)
        * np.minimum(1, t / 0.001)
    )
    size = int(0.006 * RATE)
    out[:size] += rng.uniform(-1, 1, size) * np.linspace(click, 0, size)
    out *= np.clip((long - t) / 0.02, 0, 1)
    return np.asarray(np.tanh(out * (1 + drive * 5)) if drive else out)


def _snare(
    rng: np.random.Generator, *, tone: float = 188, long: float = 0.24, bright: float = 9500
) -> Samples:
    t = _time(long)
    body = (np.sin(2 * np.pi * tone * t) + 0.6 * np.sin(2 * np.pi * tone * 1.78 * t)) * np.exp(
        -t * 26
    )
    wires = audio.passing(rng.standard_normal(len(t)), below=bright, above=1300) * np.exp(
        -t * 4.6 / long
    )
    return np.asarray(body * 0.7 + wires * 0.55) * np.minimum(1, t / 0.0008)


def _clap(rng: np.random.Generator) -> Samples:
    out = np.zeros(int(0.26 * RATE))
    for at in (0, 0.011, 0.021, 0.031):
        t = _time(0.03 if at < 0.03 else 0.22)
        audio.add(
            out,
            audio.passing(rng.standard_normal(len(t)), below=5200, above=900, order=3)
            * np.exp(-t * (150 if at < 0.03 else 21)),
            int(at * RATE),
            0.8,
        )
    return out


def _cymbal(rng: np.random.Generator, *, long: float, above: float, ping: float = 0.0) -> Samples:
    t = _time(long)
    metal = np.asarray(
        sum(
            np.sign(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)))
            for f in (3205, 4177, 5391, 6219, 7337, 8513)
        )
    )
    out = audio.passing(
        metal / 6 + rng.standard_normal(len(t)) * 0.6, above=above, order=3
    ) * np.exp(-t * 5.5 / long)
    if ping:
        out += ping * np.sin(2 * np.pi * 5100 * t) * np.exp(-t * 14)
    return np.asarray(out * np.minimum(1, t / 0.0007) * np.clip((long - t) / 0.01, 0, 1))


def _tom(rng: np.random.Generator, pitch: float, long: float = 0.34, skin: float = 0.12) -> Samples:
    t = _time(long)
    f = pitch * (1 + 0.55 * np.exp(-t * 26))
    out = np.sin(2 * np.pi * np.cumsum(f) / RATE) + 0.35 * np.sin(
        2 * np.pi * np.cumsum(f * 1.59) / RATE
    ) * np.exp(-t * 16)
    out = out * np.exp(-t * 4.8 / long) * np.minimum(1, t / 0.001)
    size = int(0.014 * RATE)
    out[:size] += audio.passing(rng.standard_normal(size), below=3800) * np.linspace(
        skin * 3, 0, size
    )
    return np.asarray(out)


def _shake(rng: np.random.Generator, long: float = 0.075) -> Samples:
    t = _time(long)
    return np.asarray(
        audio.passing(rng.standard_normal(len(t)), above=5200, order=3)
        * np.sin(np.pi * np.minimum(1, t / long)) ** 1.5
    )


DRUMS: dict[str, tuple[Callable[[np.random.Generator], Samples], float, float]] = {
    # how it is made, volume, place between left and right
    "kick": (_kick, 0.95, 0.0), "deep_kick": (lambda g: _kick(g, pitch=43, long=0.75, click=0.35, drive=0.35), 0.85, 0.0),
    "soft_kick": (lambda g: _kick(g, pitch=50, long=0.26, click=0.12), 0.8, 0.0),
    "snare": (_snare, 0.62, 0.0), "soft_snare": (lambda g: _snare(g, tone=172, long=0.17, bright=5200), 0.46, 0.0),
    "clap": (_clap, 0.6, 0.0), "rim": (lambda g: voice(Recipe("metal", 820, attack=0.0004, hold=0.004, release=0.06)), 0.4, 0.15),
    "hat": (lambda g: _cymbal(g, long=0.06, above=6800), 0.26, 0.28), "open_hat": (lambda g: _cymbal(g, long=0.34, above=6200), 0.24, 0.28),
    "ride": (lambda g: _cymbal(g, long=0.9, above=5200, ping=0.5), 0.2, -0.35), "crash": (lambda g: _cymbal(g, long=1.9, above=3600), 0.36, -0.25),
    "shaker": (_shake, 0.24, -0.3), "low_tom": (lambda g: _tom(g, 86, 0.42), 0.7, 0.35), "tom": (lambda g: _tom(g, 124), 0.64, 0.0),
    "high_tom": (lambda g: _tom(g, 172, 0.28), 0.6, -0.35), "taiko": (lambda g: _tom(g, 58, 0.95, 0.4), 0.95, 0.0),
    "conga": (lambda g: _tom(g, 205, 0.22, 0.25), 0.5, 0.25), "high_conga": (lambda g: _tom(g, 312, 0.16, 0.3), 0.46, -0.2),
    "cowbell": (lambda g: voice(Recipe("square", 587, attack=0.0005, hold=0.02, release=0.18, highpass=500, lowpass=4200)), 0.26, 0.2),
    "zabumba": (lambda g: _tom(g, 64, 0.5, 0.2), 0.9, 0.0), "zabumba_rim": (lambda g: _tom(g, 340, 0.07, 0.9), 0.42, 0.1),
    "iron_triangle": (lambda g: _struck(((1, 1, 0.5), (2.31, 0.5, 0.4), (3.9, 0.3, 0.3)))(2900, 0.5, g), 0.16, -0.25),
    "iron_triangle_closed": (lambda g: _struck(((1, 1, 0.07), (2.31, 0.5, 0.05)))(2900, 0.06, g), 0.16, -0.25),
    "surdo": (lambda g: _tom(g, 56, 0.6, 0.1), 0.9, 0.0), "tamborim": (lambda g: _tom(g, 520, 0.06, 0.9), 0.4, -0.2),
    "pandeiro": (lambda g: _shake(g, 0.06) + 0.4 * _cymbal(g, long=0.06, above=5600), 0.3, 0.25),
}  # fmt: skip


def pitch_of(midi: float) -> float:
    return float(440 * 2 ** ((midi - 69) / 12))
