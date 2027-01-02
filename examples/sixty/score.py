"""What happens when, for the ear and for the eye. Three curves tell the story:
the voltage at the gate, the gain, and the capacitor of Mr. Miller. The band
gets as quiet as the current, and it howls when the phase has nothing left."""

import bisect
import functools
import math

import numpy as np

import circuits
import song
from song import EIGHTH, LINES, START, at

BEAT = 2 * EIGHTH
LINE = {x.id: x for x in LINES}
GONG = song.END + 14.0                                  # the lesson is over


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


def keyed(keys, t):
    """Softly from key to key: (time, how long it takes, value)."""
    v = keys[0][2]
    for t0, d, value in keys[1:]:
        if t < t0:
            break
        v += (value - v) * (ease((t - t0) / d) if d else 1.0)
    return v


# --------------------------------------------------- which sixty it is today
COLORS = dict(mv=(255, 178, 34), db=(52, 232, 138), deg=(186, 104, 255))   # the three of them are never the same color
_WHICH = [(-1e9, None), (START["riff"], "ask"), (START["chorus1"], "mv"), (START["verse2"], "ask"), (START["chorus2"], "db"), (START["howl"], "ask"), (START["chorus3"], "deg"), (START["solo"], "all")]
_WHICH += [(at(s, k) - 0.02, w) for s, e in (("chorus4", 16), ("tag", 8)) for k, w in zip(range(0, 4 * e, e), ("mv", "db", "deg", "all"))]
_WHICH += [(LINE["right"].start + 0.55, "min"), (LINE["sixties"].start + 0.35, "tasks")]


def which(t):
    """The unit behind the number: a question until there is a chorus."""
    return [w for t0, w in _WHICH if t >= t0][-1]


SPARK = [at("steps", e) for e in (54.5, 55.25, 62.0)]   # electrons that make it even at a thousandth, `band.hops`
BUZZ, LANDS = word("thousandth", "stel")[1] - 0.15, LINE["never"].start - 0.05    # so quiet that one hears a mosquito


def bulbs(t):
    """How many of the sixty are on. Six notes light ten each, and below the
    threshold there are as many as there is current left."""
    if t < START["riff"]:
        return 0
    if t < START["verse1"]:
        e = ((t - START["riff"]) / EIGHTH) % 16
        return min(60, 10 * int(e) + math.ceil(10 * min(1.0, (e % 1.0) / 0.5))) if e < 6 else 60
    if START["steps"] <= t < START["verse2"]:
        n = round(60 * share(t))
        return n if n else int(any(0 <= t - q < 0.25 for q in SPARK) or t < STEPS[-1] + 1.0)
    return 60


# ------------------------------------------------------- 60 mV: the gate
# In the chorus it is where the working point of the board is; then it goes
# down by 60 mV three times, each time when the class says what is left.
REST = circuits.UTH - 0.12                              # V, in the straight part of the curve
STEPS = [word("tenth", "Zehn")[0], word("hundredth", "Hun")[0], word("thousandth", "Tau")[0]]
GATE = [(-1e9, 0.0, REST)] + [(t, 0.06, REST - circuits.DECADE * (k + 1)) for k, t in enumerate(STEPS)] + [(START["chorus2"] - 0.02, 0.02, REST)]


def gate(t):
    return keyed(GATE, t)


def share(t):
    """How much of the current is left, from 1 to a thousandth."""
    return float(circuits.drain(gate(t)) / circuits.drain(REST))


# ------------------------------------------------- 60 dB: the differential pair
def tilt(t):
    """The seesaw of the twins: 1 when the left one has all of the current.
    Only what is different on both sides moves it."""
    e = (t - START["verse2"]) / EIGHTH
    u = 0.075 * ease((e - 15) / 2) * (1 - ease((e - 31) / 2)) * math.sin(math.tau * (e - 16) / 8)
    return float(circuits.pair(u))


HUM = (START["verse2"] - 0.2, word("w4", "Strip")[0])   # both get it, until it is gone


