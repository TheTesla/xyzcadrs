"""What happens when. Everything in the picture that has to do with the
transistor follows one curve, the base current; everything that has to do with
music follows the beat."""

import functools
import math

import numpy as np

import song
import transistor
from song import EIGHTH, LINES, START, at

BEAT = 2 * EIGHTH
LINE = {x.id: x for x in LINES}
GONG = song.END + 11.45                                 # the lesson is over
LOUD = ("riff", "chorus1", "break", "chorus2", "solo", "chorus3", "tag", "end")


def section(t):
    """Which part of the song this is."""
    if t < START["riff"] - 1e-6:
        return "opening"
    if t >= song.END:
        return "outro"
    return next(s for s in reversed(START) if t >= START[s] - 1e-6)


def beat(t):
    """Beats since the first chord."""
    return (t - START["riff"]) / BEAT


def word(line, n):
    """(start, end) of a syllable: by number, or the first one that begins so."""
    x = LINE[line].times()
    return x[n][1:3] if isinstance(n, int) else next(q[1:3] for q in x if q[0].lower().startswith(n.lower()))


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


# ------------------------------------------------------- the base current
# Microampere. At 43 the collector comes down to the base: U-BC is zero.
OFF, ACTIVE, EDGE, FULL = 0.0, 20.0, 43.0, 62.0


def _keys():
    k = [(-1e9, 0.0, OFF)]

    def to(t, d, v):
        k.append((t, d, v))
    to(START["riff"], 0.2, FULL)
    to(START["verse1"] - 0.1, 0.1, OFF)
    to(word("v3", "Strom")[0], 1.0, 8)
    to(word("v4", "hun")[0], 0.5, ACTIVE)
    for n in (1, 2, 3):
        s = f"chorus{n}"
        for part, um in (("a", f"um{n}a"), ("b", f"um{n}b")):
            h = f"hook{n}{part}"
            to(word(h, 0)[0] - 0.05, 0.12, ACTIVE)
            to(word(h, "und")[0], 0.9, EDGE - 5)
            to(word(h, "Span")[0], 0.5, EDGE - 1.5)
            to(word(h, "um!")[0], 0.16, FULL)
            a, b = word(um, 0)[0], word(um, 1)[0]
            to(a, 0.14, ACTIVE + 8)
            to(b, 0.14, FULL)
        p = f"plus{n}"
        to(word(p, "mi")[0] - 0.05, 0.14, ACTIVE)
        to(word(p, "null")[0] - 0.05, 0.16, EDGE)
        to(word(p, "plus")[0] - 0.05, 0.16, FULL)
        to(word(p, "Schluss")[0], 0.2, 80)
    for i in range(2):
        a, b = word(f"umr{i}", 0)[0], word(f"umr{i}", 1)[0]
        to(a, 0.14, ACTIVE)
        to(b, 0.14, FULL)
    to(START["verse2"] - 0.1, 0.1, 5)
    to(word("w1", "Strom")[0], 2.6, 28)
    to(word("w2", "bis")[0], 2.2, EDGE - 2)
    to(word("w3", "U")[0] - 0.12, 0.08, OFF)
    to(word("w3", "drei")[0] - 0.05, 0.16, 19.5)
    to(word("w3", "null")[0] - 0.05, 0.16, EDGE)
    to(word("both", "auch")[0] - 0.05, 0.2, FULL)
    to(word("satt", 0)[0], 0.4, 90)
    h = "crowd"
    to(word(h, 0)[0] - 0.05, 0.12, ACTIVE)
    to(word(h, "und")[0], 0.9, EDGE - 5)
    to(word(h, "um!")[0], 0.16, FULL)
    to(word("umc", 0)[0], 0.14, ACTIVE)
    to(word("umc", 1)[0], 0.14, FULL)
    to(word("tag1", 0)[0] - 0.05, 0.12, ACTIVE)
    to(word("tag1", "um!")[0], 0.16, FULL)
    to(word("tag2", 0)[0] - 0.05, 0.12, ACTIVE)
    to(word("tag2", "um!")[0], 0.16, FULL)
    to(song.END, 0.6, OFF)
    return sorted(k)


KEYS = _keys()


def turned(t):
    """In the lab he turns the knob: 0 quiet, 1 loud."""
    return ease((t - LINE["loud"].start - 0.95) / 1.3)


def volume(t):
    """And so it gets louder, until the band comes in."""
    return ease((t - LINE["loud"].start - 0.95) / 2.6)


def drive(t):
    """How big the signal in front of the base gets with that, in volts."""
    return 0.42 * (3.4 / 0.42) ** (volume(t) ** 2.2)


def swing(t):
    """What the guitar does to the base in the lab and in the solo, slowed
    down so far that the eye can follow: (volts in front of the base, True)."""
    s = section(t)
    if s == "lab":
        e = (t - START["lab"]) / EIGHTH
        return transistor.BIAS + drive(t) * ease((e - 1) / 2) * math.sin(math.tau * (t - START["lab"]) / (2 * BEAT))
    if s == "solo":
        a, b = LINE["here"].start - 0.1, LINE["here"].start + 1.9
        u = transistor.BIAS + 3.0 * math.sin(math.tau * (t - START["solo"]) / (2 * BEAT))
        edge = float(np.interp(0.0, transistor.TABLE[2], transistor._u))
        k = ease((t - a) / 0.15) * (1 - ease((t - b) / 0.3))
        return u + (edge - u) * k
    return None


