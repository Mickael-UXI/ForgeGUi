"""Scores: tracks of notes, a short way to write them, and turning them into sound.

A part is written as text, one event after the other: ``C4:1 E4:.5 R:.5 | [C4 E4 G4]:2 (Am7):4``.
The number after the colon is the length in beats and stays in force until another one comes.
Drums are written as steps: ``x...o...x...o...``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

import numpy as np

from forge_studio.media import audio
from forge_studio.media.audio import RATE, Samples
from forge_studio.media.instruments import DRUMS, INSTRUMENTS, pitch_of

_STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_BEND = {"": 0, "#": 1, "b": -1}
CHORDS: dict[str, tuple[int, ...]] = {
    "": (0, 4, 7), "maj": (0, 4, 7), "m": (0, 3, 7), "dim": (0, 3, 6), "aug": (0, 4, 8), "5": (0, 7, 12),
    "sus2": (0, 2, 7), "sus4": (0, 5, 7), "6": (0, 4, 7, 9), "m6": (0, 3, 7, 9), "7": (0, 4, 7, 10),
    "maj7": (0, 4, 7, 11), "m7": (0, 3, 7, 10), "m7b5": (0, 3, 6, 10), "dim7": (0, 3, 6, 9),
    "9": (0, 4, 10, 14), "m9": (0, 3, 10, 14), "maj9": (0, 4, 11, 14), "add9": (0, 4, 7, 14), "7sus4": (0, 5, 7, 10),
}  # fmt: skip
_NOTE = re.compile(r"([A-G])([#b]?)(-?\d)")
_CHORD = re.compile(r"([A-G])([#b]?)([a-z0-9]*)(?:/([A-G])([#b]?))?")
_EVENT = re.compile(r"(\[[^\]]*\]|\([^)]*\)|[A-GR][#b]?-?\d?)(?::([0-9./]+))?([!?~]*)")


class BadScore(ValueError):
    """Something in the text cannot be read. The message says what and where."""


@dataclass(frozen=True)
class Note:
    at: float  # beats
    long: float
    midi: int
    loud: float = 0.8


@dataclass(frozen=True)
class Hit:
    at: float
    drum: str
    loud: float = 0.8


@dataclass(frozen=True)
class Track:
    name: str
    instrument: str  # of INSTRUMENTS, or "drums"
    stem: str
    notes: tuple[Note, ...] = ()
    hits: tuple[Hit, ...] = ()
    volume: float = 1.0
    pan: float = 0.0
    space: float = 0.2  # how much of the room


@dataclass(frozen=True)
class Song:
    tempo: float
    beats: int  # in a bar
    bars: int
    tracks: tuple[Track, ...]
    loop: bool = True
    swing: float = 0.0  # 0 even, 1 the second half of a pair comes as late as in a triplet
    swing_unit: float = 0.5  # beats of what is swung
    loose: float = 0.0  # how little the players care, in 1/100 beat
    space: str = "studio"
    duck: float = 0.0  # how much the kick pushes everything else aside
    dust: float = 0.0  # old-record noise
    dark: float | None = None  # a lowpass over all
    seed: int = 1
    sections: tuple[tuple[str, int, int], ...] = field(default=())  # name, first bar, bars
    balance: tuple[tuple[str, float], ...] = ()  # stem and its loudness in dB below the melody

    @property
    def seconds(self) -> float:
        return self.bars * self.beats * 60 / self.tempo


# --- reading ------------------------------------------------------------------------------------


def midi_of(text: str) -> int:
    found = _NOTE.fullmatch(text.strip())
    if not found:
        raise BadScore(f"'{text}' is not a note; write it like C4, F#3 or Bb5")
    letter, bend, octave = found.groups()
    midi = 12 * (int(octave) + 1) + _STEPS[letter] + _BEND[bend]
    if not 12 <= midi <= 120:
        raise BadScore(f"'{text}' is outside of what can be heard well (C0 to C9)")
    return midi


def chord_of(text: str, *, around: int = 60) -> list[int]:
    """The notes of a chord symbol, near middle C."""
    found = _CHORD.fullmatch(text.strip())
    if not found or found.group(3) not in CHORDS:
        raise BadScore(
            f"'({text})' is not a chord it knows; it knows a root with one of: "
            + ", ".join(k or "nothing" for k in CHORDS)
        )
    root = _STEPS[found.group(1)] + _BEND[found.group(2)]
    base = around - 12 + (root - around) % 12
    notes = [base + step for step in CHORDS[found.group(3)]]
    if found.group(4):
        low = _STEPS[found.group(4)] + _BEND[found.group(5)]
        notes.insert(0, base - 12 + (low - base) % 12)
    return notes


def _length(text: str) -> float:
    try:
        if "/" in text:
            over, under = text.split("/")
            value = float(over or 1) / float(under)
        else:
            value = float(text)
    except (ValueError, ZeroDivisionError):
        raise BadScore(f"':{text}' is not a length in beats, such as :1, :.5 or :1/3") from None
    if not 0.05 <= value <= 64:
        raise BadScore(f"':{text}' is out of range; lengths go from 0.05 to 64 beats")
    return value


def read_part(text: str, *, octave: int = 0) -> tuple[list[Note], float]:
    """The notes of a written part and how many beats it takes."""
    at, long, notes, rest = 0.0, 1.0, [], text.replace("|", " ")
    where = 0
    while True:
        while where < len(rest) and rest[where].isspace():
            where += 1
        if where >= len(rest):
            break
        found = _EVENT.match(rest, where)
        after = rest[found.end()] if found and found.end() < len(rest) else " "
        if not found or not after.isspace():
            raise BadScore(f"cannot read '{rest[where : where + 14].split(' ')[0]}' in the part")
        what, length, marks = found.groups()
        where = found.end()
        long = _length(length) if length else long
        # ! louder, ? softer, ~ short
        loud = min(1.0, 0.8 + 0.18 * marks.count("!") - 0.25 * marks.count("?"))
        sounds = long * (0.45 if "~" in marks else 1.0)
        if what.startswith("["):
            pitches = [midi_of(n) for n in what[1:-1].split()]
        elif what.startswith("("):
            pitches = chord_of(what[1:-1])
        elif what == "R":
            pitches = []
        else:
            pitches = [midi_of(what)]
        notes += [Note(at, sounds, p + 12 * octave, max(0.2, loud)) for p in pitches]
        at += long
    return notes, at


def read_steps(drum: str, text: str, beats: float) -> list[Hit]:
    """``x`` a hit, ``X`` a hard one, ``o`` a soft one, ``.`` or ``-`` nothing. Repeats to fill."""
    steps = text.replace("|", "").replace(" ", "")
    if drum not in DRUMS:
        raise BadScore(f"'{drum}' is not a drum; it knows " + ", ".join(sorted(DRUMS)))
    if not steps or set(steps) - set("xXo.-"):
        raise BadScore(f"the steps of '{drum}' may only have x, X, o, . and -")
    loud = {"x": 0.8, "X": 1.0, "o": 0.42}
    count = round(beats * 4)
    return [
        Hit(i / 4, drum, loud[steps[i % len(steps)]]) for i in range(count) if steps[i % len(steps)] in loud
    ]  # fmt: skip


# --- sounding -----------------------------------------------------------------------------------


def _times(song: Song, beat: float, rng: np.random.Generator) -> float:
    """When a beat of the score is heard, in seconds."""
    if song.swing:
        pair = song.swing_unit * 2
        part = beat % pair
        half = song.swing_unit * (1 + song.swing / 3)
        # The first half of the pair gets longer, the second shorter.
        beat = beat - part + (
            part / song.swing_unit * half if part < song.swing_unit
            else half + (part - song.swing_unit) / song.swing_unit * (pair - half)
        )  # fmt: skip
    if song.loose:
        beat += float(rng.normal(0, song.loose / 100))
    return max(0.0, beat) * 60 / song.tempo


def _track(song: Song, track: Track, size: int, index: int) -> Samples:
    rng = audio.generator(song.seed * 1009 + index)
    out = np.zeros((size, 2))
    kept: dict[tuple[object, ...], Samples] = {}
    if track.instrument == "drums":
        for hit in track.hits:
            make, volume, pan = DRUMS[hit.drum]
            # Three takes of every drum: the same sample twice in a row sounds like a machine.
            take = int(rng.integers(3)) if song.loose else 0
            key = (hit.drum, take)
            if key not in kept:
                made = make(audio.generator(len(hit.drum) * 131 + take))
                kept[key] = audio.both(made / max(audio.peak_of(made), 1e-9), pan)
            at = int(_times(song, hit.at, rng) * RATE)
            audio.add(out, kept[key], at, volume * hit.loud, wrap=song.loop)
    else:
        instrument = INSTRUMENTS[track.instrument]
        for note in track.notes:
            start = _times(song, note.at, rng)
            long = round(max(0.04, note.long * 60 / song.tempo), 2)
            tone = (note.midi, long)
            if tone not in kept:
                seconds = min(long, 20.0)
                kept[tone] = audio.both(
                    instrument.play(pitch_of(note.midi), seconds, audio.generator(note.midi))
                )
            loud = instrument.volume * note.loud**1.4
            audio.add(out, kept[tone], int(start * RATE), loud, wrap=song.loop)
    return audio.both(out, track.pan) * track.volume


def _pushed(song: Song, size: int) -> Samples:
    """1, and less just after every kick."""
    level = np.ones(size)
    dip = 1 - song.duck * np.exp(-np.arange(int(0.32 * RATE)) / RATE * 13)
    for track in song.tracks:
        for hit in track.hits:
            if hit.drum in ("kick", "deep_kick"):
                at = int(hit.at * 60 / song.tempo * RATE) % size
                part = dip[: size - at]
                level[at : at + len(part)] = np.minimum(level[at : at + len(part)], part)
    return level[:, None]


def render(song: Song, *, goal: float = -16.0) -> tuple[Samples, dict[str, Samples]]:
    """The mix, and its stems. The stems added up are the mix before the limiter."""
    body = round(song.seconds * RATE)
    size = body if song.loop else body + int(2.5 * RATE)
    stems: dict[str, Samples] = {}
    level = _pushed(song, size) if song.duck else None
    for index, track in enumerate(song.tracks):
        if not track.notes and not track.hits:
            continue
        made = _track(song, track, size, index)
        if level is not None and track.stem != "drums":
            made = made * level
        wet = audio.in_space(made, song.space, track.space, wrap=song.loop) if track.space else made
        whole = stems.setdefault(track.stem, np.zeros((size, 2)))
        part = min(size, len(wet))
        whole[:part] += wet[:part]
    if "melody" in stems and song.balance:
        lead = audio.loudness(stems["melody"])
        for name, below in song.balance:
            if name in stems and (now := audio.loudness(stems[name])) > -69:
                stems[name] = stems[name] * 10 ** ((lead + below - now) / 20)
    if song.dust:
        rng = audio.generator(song.seed + 77)
        crackle = np.zeros((size, 2))
        for _ in range(int(song.seconds * 9)):
            at = int(rng.integers(size - 40))
            crackle[at : at + 14] += rng.uniform(-1, 1, (14, 2)) * float(rng.uniform(0.02, 0.35))
        hiss = audio.passing(rng.standard_normal((size, 2)), below=5200, above=300, wrap=True)
        stems["texture"] = (crackle * 0.5 + hiss * 0.010) * song.dust
    if song.dark:
        stems = {k: audio.passing(v, below=song.dark, wrap=song.loop) for k, v in stems.items()}
    mix = np.asarray(sum(stems.values(), np.zeros((size, 2))))
    now = audio.loudness(mix)
    gain = 10 ** ((goal - now) / 20) if now > -69 else 1.0
    stems = {name: made * gain for name, made in stems.items()}
    mix = audio.limited(mix * gain, wrap=song.loop)
    if not song.loop:
        mix = audio.trimmed(mix)
        stems = {name: made[: len(mix)] for name, made in stems.items()}
    return mix, stems


def moved(track: Track, beats: float) -> Track:
    """The same later."""
    return replace(
        track, notes=tuple(replace(n, at=n.at + beats) for n in track.notes),
        hits=tuple(replace(h, at=h.at + beats) for h in track.hits),
    )  # fmt: skip