# ---------------------------------------------------- 60 degrees: Miller
def _margin(goal):
    """The capacitor that leaves so many degrees, if it is a very small one."""
    a, b = 0.0, 0.4e-12
    for _ in range(50):
        m = (a + b) / 2
        a, b = (m, b) if circuits.crossing(m)[1] < goal else (a, m)
    return b


# Before anybody has thought of it, there is just enough. In the howl there is
# a little too little, so that one hears it swell.
NONE, HOWLING, LESS = _margin(6.0), _margin(-0.9), _margin(-0.3)
FIRST, HUGE, OFF = word("b3", "zwei,")[0], word("b4", "rie")[0], word("b4", "aus")[0]
AGAIN, AGAIN_FOR = song.END + 3.5, 1.3                  # three times sixty is too much
CAP = [(-1e9, 0.0, NONE), (START["howl"] - 0.3, 0.3, HOWLING), (FIRST, 0.25, LESS), (HUGE, OFF - HUGE + 0.35, circuits.CC), (AGAIN, 0.05, _margin(-2.0)), (AGAIN + AGAIN_FOR, 0.2, circuits.CC)]


def cap(t):
    """Farad across the second stage."""
    return keyed(CAP, t)


@functools.lru_cache(100000)
def margin(t):
    """Degrees that are left at 0 dB."""
    return circuits.crossing(round(cap(t) * 1e17) / 1e17)[1]


# --------------------------------------------------------------- the hands
@functools.lru_cache(None)
def playing():
    import band
    return band.strokes(), band.lead_notes(), band.mirror_notes()


FRET = {"Em": 0, "E": 0, "G": 3, "Am": 5, "A": 5, "B": 7, "C": 8, "C#": 9, "D": 10}


def _last(rows, t):
    """The newest row at `t` and the one after it."""
    k = bisect.bisect_right(rows, t, key=lambda r: r[0])
    return (rows[k - 1] if k else None), (rows[k] if k < len(rows) else None)


def melody(t):
    """Does he play one string after the other, not chords?"""
    return section(t) in ("solo", "end") or section(t) == "bridge" and t >= at("bridge", 64) or section(t) == "verse2"


def fret(t, mirrored=False):
    """Where his left hand is, or that of the one in the mirror."""
    s = section(t)
    if s in ("opening", "outro"):
        return 5
    if s != "verse2" and melody(t):
        a, _ = _last(playing()[2 if mirrored else 1], t + 0.03)
        if a and t - a[0] < 3.0:
            # On the string where the hand has to move least.
            return min((a[1] - q for q in (64, 59, 55, 50) if 0 <= a[1] - q <= 19), key=lambda f: abs(f - 12), default=12)
    e = (t - START[s]) / EIGHTH
    name = next((c for a, n, c in song.chords(s) if a <= e + 0.15 < a + n), "Em")
    return max(FRET[name], 1) + song.KEY[s]


def stroke(t, mirrored=False):
    """The right hand: -1 above the strings, 1 below them."""
    s = section(t)
    if s in ("verse1", "verse2", "asides"):
        # Picking: small movements, every eighth.
        return 0.30 * math.sin(math.pi * (t - START[s]) / EIGHTH) - 0.05
    if melody(t):
        rows = playing()[2 if mirrored else 1]
        return 0.38 * (1 if bisect.bisect_right(rows, t + 0.02, key=lambda r: r[0]) % 2 else -1)
    a, b = _last(playing()[0], t + 0.02)
    if a is None or t - a[0] > 3.5:
        return -0.2
    after = (1.0 if a[6] else -1.0) * (0.55 if a[4] else 1.0)
    if b is None:
        return after
    gap, x = b[0] - a[0], t - a[0]
    if gap < 0.25:
        return after if b[6] != a[6] else after * (1 if x < gap * 0.5 else -1)
    # Far out after a great blow, then back in time for the next one.
    return after * 1.25 + ((-1.1 if b[6] else 1.1) - after * 1.25) * ease((x - gap + 0.30) / 0.25)


if __name__ == "__main__":
    for s in START:
        t = START[s]
        print(f"{t:7.2f} {s:8}", *(f"{20 * math.log10(share(t + k * song.BAR + 1.9)):6.1f} dB {margin(t + k * song.BAR + 1.9):5.1f}°" for k in range(song.BARS[s])))