@functools.lru_cache(100000)
def state(t):
    """(base current in uA, UCE, collector current in mA, UBE, UBC)."""
    u = swing(t)
    if u is not None:
        uce, ube, ubc = (float(v) for v in transistor.stage(u))
        return max((u - ube) / transistor.RB * 1e6, 0.0), uce, (transistor.U0 - uce) / transistor.RC * 1e3, ube, ubc
    v = 0.0
    for t0, d, value in KEYS:
        if t < t0:
            break
        v += (value - v) * (ease((t - t0) / d) if d else 1.0)
    uce, ic, ube, ubc = (float(x) for x in transistor.loaded(max(v, 1e-6) * 1e-6))
    return v, uce, ic * 1e3, ube, ubc


def sign(t):
    """-1, 0 or 1: what the base-collector voltage is, as one would say it."""
    u = state(t)[4]
    return 0 if abs(u) < 0.06 else 1 if u > 0 else -1


def _turns():
    """When the arrow turns around: (time, new direction)."""
    out, now, t = [], -1, 0.0
    while t < song.LENGTH:
        s = sign(t)
        if s and s != now:
            out.append((t, s))
            now = s
        t += 1 / 48
    return out


TURNS = _turns()


def flip(t, dur=0.22):
    """0: the arrow points down to minus, 1: it has turned around, with some
    swing. Goes on counting, so that it always turns the same way."""
    v = 0.0
    for i, (t0, s) in enumerate(TURNS):
        x = (t - t0 + 0.06) / dur
        if x <= 0:
            break
        v = i + (ease(x) + 0.16 * math.sin(math.pi * min(x / 2.4, 1)) * math.sin(2.5 * math.pi * min(x / 2.4, 1)) * (x > 0.6) if x < 2.4 else 1.0)
    return v


# --------------------------------------------------------------- the hands
@functools.lru_cache(None)
def playing():
    import band
    return band.strokes(), band.lead_notes()


FRET = {"E": 0, "F#m": 2, "G": 3, "A": 5, "B": 7, "C#m": 9, "D": 5}


def _last(rows, t):
    """The newest row at `t` and the one after it."""
    lo, hi = 0, len(rows)
    while lo < hi:
        m = (lo + hi) // 2
        lo, hi = (m + 1, hi) if rows[m][0] <= t else (lo, m)
    return (rows[lo - 1] if lo else None), (rows[lo] if lo < len(rows) else None)


def solo_part(t):
    """Does he play melody, not chords?"""
    s = section(t)
    return s == "riff" or s == "solo" and t < START["solo"] + 56 * EIGHTH or s == "lab" and t >= START["lab"] + 16 * EIGHTH or s == "end"


def fret(t):
    """Where his left hand is."""
    chords_, notes_ = playing()
    if solo_part(t):
        a, _ = _last(notes_, t + 0.03)
        if a and t - a[0] < 2.5:
            # On the string where the hand has to move least.
            p = a[1]
            return min((p - s for s in (64, 59, 55, 50) if 0 <= p - s <= 17), key=lambda f: abs(f - (12 if section(t) == "solo" else 7)), default=12)
    s = section(t)
    if s in ("opening", "outro"):
        return 5
    e = (t - START[s]) / EIGHTH
    name = next((c for a, n, c in song.chords(s) if a <= e + 0.15 < a + n), "A")
    return max(FRET[name], 1) + song.KEY[s]


def stroke(t):
    """The right hand: -1 above the strings, 1 below them."""
    chords_, notes_ = playing()
    s = section(t)
    if s.startswith("verse"):
        # Picking: small movements, every eighth.
        return 0.30 * math.sin(math.pi * (t - START[s]) / EIGHTH) - 0.05
    if solo_part(t):
        a, b = _last(notes_, t + 0.02)
        i = notes_.index(a) if a else 0
        return 0.38 * (1 if i % 2 == 0 else -1)
    a, b = _last(chords_, t + 0.02)
    if a is None or t - a[0] > 3.5:
        return -0.2
    down = 1.0 if a[6] else -1.0
    after = down * (1.0 if not a[4] else 0.55)
    if b is None:
        return after
    gap, x = b[0] - a[0], t - a[0]
    if gap < 0.25:
        return after if (b[6] != a[6]) else after * (1 if x < gap * 0.5 else -1)
    # Far out after a great blow, then back in time for the next one.
    ready = -1.0 if b[6] else 1.0
    return after * 1.25 + (ready * 1.1 - after * 1.25) * ease((x - gap + 0.30) / 0.25)


if __name__ == "__main__":
    for s in START:
        t = START[s]
        print(f"{t:7.2f} {s:8}", *(f"{state(t + k * 8 * EIGHTH + 0.3)[4]:+.2f}" for k in range(song.BARS[s])))
    print(len(TURNS), "turns:", *(f"{t:.2f}{'+' if s > 0 else '-'}" for t, s in TURNS[:40]))
