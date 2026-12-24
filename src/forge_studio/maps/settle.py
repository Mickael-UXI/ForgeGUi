"""Faces of two colours that lie in one plane flicker in every engine, and those of one colour turn
black in a picture of Cycles. Rocks and tufts are placed by chance, so now and then two of them meet
that way: then the smaller one is moved by a hair."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import replace

import numpy as np

from forge_studio.maps.parts import Thing

HAIR = 0.04  # studs: nobody sees the move
KNEE = 2.0  # nobody looks from below at what is lower
SAME = 0.015  # closer than this is one plane
EQUAL = 0.002  # and closer than this two faces of one colour are one
EDGE = 0.1  # what overlaps by less than this cannot be seen to flicker
ROUNDS = 6
Boxes = tuple[np.ndarray, np.ndarray]  # the low and the high corner of every part


def settle(things: Iterable[Thing]) -> None:
    rows = [
        (thing, index, part)
        for thing in things
        for index, part in enumerate(thing.placed())
        if part.straight and not part.text
    ]
    if not rows:
        return
    middle = np.array([part.at for _, _, part in rows])
    half = np.array([part.box for _, _, part in rows]) / 2
    paints = {part.paint for _, _, part in rows}
    number = {paint: i for i, paint in enumerate(paints)}
    paint = np.array([number[part.paint] for _, _, part in rows])
    solid = np.array([part.paint.finish != "glass" for _, _, part in rows])
    # Parts of a model that stands in several places are the same everywhere, so they stay.
    free = np.array([not t.model and t.at == (0.0, 0.0, 0.0) and not t.yaw for t, _, _ in rows])
    bulk = half.prod(axis=1)
    moved: set[int] = set()
    for step in range(1, ROUNDS + 1):  # each goes further, or a part would only go to and fro
        shifts: dict[int, np.ndarray] = {}
        for i, j, axis, side in _meeting((middle - half, middle + half), paint, solid, free):
            loose = [k for k in (i, j) if free[k]]
            smaller = min(loose, key=lambda k: bulk[k])
            shifts.setdefault(smaller, np.zeros(3))[axis] = (
                side * HAIR * step
            )  # not +=: rocks of one size meet on both sides
        if not shifts:
            break
        for k, shift in shifts.items():
            middle[k] += shift
            moved.add(k)
    for k in moved:
        thing, index, part = rows[k]
        x, y, z = (float(v) for v in middle[k])
        thing.parts[index] = replace(part, at=(x, y, z))


def _meeting(
    boxes: Boxes, paint: np.ndarray, solid: np.ndarray, free: np.ndarray
) -> Iterator[tuple[int, int, int, int]]:
    """Pairs of parts with a face in one plane that one can see, and which face it is."""
    low, high = boxes
    for axis in range(3):
        flat = [i for i in range(3) if i != axis]
        for side, face in ((-1, low[:, axis]), (1, high[:, axis])):
            order = np.argsort(face, kind="stable")
            if (axis, side) == (1, -1):
                order = order[face[order] > KNEE]
            steps = np.flatnonzero(np.diff(face[order]) > SAME) + 1
            for group in np.split(order, steps):
                if len(group) < 2 or not free[group].any():
                    continue
                a = np.maximum(low[group][:, None], low[group][None])
                b = np.minimum(high[group][:, None], high[group][None])
                hit = ((b - a)[..., flat] > EDGE).all(-1)
                near = np.where(paint[group][:, None] != paint[group][None], SAME, EQUAL)
                hit &= abs(face[group][:, None] - face[group][None]) <= near
                hit &= free[group][:, None] | free[group][None]
                for m, n in np.argwhere(np.triu(hit, 1)):
                    before = float(face[group[m]]) + side * 0.05
                    if _seen(a[m, n], b[m, n], axis, before, boxes, solid):
                        yield int(group[m]), int(group[n]), axis, side


def _seen(a: np.ndarray, b: np.ndarray, axis: int, before: float, boxes: Boxes, solid: np.ndarray) -> bool:  # fmt: skip
    """Whether something of the common face is not covered."""
    spots = a + (b - a) * np.array(np.meshgrid(*[(0.1, 0.5, 0.9)] * 3)).T.reshape(-1, 3)
    spots[:, axis] = before
    low, high = boxes
    near = solid & (low < spots.max(axis=0)).all(1) & (high > spots.min(axis=0)).all(1)
    inside = (low[near] < spots[:, None]) & (spots[:, None] < high[near])
    return not bool(inside.all(axis=2).any(axis=1).all())
