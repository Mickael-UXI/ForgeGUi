"""Short looping tunes: chords, a bass, a melody and drums, composed from a seed."""

from __future__ import annotations

import random
from array import array
from dataclasses import dataclass

from forge_studio.media.synth import RATE, Recipe, normalise, render

KEYS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
MAJOR, MINOR = (0, 2, 4, 5, 7, 9, 11), (0, 2, 3, 5, 7, 8, 10)


@dataclass(frozen=True)
class Mood:
    scale: tuple[int, ...]
    tempo: int
    chords: tuple[tuple[int, ...], ...]  # degrees, one per bar
    lead: str
    duty: float
    density: float  # how often the melody moves
    drums: str  # 16 steps: x kick, o snare, - hat
    warmth: float  # lowpass of the lead


MOODS: dict[str, Mood] = {
    "adventure": Mood(MAJOR, 128, ((0, 4, 5, 3), (0, 3, 4, 0), (5, 3, 0, 4)), "square", 0.30, 0.72,
                      "x-- o-x- x--o-x-".replace(" ", "-"), 5200),
    "happy": Mood(MAJOR, 144, ((0, 3, 4, 3), (0, 5, 3, 4)), "square", 0.25, 0.80, "x-o-x-o-x-o-x-oo", 6500),
    "calm": Mood(MAJOR, 82, ((0, 5, 3, 4), (3, 0, 3, 4)), "triangle", 0.5, 0.42, "....-.......-...", 3200),
    "battle": Mood(MINOR, 164, ((0, 5, 6, 0), (0, 0, 5, 6)), "sawtooth", 0.5, 0.86, "x-xoo-x-x-xoo-xx", 4600),
    "mystery": Mood(MINOR, 96, ((0, 5, 0, 6), (0, 3, 0, 4)), "sine", 0.5, 0.40, "x.......-...x...", 3000),
    "sad": Mood(MINOR, 72, ((0, 5, 2, 6), (5, 6, 0, 0)), "triangle", 0.5, 0.45, "................", 2800),
}  # fmt: skip


def _pitch(root: float, scale: tuple[int, ...], degree: int) -> float:
    octave, step = divmod(degree, len(scale))
    return root * 2 ** ((octave * 12 + scale[step]) / 12)


def _mix(track: array[float], note: array[float], at: int, volume: float) -> None:
    size = len(track)
    for i, value in enumerate(note):
        track[(at + i) % size] += value * volume  # what rings past the end is heard at the start


def compose(
    mood: str, *, key: str = "C", tempo: int | None = None, bars: int = 8, seed: int = 1,
    drums: bool = True, volume: float = 0.8,
) -> array[float]:  # fmt: skip
    plan, rng = MOODS[mood], random.Random(seed)
    step = 60 / (tempo or plan.tempo) / 4  # a sixteenth
    size = round(bars * 16 * step * RATE)
    track = array("d", bytes(8 * size))
    root = 261.63 * 2 ** (KEYS.index(key) / 12)
    made: dict[tuple[str, float, float], array[float]] = {}

    def note(voice: str, pitch: float, length: float) -> array[float]:
        known = made.get((voice, pitch, length))
        if known is None:
            recipe = {
                "lead": Recipe(plan.lead, pitch, duty=plan.duty, attack=0.008, hold=length * 0.55,
                               release=length * 0.7, vibrato=0.08, lowpass=plan.warmth),
                "pad": Recipe("triangle", pitch, attack=0.04, hold=length * 0.7, release=length * 0.35,
                              lowpass=2200),
                "bass": Recipe("triangle", pitch, attack=0.005, hold=length * 0.6, release=length * 0.4,
                               lowpass=900),
                "kick": Recipe("sine", 150, slide=-30, attack=0.001, hold=0.03, release=0.14),
                "snare": Recipe("noise", 2600, attack=0.001, hold=0.015, release=0.11, highpass=700),
                "hat": Recipe("noise", 9000, attack=0.001, hold=0.004, release=0.035, highpass=5000),
            }[voice]  # fmt: skip
            known = made[(voice, pitch, length)] = render(recipe)
        return known

    progression = rng.choice(plan.chords)
    # A phrase of two bars that comes back, so that the ear finds a tune.
    phrase: list[tuple[int, int, int]] = []
    at, degree = 0, rng.choice((0, 2, 4))
    while at < 32:
        length = rng.choice((2, 2, 2, 4, 4, 6)) if plan.density > 0.6 else rng.choice((4, 4, 6, 8))
        length = min(length, 32 - at)
        if rng.random() < plan.density or at % 16 == 0:
            phrase.append((at, degree, length))
            degree = max(-2, min(9, degree + rng.choice((-2, -1, -1, 1, 1, 2, 3))))
        at += length

    for bar in range(bars):
        chord = progression[bar % len(progression)]
        start = bar * 16
        for tone in (0, 2, 4):
            pitch = _pitch(root / 2, plan.scale, chord + tone)
            _mix(track, note("pad", pitch, 16 * step), round(start * step * RATE), 0.13)
        for beat in (0, 6, 8, 14) if plan.density > 0.6 else (0, 8):
            pitch = _pitch(root / 4, plan.scale, chord)
            _mix(track, note("bass", pitch, 4 * step), round((start + beat) * step * RATE), 0.34)
        for begin, tone, length in phrase:
            if begin // 16 != bar % 2:
                continue
            lift = 1 if (bar // 2) % 4 == 3 else 0  # the last turn ends a little higher
            pitch = _pitch(root, plan.scale, chord % 7 // 2 * 2 + tone + lift)
            where = start + begin % 16
            _mix(track, note("lead", pitch, length * step), round(where * step * RATE), 0.26)
        if drums:
            for index, mark in enumerate(plan.drums[:16]):
                where = round((start + index) * step * RATE)
                for sign, voice, loud in (
                    ("x", "kick", 0.42),
                    ("o", "snare", 0.20),
                    ("-", "hat", 0.07),
                ):
                    if mark == sign:
                        _mix(track, note(voice, 0, 0), where, loud)
    return normalise(track, volume)
