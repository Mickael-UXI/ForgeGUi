"""Tunes that are composed from a seed: harmony, melody with motifs, bass, drums and a form."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from forge_studio.media.instruments import INSTRUMENTS
from forge_studio.media.score import Hit, Note, Song, Track, read_steps

KEYS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
SCALES: dict[str, tuple[int, ...]] = {
    "major": (0, 2, 4, 5, 7, 9, 11), "minor": (0, 2, 3, 5, 7, 8, 10), "harmonic_minor": (0, 2, 3, 5, 7, 8, 11),
    "dorian": (0, 2, 3, 5, 7, 9, 10), "phrygian": (0, 1, 3, 5, 7, 8, 10), "lydian": (0, 2, 4, 6, 7, 9, 11),
    "mixolydian": (0, 2, 4, 5, 7, 9, 10),
}  # fmt: skip


@dataclass(frozen=True)
class Mood:
    scale: str
    tempo: int
    energy: float  # 0 still, 1 wild
    verse: tuple[tuple[int, ...], ...]  # degrees of the scale, one chord per bar
    chorus: tuple[tuple[int, ...], ...]
    style: str  # what suits it when nothing else is asked for


MOODS: dict[str, Mood] = {
    "adventure": Mood("major", 124, 0.70, ((0, 4, 5, 3), (0, 3, 0, 4)), ((3, 4, 5, 4), (5, 3, 0, 4)), "orchestral"),
    "heroic": Mood("mixolydian", 116, 0.80, ((0, 6, 3, 0), (0, 3, 6, 0)), ((3, 6, 0, 0), (5, 6, 0, 4)), "orchestral"),
    "happy": Mood("major", 138, 0.75, ((0, 3, 4, 3), (0, 5, 3, 4)), ((3, 4, 0, 5), (0, 4, 3, 4)), "chiptune"),
    "calm": Mood("major", 78, 0.30, ((0, 5, 3, 4), (0, 2, 3, 3)), ((3, 0, 3, 4), (5, 2, 3, 0)), "ambient"),
    "battle": Mood("minor", 152, 0.92, ((0, 5, 6, 0), (0, 0, 5, 6)), ((5, 6, 0, 0), (3, 5, 4, 4)), "rock"),
    "boss": Mood("harmonic_minor", 144, 1.00, ((0, 0, 5, 4), (0, 1, 0, 4)), ((3, 5, 0, 4), (5, 4, 0, 4)), "orchestral"),
    "mystery": Mood("dorian", 92, 0.35, ((0, 3, 0, 3), (0, 1, 0, 3)), ((2, 3, 0, 6), (6, 3, 0, 0)), "ambient"),
    "horror": Mood("phrygian", 66, 0.20, ((0, 1, 0, 1), (0, 0, 1, 0)), ((5, 1, 0, 1), (3, 1, 0, 0)), "ambient"),
    "sad": Mood("minor", 72, 0.30, ((0, 5, 2, 6), (0, 3, 5, 4)), ((5, 6, 0, 0), (3, 0, 5, 4)), "piano"),
    "victory": Mood("major", 132, 0.85, ((0, 3, 4, 0), (0, 4, 5, 4)), ((3, 4, 0, 0), (3, 4, 5, 4)), "orchestral"),
    "shop": Mood("major", 104, 0.50, ((0, 5, 1, 4), (0, 3, 1, 4)), ((3, 2, 1, 4), (3, 4, 2, 5)), "lofi"),
    "village": Mood("major", 100, 0.48, ((0, 3, 0, 4), (0, 4, 3, 0)), ((3, 0, 3, 4), (5, 3, 0, 4)), "folk"),
    "puzzle": Mood("lydian", 96, 0.40, ((0, 1, 0, 1), (0, 4, 1, 0)), ((4, 1, 5, 1), (5, 1, 0, 4)), "music_box"),
    "party": Mood("mixolydian", 126, 0.90, ((0, 3, 0, 4), (0, 6, 3, 0)), ((3, 0, 4, 0), (3, 6, 0, 0)), "forro"),
    "chase": Mood("minor", 168, 0.95, ((0, 0, 3, 4), (0, 6, 5, 4)), ((3, 4, 5, 4), (5, 6, 0, 0)), "synthwave"),
}  # fmt: skip


@dataclass(frozen=True)
class Style:
    lead: str
    second: str  # takes the melody in the other part
    chords: str
    pad: str | None
    bass: str
    comping: str  # how chords are played
    bassline: str
    groove: dict[str, str]
    chorus_groove: dict[str, str]
    tempo: float = 1.0  # times the mood's
    limits: tuple[int, int] = (50, 200)
    swing: float = 0.0
    swing_unit: float = 0.5
    loose: float = 0.0
    space: str = "studio"
    room: float = 0.18
    duck: float = 0.0
    dust: float = 0.0
    dark: float | None = None
    seventh: bool = False
    volumes: dict[str, float] = field(default_factory=dict)  # within a stem
    balance: dict[str, float] = field(default_factory=dict)  # stems, in dB below the melody


STYLES: dict[str, Style] = {
    "chiptune": Style(
        "pulse", "square", "pulse", None, "triangle", "arpeggio", "octaves",
        {"kick": "x.......x.x.....", "snare": "....x.......x...", "hat": "x.x.x.x.x.x.x.x."},
        {"kick": "x...x...x...x...", "snare": "....x.......x..o", "hat": "xoxoxoxoxoxoxoxo"},
        space="room", room=0.06,
    ),
    "orchestral": Style(
        "brass", "strings", "short_strings", "strings", "strings", "ostinato", "long",
        {"taiko": "X.....x.X.......", "low_tom": "..........x.x.x."},
        {"taiko": "X..x..x.X..x..x.", "snare": "x.ox.ox.x.oxxxxx", "crash": "x" + "." * 63},
        loose=0.8, space="hall", room=0.42, volumes={"pad": 0.8}, balance={"drums": -3, "chords": -4},
    ),
    "lofi": Style(
        "electric_piano", "kalimba", "electric_piano", "pad", "bass", "lazy", "walk",
        {"soft_kick": "x.....x...x.....", "soft_snare": "....x.......x...", "hat": "x.x.xox.x.x.x.xo"},
        {"soft_kick": "x..x..x...x.....", "soft_snare": "....x..o....x...", "hat": "x.xoxox.x.xox.xo", "rim": "..........x....."},
        tempo=0.8, limits=(64, 96), swing=0.55, swing_unit=0.25, loose=1.6, space="room", room=0.2, dust=0.7, dark=6500, seventh=True, balance={"drums": -5, "chords": -3},
    ),
    "synthwave": Style(
        "lead", "pluck_synth", "pluck_synth", "pad", "synth_bass", "arpeggio", "eighths",
        {"kick": "x...x...x...x...", "snare": "....x.......x...", "hat": "..x...x...x...x."},
        {"kick": "x...x...x...x...", "snare": "....x.......x...", "hat": "x.xxx.xxx.xxx.xx", "clap": "....x.......x...", "tom": "..............xx"},
        tempo=0.92, limits=(84, 150), space="hall", room=0.26, duck=0.45,
    ),
    "ambient": Style(
        "bells", "flute", "harp", "pad", "sub_bass", "sparse", "long",
        {}, {"shaker": "..o...o...o...o."},
        tempo=0.85, limits=(50, 100), loose=1.5, space="cathedral", room=0.6, seventh=True, volumes={"pad": 1.25}, balance={"chords": -1.5, "drums": -18},
    ),
    "rock": Style(
        "electric_guitar", "lead", "electric_guitar", None, "bass", "power", "eighths",
        {"kick": "x..x..x.x..x....", "snare": "....x.......x...", "hat": "x.x.x.x.x.x.x.x."},
        {"kick": "x.x...x.x.x...x.", "snare": "....X.......X..x", "ride": "x.x.x.x.x.x.x.x.", "crash": "x" + "." * 63},
        loose=0.7, space="room", room=0.16, balance={"drums": -1.5, "chords": -4},
    ),
    "folk": Style(
        "flute", "pan_flute", "guitar", None, "bass", "strum", "roots",
        {"shaker": "x.xox.xox.xox.xo", "conga": "x.....x...x....."},
        {"shaker": "x.xox.xox.xox.xo", "conga": "x..x..x...x..x..", "high_conga": "....x..x....x..."},
        loose=1.2, space="room", room=0.25,
    ),
    "forro": Style(
        "accordion", "accordion", "accordion", None, "bass", "offbeat", "baiao",
        {"zabumba": "x..x....x..x....", "zabumba_rim": "......x.......x.", "iron_triangle_closed": "xx.xxx.xxx.xxx.x", "iron_triangle": "..x...x...x...x."},
        {"zabumba": "X..x..x.X..x..x.", "zabumba_rim": "....x.....x...x.", "iron_triangle_closed": "xx.xxx.xxx.xxx.x", "iron_triangle": "..x...x...x...x.", "pandeiro": "xoxoxoxoxoxoxoxo"},
        tempo=0.95, limits=(92, 140), swing=0.18, swing_unit=0.25, loose=0.8, space="room", room=0.16, balance={"drums": -3, "chords": -8},
    ),
    "samba": Style(
        "flute", "clarinet", "ukulele", None, "bass", "syncopated", "samba",
        {"surdo": "....X.......X...", "pandeiro": "x.oxx.oxx.oxx.ox", "tamborim": "x.x.xx.x.x.x.xx."},
        {"surdo": "o...X..xo...X...", "pandeiro": "xooxxooxxooxxoox", "tamborim": "x.x.xx.x.x.x.xx.", "shaker": "xoxoxoxoxoxoxoxo"},
        tempo=0.88, limits=(84, 130), swing=0.22, swing_unit=0.25, loose=0.9, space="room", room=0.16, seventh=True,
    ),
    "phonk": Style(
        "cowbell_lead", "cowbell_lead", "pad", "choir", "sub_bass", "long", "slides",
        {"deep_kick": "x.....x...x.....", "clap": "....x.......x...", "hat": "x.x.x.xxx.x.x.x."},
        {"deep_kick": "x..x..x...x..x..", "clap": "....X.......X...", "hat": "x.xxx.x.x.xxxxxx", "open_hat": "..............x."},
        limits=(120, 160), space="room", room=0.18, duck=0.35, balance={"drums": -1, "bass": 0, "chords": -11},
    ),
    "house": Style(
        "pluck_synth", "lead", "piano", "pad", "synth_bass", "offbeat", "offbeat",
        {"kick": "x...x...x...x...", "open_hat": "..x...x...x...x.", "clap": "....x.......x..."},
        {"kick": "x...x...x...x...", "open_hat": "..x...x...x...x.", "clap": "....x.......x...", "hat": "xoxoxoxoxoxoxoxo", "shaker": "oxoxoxoxoxoxoxox"},
        limits=(118, 130), space="hall", room=0.2, duck=0.6, seventh=True, balance={"drums": -1, "bass": -2},
    ),
    "piano": Style(
        "piano", "strings", "piano", "strings", "piano", "broken", "long",
        {}, {}, loose=1.4, space="hall", room=0.36, volumes={"pad": 0.55},
    ),
    "music_box": Style(
        "music_box", "marimba", "marimba", None, "marimba", "broken", "roots",
        {}, {"shaker": "..o...o...o...o."}, loose=1.0, space="studio", room=0.3, balance={"chords": -7, "drums": -16},
    ),
}  # fmt: skip

# Rhythms of a bar in sixteenths: lengths, a minus is a rest.
_QUIET = ((8, 8), (12, 4), (6, 2, 8), (16,), (4, 4, 8), (-4, 12))
_MIDDLE = ((4, 4, 4, 4), (6, 2, 4, 4), (4, 2, 2, 8), (6, 6, 4), (8, 4, 2, 2), (-2, 2, 4, 8))
_BUSY = (
    (2, 2, 4, 2, 2, 4),
    (3, 3, 2, 4, 4),
    (2, 2, 2, 2, 4, 4),
    (4, 2, 2, 2, 2, 4),
    (3, 3, 4, 2, 4),
    (6, 2, 2, 2, 4),
)

FORMS: dict[str, dict[int, str]] = {
    # letters: i start, a verse, b chorus, c something else, e end. Four bars each.
    "loop": {4: "a", 8: "ab", 16: "aaba", 24: "aabaca", 32: "aabbacba"},
    "full": {8: "ie", 16: "iabe", 24: "iaabbe", 32: "iaabacbe", 48: "iaabbaacbbbe"},
}


def _cells(energy: float) -> tuple[tuple[int, ...], ...]:
    return _QUIET if energy < 0.36 else _MIDDLE if energy < 0.68 else _BUSY + _MIDDLE[:3]


class _Composer:
    def __init__(self, mood: Mood, style: Style, key: int, rng: random.Random) -> None:
        self.mood, self.style, self.rng = mood, style, rng
        self.scale = SCALES[mood.scale]
        self.root = 60 + key if key <= 6 else 48 + key
        # The tune of each part is thought of once and comes back with small changes.
        cells = _cells(mood.energy)
        self.motifs = {part: [self._motif(cells) for _ in range(2)] for part in "abc"}
        self.last: list[int] = []

    def midi(self, degree: int, octave: int = 0) -> int:
        lift, step = divmod(degree, 7)
        return self.root + 12 * (lift + octave) + self.scale[step]

    def _motif(self, cells: tuple[tuple[int, ...], ...]) -> list[tuple[int, int, int]]:
        """(sixteenth, length, steps away from the one before) of one bar."""
        out, at = [], 0
        for long in self.rng.choice(cells):
            if long > 0:
                out.append((at, long, self.rng.choice((-2, -1, -1, 1, 1, 1, 2, 3))))
            at += abs(long)
        return out

    def melody(self, part: str, chords: tuple[int, ...], last: bool) -> list[Note]:
        first, second = self.motifs["a" if part in "ie" else part]
        rng, notes = self.rng, []
        # A question of two bars, then an answer that begins alike and comes home.
        plan = (first, second, first, None)
        high = {"b": 4, "c": 2}.get(part, 0)
        degree = chords[0] % 7 + high
        while degree > 7:
            degree -= 7
        for bar, (chord, motif) in enumerate(zip(chords, plan, strict=True)):
            tones = [chord + t + 7 * o for t in (0, 2, 4) for o in (-1, 0, 1)]
            if motif is None:
                home = 0 if last or rng.random() < 0.6 else 4
                aim = min((home + 7 * o for o in (0, 1)), key=lambda d: abs(d - degree))
                near = min(tones, key=lambda d: abs(d - aim))
                step = min(tones, key=lambda d: abs(d - degree))
                walk = (
                    ((0, 4, step), (4, 4, (step + near) // 2), (8, 8, near))
                    if self.mood.energy > 0.35
                    else ((0, 16, near),)
                )
                for at, long, d in walk:
                    notes.append(Note(bar * 4 + at / 4, long / 4 * 0.94, self.midi(d), 0.82))
                degree = near
                continue
            for at, long, move in motif:
                degree += move if at else 0
                if degree > 9 + high // 2:
                    degree -= abs(move) + 3
                if degree < -2:
                    degree += abs(move) + 3
                if at % 8 == 0 or long >= 6:  # what is heavy belongs to the chord
                    degree = min(tones, key=lambda d: (abs(d - degree), d))
                heavy = 0.92 if at == 0 else 0.84 if at % 8 == 0 else 0.72
                notes.append(Note(bar * 4 + at / 4, long / 4 * 0.92, self.midi(degree), heavy))
        return notes

    def voicing(self, chord: int) -> list[int]:
        """The chord as near as it can be to the one before."""
        steps = (0, 2, 4, 6) if self.style.seventh else (0, 2, 4)
        choices = []
        for turn in range(len(steps)):
            shape = sorted(
                chord + s - (7 if i >= len(steps) - turn else 0) for i, s in enumerate(steps)
            )
            for octave in (-1, 0):
                notes = [self.midi(d, octave) for d in shape]
                if notes[0] >= 48 and notes[-1] <= 79:
                    choices.append(notes)
        goal = self.last or [55, 60, 64, 67][: len(steps)]
        best = min(choices, key=lambda n: sum(abs(a - b) for a, b in zip(n, goal, strict=False)))
        self.last = best
        return best

    def comp(self, chords: tuple[int, ...], how: str) -> list[Note]:
        out: list[Note] = []
        for bar, chord in enumerate(chords):
            tones, at = self.voicing(chord), bar * 4.0
            if how == "arpeggio":
                line = [*tones, tones[0] + 12] if len(tones) < 4 else tones
                order = [0, 1, 2, 3, 2, 1, 2, 3]
                out += [
                    Note(at + i / 4, 0.22, line[order[i % 8]], 0.78 if i % 4 == 0 else 0.6)
                    for i in range(16)
                ]
            elif how == "broken":
                order = [0, 2, 1, 2, 0, 2, 1, 2] if len(tones) < 4 else [0, 2, 3, 2, 1, 3, 2, 3]
                out += [
                    Note(at + i / 2, 0.95, tones[order[i]], 0.72 if i % 4 == 0 else 0.55)
                    for i in range(8)
                ]
            elif how == "ostinato":
                beats = (
                    (0, 0.5, 0.75, 1, 1.5, 2, 2.5, 2.75, 3, 3.5)
                    if self.mood.energy > 0.6
                    else (0, 1, 2, 3)
                )
                out += [
                    Note(at + b, 0.22, t, 0.85 if b % 2 == 0 else 0.62)
                    for b in beats
                    for t in tones[:2]
                ]
            elif how == "power":
                low = min(self.midi(chord, o) for o in (-2, -1) if self.midi(chord, o) >= 40)
                for i in range(8):
                    out += [
                        Note(at + i / 2, 0.42, low + n, 0.9 if i % 4 == 0 else 0.7) for n in (0, 7)
                    ]
            else:
                times = {
                    "lazy": ((0, 1.4), (1.75, 2.0)), "sparse": ((0, 1), (0.75, 1), (1.5, 2.4)), "long": ((0, 3.9),),
                    "strum": ((0, 0.9), (1, 0.4), (1.5, 0.4), (2.5, 0.4), (3, 0.9)), "offbeat": tuple((b + 0.5, 0.3) for b in range(4)),
                    "syncopated": ((0, 0.3), (0.75, 0.3), (1.5, 0.3), (2.25, 0.3), (3, 0.3), (3.5, 0.3)),
                }[how]  # fmt: skip
                for k, (b, long) in enumerate(times):
                    if how == "sparse":
                        out.append(Note(at + b, long, tones[k % len(tones)] + 12, 0.6))
                        continue
                    spread = 0.025 if how in ("strum", "lazy") else 0.0
                    out += [
                        Note(at + b + spread * i, long, t, 0.75 if b == 0 else 0.6)
                        for i, t in enumerate(tones)
                    ]
        return out

    def low(self, chords: tuple[int, ...], how: str, instrument: str) -> list[Note]:
        lowest = INSTRUMENTS[instrument].low
        out: list[Note] = []
        for bar, chord in enumerate(chords):
            root = self.midi(chord, -3)
            while root < max(lowest, 28):
                root += 12
            fifth, at = root + 7, bar * 4.0
            after = self.midi(chords[(bar + 1) % len(chords)], -3)
            while after < max(lowest, 28):
                after += 12
            line: tuple[tuple[float, float, int], ...] = {
                "long": ((0, 3.8, root),),
                "roots": ((0, 1.6, root), (2, 1.6, fifth)),
                "octaves": ((0, 0.45, root), (0.75, 0.2, root), (1.5, 0.45, root + 12), (2, 0.45, root), (3, 0.45, root + 12), (3.5, 0.45, fifth)),
                "eighths": tuple((i / 2, 0.44, root + (12 if i in (3, 7) and self.mood.energy > 0.8 else 0)) for i in range(8)),
                "walk": ((0, 1.3, root), (1.75, 0.6, root), (2.5, 0.9, fifth), (3.5, 0.45, after + (1 if after < root else -1))),
                "baiao": ((0, 0.7, root), (0.75, 1.1, root), (2, 0.7, fifth), (2.75, 1.0, root)),
                "samba": ((0, 0.7, root), (0.75, 0.24, fifth), (1, 0.7, fifth), (1.75, 0.24, root), (2, 0.7, root), (2.75, 0.24, fifth), (3, 0.9, fifth)),
                "slides": ((0, 1.4, root), (1.5, 0.9, root), (2.5, 1.4, root + (12 if bar % 2 else 0))),
                "offbeat": tuple((b + 0.5, 0.4, root) for b in range(4)),
            }[how]  # fmt: skip
            out += [Note(at + b, long, m, 0.9 if b == 0 else 0.76) for b, long, m in line]
        return out

    def beat(self, groove: dict[str, str], bars: int, fill: bool) -> list[Hit]:
        hits: list[Hit] = []
        for drum, steps in groove.items():
            hits += read_steps(drum, steps, bars * 4)
        if fill and groove:
            start = bars * 4 - 1
            hits = [
                h
                for h in hits
                if h.at < start or h.drum in ("kick", "deep_kick", "zabumba", "surdo")
            ]
            loud = [
                d
                for d in groove
                if d
                not in (
                    "hat",
                    "open_hat",
                    "ride",
                    "shaker",
                    "crash",
                    "iron_triangle",
                    "iron_triangle_closed",
                )
            ]
            drum = (
                "tom"
                if any(d in groove for d in ("snare", "taiko"))
                else loud[-1]
                if loud
                else next(iter(groove))
            )
            hits += [Hit(start + i / 4, drum, 0.6 + 0.12 * i) for i in range(4)]
        return hits


def arrange(
    mood: str, *, style: str | None = None, key: str = "C", tempo: int | None = None, bars: int = 8,
    form: str = "loop", drums: bool = True, seed: int = 1,
) -> Song:  # fmt: skip
    """A whole tune. The same input gives the same notes."""
    plan = MOODS[mood]
    how = STYLES[style or plan.style]
    rng = random.Random(f"{mood} {style or plan.style} {seed}")
    speed = tempo or round(min(how.limits[1], max(how.limits[0], plan.tempo * how.tempo)))
    letters = FORMS[form].get(bars) or FORMS["loop"][bars]
    maker = _Composer(plan, how, KEYS.index(key), rng)
    verse, chorus = rng.choice(plan.verse), rng.choice(plan.chorus)
    other = rng.choice([c for c in plan.verse + plan.chorus if c not in (verse, chorus)])
    progressions = {"i": verse, "a": verse, "b": chorus, "c": other, "e": (3, 4, 0, 0)}
    notes: dict[str, list[Note]] = {k: [] for k in ("lead", "second", "chords", "pad", "bass")}
    hits: list[Hit] = []
    names = {"i": "intro", "a": "verse", "b": "chorus", "c": "bridge", "e": "ending"}
    sections: list[tuple[str, int, int]] = []
    seen: dict[str, int] = {}
    for index, letter in enumerate(letters):
        chords, at = progressions[letter], index * 16.0
        seen[letter] = seen.get(letter, 0) + 1
        last = index == len(letters) - 1
        sections.append(
            (
                names[letter] + (f" {seen[letter]}" if letters.count(letter) > 1 else ""),
                index * 4,
                4,
            )
        )
        full = letter in "be" or (letter == "a" and seen["a"] > 1)

        def put(name: str, made: list[Note], shift: float = at, volume: float = 1.0) -> None:
            notes[name] += [
                Note(n.at + shift, n.long, n.midi, min(1.0, n.loud * volume)) for n in made
            ]

        if letter != "i":
            tune = maker.melody(letter, chords, last)
            voice = "second" if letter in "bc" and how.second != how.lead else "lead"
            put(voice, tune)
            if letter == "b" and voice == "second" and plan.energy > 0.6:
                put("lead", [Note(n.at, n.long, n.midi, n.loud * 0.7) for n in tune])
        put("chords", maker.comp(chords, how.comping), volume=0.85 if letter in "ic" else 1.0)
        if how.pad and letter != "c":
            put("pad", maker.comp(chords, "long"), volume=0.9 if full else 0.7)
        if letter != "i":
            put("bass", maker.low(chords, how.bassline, how.bass))
        if drums and letter != "c" and not (letter == "i" and plan.energy < 0.5):
            groove = how.chorus_groove if letter in "be" else how.groove
            made = maker.beat(
                groove, 4, fill=(last and form == "loop") or letters[index + 1 : index + 2] == "b"
            )
            if letter == "e":  # the last bar is one stroke
                made = [h for h in made if h.at < 12 or h.at == 12]
            hits += [Hit(h.at + at, h.drum, h.loud) for h in made]
        if letter == "e":  # hold the last chord
            for name in ("chords", "bass"):
                end = at + 12
                keep = [n for n in notes[name] if n.at < end]
                first = min((n.at for n in notes[name] if n.at >= end), default=end)
                keep += [
                    Note(n.at, 4, n.midi, n.loud) for n in notes[name] if end <= n.at <= first + 0.1
                ]
                notes[name] = keep

    def fitting(name: str, instrument: str) -> tuple[Note, ...]:
        """In the range where the instrument sounds right."""
        inside = INSTRUMENTS[instrument]
        got = notes[name]
        if not got:
            return ()
        middle = sorted(n.midi for n in got)[len(got) // 2]
        goal = (inside.low + inside.high) / 2 + (4 if name in ("lead", "second") else 0)
        shift = (
            12 * round((goal - middle) / 12)
            if name in ("lead", "second") and not inside.low + 8 <= middle <= inside.high - 10
            else 0
        )
        out = []
        for n in got:
            midi = n.midi + shift
            while midi < inside.low:
                midi += 12
            while midi > inside.high:
                midi -= 12
            out.append(Note(n.at, n.long, midi, n.loud))
        return tuple(out)

    volume = {
        "lead": 1.0,
        "second": 1.0,
        "chords": 0.8,
        "pad": 0.6,
        "bass": 1.0,
        "drums": 0.8,
        **how.volumes,
    }
    players = {
        "lead": how.lead,
        "second": how.second,
        "chords": how.chords,
        "pad": how.pad,
        "bass": how.bass,
    }
    stems = {
        "lead": "melody",
        "second": "melody",
        "chords": "chords",
        "pad": "chords",
        "bass": "bass",
    }
    places = {"lead": 0.05, "second": -0.12, "chords": 0.22, "pad": 0.0, "bass": 0.0}
    tracks = [
        Track(name, player, stems[name], fitting(name, player), volume=volume[name], pan=places[name],
              space=how.room * (0.3 if name == "bass" else 1.0))
        for name, player in players.items() if player and notes[name]
    ]  # fmt: skip
    if hits:
        tracks.append(
            Track(
                "drums",
                "drums",
                "drums",
                hits=tuple(hits),
                volume=volume["drums"],
                space=how.room * 0.45,
            )
        )
    return Song(
        speed, 4, bars, tuple(tracks), loop=form == "loop", swing=how.swing, swing_unit=how.swing_unit,
        loose=how.loose, space=how.space, duck=how.duck, dust=how.dust, dark=how.dark, seed=seed,
        sections=tuple(sections),
        balance=tuple({"bass": -3.0, "chords": -6.0, "drums": -4.0, **how.balance}.items()),
    )  # fmt: skip
