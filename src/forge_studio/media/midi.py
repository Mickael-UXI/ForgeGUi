"""A song as a standard MIDI file, to go on with it in a music program."""

from __future__ import annotations

import struct

from forge_studio.media.score import Song

TICKS = 480
# The nearest General MIDI instrument (counted from 0).
PROGRAMS = {
    "piano": 0, "electric_piano": 4, "organ": 16, "accordion": 21, "harpsichord": 6, "strings": 48, "short_strings": 45,
    "brass": 61, "flute": 73, "clarinet": 71, "pan_flute": 75, "choir": 52, "harp": 46, "timpani": 47, "guitar": 24,
    "electric_guitar": 30, "ukulele": 24, "bass": 33, "synth_bass": 38, "sub_bass": 39, "marimba": 12, "kalimba": 108,
    "bells": 14, "music_box": 10, "steel_drum": 114, "lead": 81, "pad": 89, "pluck_synth": 84, "cowbell_lead": 80,
    "pulse": 80, "square": 80, "triangle": 38,
}  # fmt: skip
KEYS = {
    "kick": 36, "deep_kick": 35, "soft_kick": 36, "snare": 38, "soft_snare": 40, "clap": 39, "rim": 37, "hat": 42,
    "open_hat": 46, "ride": 51, "crash": 49, "shaker": 70, "low_tom": 45, "tom": 47, "high_tom": 50, "taiko": 41,
    "conga": 64, "high_conga": 62, "cowbell": 56, "zabumba": 35, "zabumba_rim": 37, "iron_triangle": 81,
    "iron_triangle_closed": 80, "surdo": 41, "tamborim": 60, "pandeiro": 54,
}  # fmt: skip


def _count(value: int) -> bytes:
    out = [value & 0x7F]
    while value := value >> 7:
        out.append(value & 0x7F | 0x80)
    return bytes(reversed(out))


def _chunk(events: list[tuple[int, int, bytes]]) -> bytes:
    data, now = b"", 0
    for at, _, event in sorted(events, key=lambda e: e[:2]):
        data += _count(at - now) + event
        now = at
    data += b"\x00\xff\x2f\x00"
    return b"MTrk" + struct.pack(">I", len(data)) + data


def _text(kind: int, text: str) -> bytes:
    raw = text.encode("ascii", "replace")[:120]
    return bytes((0xFF, kind)) + _count(len(raw)) + raw


def to_midi(song: Song) -> bytes:
    pace = round(60_000_000 / song.tempo)
    first: list[tuple[int, int, bytes]] = [
        (0, 0, b"\xff\x51\x03" + pace.to_bytes(3, "big")), (0, 0, bytes((0xFF, 0x58, 4, song.beats, 2, 24, 8))),
        *((bar * song.beats * TICKS, 0, _text(6, name)) for name, bar, _ in song.sections),
    ]  # fmt: skip
    chunks = [_chunk(first)]
    free = [c for c in range(16) if c != 9]
    for index, track in enumerate(song.tracks):
        drums = track.instrument == "drums"
        channel = 9 if drums else free[index % len(free)]
        events = [(0, 0, _text(3, track.name))]
        if not drums:
            events.append((0, 0, bytes((0xC0 | channel, PROGRAMS[track.instrument]))))
        sounds = (
            [(h.at, 0.2, KEYS[h.drum], h.loud) for h in track.hits]
            if drums else [(n.at, n.long, n.midi, n.loud) for n in track.notes]
        )  # fmt: skip
        for at, long, key, loud in sounds:
            start, stop = round(at * TICKS), round((at + long) * TICKS)
            events.append(
                (start, 2, bytes((0x90 | channel, key, max(1, min(127, round(loud * 120))))))
            )
            events.append((max(stop, start + 1), 1, bytes((0x80 | channel, key, 0))))
        chunks.append(_chunk(events))
    return b"MThd" + struct.pack(">IHHH", 6, 1, len(chunks), TICKS) + b"".join(chunks)
