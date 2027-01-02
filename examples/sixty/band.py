"""The band. What distorts the guitar this time is the differential pair: two
twins share one current, and when one of them has all of it, there is no more
to get. The second stage cuts the other way, as the circuit on the board does:

    plucked string -> pickup -> differential pair -> second stage -> cabinet

Some other sounds are physics, too. The notes that hop about in the first
verse are as high as electrons jump, after Boltzmann; in the second verse the
twins share the melody as they share the current; in the bridge every stage of
the phaser turns the phase a little further; and what howls there is the loop
of `circuits.follow`, with the capacitor that the professor sings about.

    band.py OUT_FOLDER [NAME ...]           one file per instrument, 48 kHz
"""

import functools
import math
import os
import random
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

from lecture import module                              # before numba: it knows where to put what numba compiles
import numba
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, resample_poly, sosfilt

import circuits
import score
import song
from song import EIGHTH, START, at, chords, pitch

_band = module("band")
SR, filt, peak, shelf, pluck, pickup, cabinet = _band.SR, _band.filt, _band.peak, _band.shelf, _band.pluck, _band.pickup, _band.cabinet
N = round(song.LENGTH * SR)


# ------------------------------------------------------------ electronics
def amplifier(x, drive, more=2.0):
    """Both stages, one after the other. Small signals come out as they are;
    big ones do not. Calculated four times as finely, or new tones would fold
    back."""
    sos = butter(1, 30, "high", fs=4 * SR, output="sos")
    i = circuits.pair(resample_poly(x * drive, 4, 1) * 2 * circuits.N * circuits.UT)
    y = circuits.second(more * sosfilt(sos, i))
    return resample_poly(sosfilt(sos, y), 1, 4)[:len(x)]


transistors = amplifier                                 # what the mixing desk calls it


def small(x, more=1.0):
    """So little that nobody runs out of current."""
    return amplifier(x, 0.05, more) / 0.05 * 0.5


@numba.njit(cache=True, nogil=True)
def turn(x, f, stages):
    """One all-pass after the other. None of them makes a tone louder or
    quieter, each only turns its phase, by up to 180 degrees; together with
    the original there are holes where the two are opposite."""
    y, z = np.empty(len(x)), np.zeros(16)
    for i in range(len(x)):
        g = math.tan(math.pi * f[i] / SR)
        a, v = (g - 1) / (g + 1), x[i]
        for k in range(int(stages[i])):
            o = a * v + z[k]
            z[k] = v - a * o
            v = o
        y[i] = 0.5 * (x[i] + v)
    return y


# ----------------------------------------------------------- what they play
ROOT = {"Em": 40, "E": 40, "G": 43, "Am": 45, "A": 45, "B": 47, "C": 48, "C#": 49, "D": 50}
# Six notes and then nothing; after that it is the turn of the class.
RIFF = ((0, "E", 0.80, True), (1, "E", 0.80, True), (2, "D", 0.95, False), (3, "E", 0.80, True), (4, "G", 0.95, False), (5, "A", 0.85, False), (8, "G", 1.75, False), (10, "E", 2.6, False))
# The right hand of the rhythm guitar, bar by bar, an eighth each: X a blow, x
# a smaller one, m with the palm on the strings, - let it ring, . nothing.
CALL, DRIVE = "X-X-xxxx", "XxxXxxXx"
HANDS = {
    "pre1": ("mmmmmmmm", "X---mmmm", "XmmxmmxX", "X-X-...."), "pre2": ("mmmmmmmm", "X---mmmm", "XmmxmmxX", "X-X-...."),
    "chorus1": (CALL, DRIVE, CALL, DRIVE, CALL, DRIVE, CALL, "R"), "chorus2": (CALL, DRIVE, CALL, DRIVE, CALL, DRIVE, CALL, "R"), "chorus3": (CALL, DRIVE, CALL, DRIVE, CALL, DRIVE, CALL, "R"),
    "chorus4": (CALL, "XxXxXxXx", CALL, "XxXxXxXx", CALL, "XxXxXxXx", CALL, "XxXxXxXx"),
    "howl": ("X-------", "--------"), "bridge": ("X-------", "X-------", "X-------", "X-------", "X--X--X-", "X--X--X-", "X--X--X-", "X--X--xx", "XmmXmmXm", "XmmXmmXm", "XxXxXxXx", "X-------"),
    "solo": ("XmmXmmXm", "XmmXmmXm", "XmmXmmXm", "XmmmXxxx"), "tag": (CALL, CALL, CALL, "X-X-...."), "end": ("X---X---", "--------"),
}
LOUD = ("riff", "steps", "pre1", "pre2", "chorus1", "chorus2", "chorus3", "chorus4", "howl", "solo", "tag", "end")


def power(name):
    return (ROOT[name], ROOT[name] + 7, ROOT[name] + 12)


def chord(s, e):
    return next(c for a, n, c in chords(s) if a <= e + 1e-6 < a + n)


@functools.lru_cache(None)
def strokes():
    """What the right hand does: (time, chord, length in eighths, strength,
    muted, loud, down). The film reads it, too."""
    out = []

    def riff(s, b, only=16):
        for e, c, l, m in RIFF:
            if e < only:
                out.append((at(s, 8 * b + e), c, l, 0.85 if m else 1.0, m, True, e % 2 == 0))
    for s, bars in song.BARS.items():
        if s in ("riff", "steps"):
            for b in range(0, bars, 2):
                riff(s, b)
        elif s == "verse1":
            out += [(at(s, e), c, n * 0.99, 0.9, False, False, True) for e, n, c in chords(s)]
        for b, row in enumerate(HANDS.get(s, ())):
            if row == "R":
                riff(s, b, 8)
                continue
            for h, k in enumerate(row):
                if k in "-.":
                    continue
                e = 8 * b + h
                n = 1 + len(row[h + 1:]) - len(row[h + 1:].lstrip("-"))
                while h + n == len(row) and b + 1 < bars and HANDS[s][b + 1].startswith("-"):   # over the bar
                    b, row, h, n = b + 1, HANDS[s][b + 1], -n, n + 8 - len(HANDS[s][b + 1].lstrip("-"))
                out.append((at(s, e), chord(s, e), {"m": 0.72, "x": 0.90}.get(k, n - 0.08), {"m": 0.80, "x": 0.88}.get(k, 1.0), k == "m", s in LOUD, h % 2 == 0))
    return sorted(out)


def up(t):
    return next((song.KEY[s] for s in reversed(START) if t >= START[s] - 1e-6), 0)


def section(t):
    return score.section(t + 1e-4)


def hands(seed, where):
    """The strings of all strokes in these sections."""
    r, x = random.Random(seed), np.zeros(N + SR)
    for i, (t, c, l, v, mute, loud, down) in enumerate(strokes()):
        late, k = r.gauss(0, 0.0035), [r.random() for _ in range(9)]
        if not where(t):
            continue
        for j, p in enumerate(power(c)):
            order = j if down else 2 - j
            pluck(x, max(t + late, 0) + 0.0035 * order, p + up(t) + 0.03 * (k[j] - 0.5), l * EIGHTH, v * (0.9 + 0.1 * k[3 + j]) * (1.0 if j == 0 else 0.8), 6.0, 0.24, 0.10 + 0.05 * k[6 + j], 0.72,
                  seed * 7919 + i * 31 + j, mute=mute)
    return pickup(x[:N], 7.0)


def held(t):
    """In the first half of the bridge he only lets chords ring."""
    return section(t) == "bridge" and t < at("bridge", 32) - 0.05


def rhythm(seed):
    """One of two tracks that play the same and are never quite together."""
    return cabinet(amplifier(hands(seed, lambda t: section(t) != "verse1" and not held(t)), 1.1, 2.0))


# A chord that stands, and in front of it a gate: open only where there is an x.
GATED = ("x..x..x.x.x.x...", "x..x..x.x.x.xxx.")


def gated():
    """Verse 1: the gate decides what comes through, and it is never quite
    shut. It opens a little wider from bar to bar."""
    y = cabinet(amplifier(hands(5, lambda t: section(t) == "verse1"), 0.9, 1.6), 5.0)
    g = np.full(N, 0.035)
    for b in range(song.BARS["verse1"]):
        for k, c in enumerate(GATED[b % 2]):
            if c == "x":
                a = round(at("verse1", 8 * b + k / 2) * SR)
                n = round(0.34 * EIGHTH * SR)
                g[a:a + n] = 1.0
                g[a + n:a + n + 900] = np.linspace(1.0, 0.035, 900)
    k = np.ones(96) / 96
    y = y * np.convolve(g, k, "same")
    # As far as the gate comes up, so bright it gets.
    t = np.arange(N) / SR
    bright = np.clip((t - START["verse1"]) / (START["pre1"] - START["verse1"]), 0, 1)
    dark = filt(y, "low", 900, 2)
    return dark + (y - dark) * (0.15 + 0.85 * bright ** 1.5)


def phased():
    """The first four chords of the bridge: two stages more in every bar."""
    x = hands(6, held)
    t = np.arange(N) / SR
    bar = np.clip((t - START["bridge"]) / song.BAR, 0, 3.999)
    return cabinet(turn(amplifier(x, 1.0, 1.8), 500 * 2 ** (1.7 * np.sin(2 * np.pi * (t - START["bridge"]) / (2 * song.BAR) - 1.2)), 2 * (1 + np.floor(bar))), 6.0, 3.0)


# How high the notes hop: chords with a few neighbours, from below to above.
LADDER = {"Em": "E4 G4 B4 D5 E5 G5 B5 D6 E6", "C": "E4 G4 C5 D5 E5 G5 C6 D6 E6", "D": "D4 F#4 A4 D5 E5 F#5 A5 D6 E6"}
WARM = 2.4                                              # kT, in rungs of the ladder


@functools.lru_cache(None)
def hops(seed=3620):
    """(time, rung, pitch, strength): electrons below the threshold. Rung n is
    reached exp(-n / WARM) as often as the floor, as Boltzmann says. They are
    only a few dozen; this is a seed with which one can see it already."""
    r, out = random.Random(seed), []
    for e in range(2 * 8 * song.BARS["verse1"]):
        late = e / 2 >= 32                              # "Elektronen hüpfen"
        if r.random() < (0.72 if late else 0.34) and (late or e % 2 == 0):
            k = min(int(r.expovariate(1 / WARM)), 8)
            out.append((at("verse1", e / 2), k, pitch(LADDER[chord("verse1", e / 2)].split()[k]), (0.95 if e % 4 == 0 else 0.7) * (1.0 - 0.03 * k)))
    # Ganz aus ist er nie: three of them make it even at a thousandth.
    return out + [(at("steps", e), k, pitch(p), v) for e, k, p, v in ((54.5, 5, "G5", 0.8), (55.25, 7, "D6", 0.55), (62.0, 4, "E5", 0.7))]


def electrons():
    x = np.zeros(N + SR)
    for i, (t, k, p, v) in enumerate(hops()):
        pluck(x, t, p, 0.9 * EIGHTH, v, 3.0, 0.12, 0.22, 0.75, 400 + i, mute=section(t) == "verse1" and i % 3 != 0)
    return filt(peak(filt(small(pickup(x[:N])), "high", 160), 2600, 0.8, 4.0), "low", 7000, 2)


# The riff once more for the four answers about other transistors.
def clean():
    x = np.zeros(N + SR)
    for b in range(0, song.BARS["asides"], 2):
        for e, c, l, m in RIFF:
            for j, p in enumerate((ROOT[c] + 12, ROOT[c] + 19)):
                pluck(x, at("asides", 8 * b + e) + 0.004 * j, p, l * EIGHTH * 0.8, 0.9 - 0.2 * j, 4.0, 0.2, 0.2, 0.55, 700 + 10 * b + e + j, mute=m)
    return filt(peak(filt(small(pickup(x[:N])), "high", 110), 2400, 0.8, 3.0), "low", 6000, 2)


OPEN = {"Em": (52, 59, 64, 67, 71), "C": (48, 55, 60, 64, 67), "D": (50, 57, 62, 66, 69)}


def twins():
    """Two guitars play one melody, and there is always one loud note and one
    quiet one: what the left one gets, the right one does not."""
    x = np.zeros((2, N + SR))
    for s, n, c in chords("verse2"):
        for h in range(n):
            e = s + h
            if e >= 56:
                break
            p, t = OPEN[c][(0, 2, 3, 4, 3, 2, 4, 3)[h]], at("verse2", e)
            left = 0.5 + 0.5 * score.tilt(t)
            for side, g in enumerate((left, 1 - left)):
                pluck(x[side], t + 0.004 * side, p + (0.03 if side else 0), (2.5 if h not in (0, 3) else 8 - h) * EIGHTH * (1 if e < 52 else 0.5), 0.9 * g ** 0.5, 5.0, (0.20, 0.13)[side], (0.16, 0.24)[side], 0.6, 101 * e + side)
    return np.stack([filt(peak(filt(small(pickup(v[:N])), "high", 100), 2800, 0.8, 3.0), "low", 6500, 2) for v in x])


# The lead guitar: what and how long. "~" trembles, "^" is pulled up to pitch.
SOLO = ("G4^/2 E4/2 G4/.5 A4/.5 B4/1 D5/1 B4/1 C5^~/3 B4/.5 G4/.5 E4/.5 G4/.5 C5/.5 D5/.5 E5/1 G5/1 "
        "B4/.5 D5/.5 G5/.5 D5/.5 B4/.5 D5/.5 G5/.5 D5/.5 D5/.5 G5/.5 B5/.5 G5/.5 D5/.5 G5/.5 B5/.5 G5/.5 A4/.5 D5/.5 F#5/.5 D5/.5 A5/.5 F#5/.5 D5/.5 F#5/.5 G#5^~/4")
# His mirror image, a third or so above him.
MIRROR = ("B4^/2 G4/2 B4/.5 C5/.5 D5/1 F#5/1 D5/1 E5^~/3 D5/.5 B4/.5 G4/.5 B4/.5 E5/.5 F#5/.5 G5/1 B5/1 "
          "D5/.5 G5/.5 B5/.5 G5/.5 D5/.5 G5/.5 B5/.5 G5/.5 G5/.5 B5/.5 D6/.5 B5/.5 G5/.5 B5/.5 D6/.5 B5/.5 D5/.5 F#5/.5 A5/.5 F#5/.5 D6/.5 A5/.5 F#5/.5 A5/.5 F6^~/4")
# One pole goes down, the other one goes up: bass and lead guitar.
DOWN = ((64, "A2"), (68, "G2"), (72, "G2"), (76, "E2"), (80, "D2"), (84, "D2"), (88, "B1"))
UP = ((64, "A4"), (68, "B4"), (72, "C5"), (76, "E5"), (80, "F#5"), (84, "A5"), (88, "B5"))


@functools.lru_cache(None)
def lead_notes():
    """(time, pitch, seconds, trembles, pulled, loud) of what is played alone."""
    out = []

    def put(s, e, words, loud=True):
        for w in words.split():
            p, l = w.split("/")
            if p[0] != ".":
                out.append((at(s, e), pitch(p.strip("^~")) + song.KEY[s], float(l) * EIGHTH * 0.97, "~" in p, "^" in p, loud))
            e += float(l)
    for b in (0, 2):
        put("riff", 8 * b + 8, "G5/2 E5^~/2.5")
    put("riff", 28.5, "E5/.5 G5/.5 A5/.5 B5/.5 D6/.5 E6^/1")
    for n in (1, 2, 3, 4):
        s = f"chorus{n}"
        for k in range(4):
            put(s, 16 * k, "G5/1.8 ./.2 E5/1.8")
        if n > 1:
            put(s, 13.5, "D5/.5 E5/.5 G5/.5 A5/.5"), put(s, 29.5, "B4/.5 D5/.5 E5/.5 F#5/.5")
            put(s, 44, "E5/.5 G5/.5 B5/.5 D6/.5 E6/.5 D6/.5 B5/.5 G5/.5")
        if n == 4:
            put(s, 8, "G5~/5"), put(s, 24, "A5~/5"), put(s, 40, "B5/2 D6~/2"), put(s, 56, "E6^~/7")
    put("bridge", 36, "G4/.5 A4/.5 B4/1 D5/2 A4~/4"), put("bridge", 52, "B4/.5 D5/.5 G5~/3 E5~/6")
    for (a, p), (b, _) in zip(UP, UP[1:] + ((95, ""),)):
        put("bridge", a, f"{p}{'~' if a >= 84 else ''}/{b - a}")
    put("solo", 0, SOLO)
    for k in range(3):
        put("tag", 8 * k, "G5/1.8 ./.2 E5^~/5")
    put("tag", 24, "C5/2 D5/2"), put("tag", 28, "E5/.5 F#5/.5 G5/.5 A5/.5 B5/.5 C6/.5 D6/1")
    put("end", 0, "G5^/4 G#5^~/11.5"), put("end", 0.02, "C6^/4 B5^~/11.5"), put("end", 4.04, "E6~/11.4")
    return sorted(out)


def mirror_notes():
    out, e = [], 0.0
    for w in MIRROR.split():
        p, l = w.split("/")
        out.append((at("solo", e), pitch(p.strip("^~")), float(l) * EIGHTH * 0.97, "~" in p, "^" in p, True))
        e += float(l)
    return out


def alone(rows, seed):
    x = np.zeros(N + SR)
    for i, (t, p, l, trembles, pulled, loud) in enumerate(rows):
        # After "auf!" the trembling dies away, as it does with 60 degrees left.
        pluck(x, t, p, l, 0.95, 9.0, 0.10, 0.09, 0.62, seed + i, bend=-1.0 if pulled else None, vibrato=0.28 if trembles else 0.0)
    return cabinet(amplifier(pickup(x[:N], 4.0), 1.6, 2.2), 3.0, 2.0)


def bass():
    r, x = random.Random(4), np.zeros(N + SR)
    i = 0

    def note(s, e, p, l, v=1.0):
        nonlocal i
        i += 1
        p = p + song.KEY[s]
        while p >= 52:
            p -= 12
        pluck(x, at(s, e) + r.gauss(0, 0.002), p, l * EIGHTH, v, 7.0, 0.42, 0.18, 0.42, 9000 + i)

    def low(c):
        p = ROOT[c] - 12
        return p if p >= 28 else p + 12
    for s, bars in song.BARS.items():
        for b in range(bars):
            e0 = 8 * b
            if s in ("riff", "steps", "asides") or s.startswith("chorus") and s != "chorus4" and b == 7:
                for e, c, l, m in RIFF:
                    if e // 8 == b % 2 and (not s.startswith("chorus") or e < 8) or s.startswith("chorus") and e < 8:
                        note(s, e0 + e % 8, low(c) if c != "D" else 38, l, 0.9 if m else 1.0)
            elif s == "verse1":
                c = low(chord(s, e0))
                for h, d, l in ((0, 0, 1.4), (3, 0, 0.8), (4, 0, 1.4), (6, 3 if b % 4 < 2 else 0, 0.8), (7, 5 if b % 4 < 2 else -1 if c != 38 else 2, 0.8)):
                    note(s, e0 + h, c + d, l, 0.85)
            elif s == "verse2":
                if b < 7:
                    c = low(chord(s, e0))
                    note(s, e0, c, 5.4, 0.7), note(s, e0 + 6, c, 1.6 if b < 6 else 0.9, 0.6)
            elif s.startswith("pre"):
                c = low(chord(s, e0))
                for h in range(4 if b == 3 else 8):
                    note(s, e0 + h, c, 0.9 if b < 3 or h < 2 else 1.5, 0.8 + 0.02 * (8 * (b % 2) + h))
                    if b == 3 and h == 2:
                        break
            elif s == "howl":
                if b == 0:
                    note(s, 0, 28, 15.5, 1.0)
            elif s == "bridge":
                c = low(chord(s, e0))
                if b < 4:
                    note(s, e0, c, 7.6, 0.9)
                elif b < 8:
                    for h, l in ((0, 2.8), (3, 2.8), (6, 1.8)):
                        note(s, e0 + h, c, l, 0.9)
            elif s == "tag" and b == 3:
                note(s, e0, low("Am"), 1.8), note(s, e0 + 2, 38, 1.8)
            elif s == "end":
                if b == 0:
                    note(s, 0, 36, 3.8), note(s, 4, 28, 11.5)
            elif s.startswith("chorus") and b % 2 == 0 or s == "tag":
                note(s, e0, low(chord(s, e0)), 1.8), note(s, e0 + 2, low(chord(s, e0 + 2)), 1.8)
                for h in range(4, 8):
                    note(s, e0 + h, low(chord(s, e0 + h)), 0.9, 0.95)
            else:
                for h in range(8):
                    note(s, e0 + h, low(chord(s, e0 + h)) + (12 if h == 7 else 0), 0.9, 1.0 if h in (0, 3, 6) else 0.88)
    for (a, p), (b, _) in zip(DOWN, DOWN[1:] + ((94, ""),)):
        for h in range(a, b) if a < 88 else (a,):
            note("bridge", h, pitch(p), 0.9 if a < 88 else b - a, 0.9 + 0.005 * (h - 64))
    x = filt(x[:N], "low", 2600, 1)
    y = amplifier(filt(x, "high", 35), 0.5, 1.5)        # it growls a little
    x = 0.55 * x / np.abs(x).max() + 0.45 * y / np.abs(y).max()
    return peak(peak(filt(x, "high", 36), 90, 0.9, 2.0), 850, 1.0, 2.5)


# ------------------------------------------------------------------ drums
KICK, SNARE, RIM, HAT, PEDAL, OPENED, RIDE, CRASH, CRASH2, BELL = 36, 38, 37, 42, 44, 46, 51, 49, 57, 53
TOMS = (48, 47, 45, 43, 41)
FORCE = {"X": 120, "x": 104, "o": 78, "g": 52}
# Sixteen sixteenths a bar.
GROOVE = {
    "riff": ({KICK: "X.x...x.X.X.....", SNARE: "....X...........", OPENED: "x.x.x.x.x.x.....", CRASH: "X..............."},
             {KICK: "X...............", SNARE: "....X...xxXX....", CRASH: "X...............", CRASH2: "....X...........", TOMS[1]: "..........xx....", TOMS[2]: "............XX..", TOMS[4]: "..............XX"}),
    "asides": ({KICK: "x.o...o.x.x.....", RIM: "....x...........", HAT: "x.x.x.x.x.x....."}, {KICK: "x...............", RIM: "....x.......x.x.", HAT: "x...x...x.o.x.o."}),
    "verse1": ({KICK: "x.....x.x.......", RIM: "....x.......x..g", HAT: "xgogxgogxgogxgog"}, {KICK: "x.....x.x.....o.", RIM: "....x..g....x...", HAT: "xgogxgogxgogxgxg"}),
    "verse2": ({KICK: "o.......o.......", RIM: "....o.......o...", HAT: "o.g.o.g.o.g.o.g."},),
    "pre": ({KICK: "x...x...x...x...", TOMS[4]: "x.o.x.o.x.o.x.o.", TOMS[3]: "..o...o...x...x."}, {KICK: "X.......x...x...", CRASH: "X...............", SNARE: "X...............", TOMS[4]: "........x.x.x.x.", TOMS[3]: "..........o...x."},
            {KICK: "x...x...x...x...", SNARE: "x...x...x...x...", TOMS[4]: "x.x.x.x.x.x.x.x."}, {KICK: "X...X...........", SNARE: "X...X...xxxxXXXX", CRASH: "X...............", CRASH2: "....X...........", TOMS[2]: "............xx..", TOMS[4]: "..............XX"}),
    "call": ({KICK: "X.......x.x.....", SNARE: "....X.......X...", CRASH: "X...............", CRASH2: "....X...........", OPENED: "........x...x..."}, {KICK: "X.....x.x.....x.", SNARE: "....X.......X...", OPENED: "x...x...x...x..."}),
    "stop": ({KICK: "X.x...x.X.X.....", SNARE: "....X...........", CRASH: "X...............", OPENED: "x.x.x.x.x.x....."},),
    "half": ({KICK: "X.........x.....", SNARE: "........X.......", RIDE: "x...x...x...x...", CRASH: "X..............."}, {KICK: "X.........x...o.", SNARE: "........X.......", RIDE: "x...x...x...x..."}),
    "solo": ({KICK: "X.....x.x.x.....", SNARE: "....X.......X...", RIDE: "x.o.x.o.x.o.x.o.", CRASH: "X..............."}, {KICK: "X.....x.x.x...x.", SNARE: "....X.......X...", RIDE: "x.o.x.o.x.o.x.o."}),
    "big": ({KICK: "X.......x.x...x.", SNARE: "....X.......X...", CRASH: "X...............", CRASH2: "....X...........", OPENED: "........x...x..."}, {KICK: "X.x...x.x.x...x.", SNARE: "....X.......X..g", CRASH: "x.......x.......", OPENED: "x...x...x...x..."}),
    "howl": ({KICK: "X...............", CRASH: "X...............", CRASH2: "X...............", SNARE: "X..............."}, {PEDAL: "o...o...o...o..."}),
}
# The bridge fills up to its last word, and then everything stands still.
RISE = ({KICK: "X...x...x...x...", SNARE: "x...x...x...x...", RIDE: "x...x...x...x...", CRASH: "X..............."}, {KICK: "x...x...x...x...", SNARE: "x...x...x.x.x.x.", RIDE: "x...x...x...x..."},
        {KICK: "x...x...x...x...", SNARE: "oxoxxxxxxxxxxXXX"}, {KICK: "X...............", CRASH: "X...............", CRASH2: "X...............", SNARE: "X.........xxxxXX", TOMS[2]: "............xx..", TOMS[4]: "..............XX"})
LAST = ({KICK: "X...X...x...x...", SNARE: "X...X...xxxxXXXX", CRASH: "X...............", CRASH2: "....X...........", TOMS[1]: "........xx......", TOMS[2]: "..........xx....", TOMS[4]: "............XXXX"},)


@functools.lru_cache(None)
def beats():
    """(time, drum, strength). The film reads it for lights and sticks."""
    out = []

    def put(s, b, rows, louder=1.0):
        for d, row in rows.items():
            out.extend((at(s, 8 * b + k / 2), d, min(127, round(FORCE[c] * louder))) for k, c in enumerate(row) if c in FORCE)
    for s, bars in song.BARS.items():
        for b in range(bars):
            if s in ("riff", "steps"):
                put(s, b, GROOVE["riff"][b % 2])
            elif s.startswith("pre"):
                put(s, b, GROOVE["pre"][b], 0.92 + 0.02 * b)
            elif s.startswith("chorus"):
                put(s, b, GROOVE["stop"][0] if b == 7 and s != "chorus4" else GROOVE["big" if s == "chorus4" else "call"][b % 2])
            elif s == "tag":
                put(s, b, LAST[0] if b == 3 else GROOVE["big"][0])
            elif s == "bridge":
                put(s, b, GROOVE["half"][1 if b % 4 else 0] if b < 8 else RISE[b - 8])
            elif s == "verse2":
                if b < 7:
                    put(s, b, GROOVE["verse2"][0])
            elif s == "end":
                if b == 0:
                    put(s, b, {KICK: "X.......X.......", SNARE: "X.......X.......", CRASH: "X.......X.......", CRASH2: "X.......X.......", TOMS[4]: "....xxXX........"})
            else:
                put(s, b, GROOVE[s][b % len(GROOVE[s])])
    # "Sechzig." And off they go.
    out += [(START["riff"] - 0.5 * EIGHTH * k, d, 88 + 8 * (4 - k)) for k, d in ((4, SNARE), (3, SNARE), (2, TOMS[1]), (1, TOMS[4]))]
    return sorted(out)


def drums(folder):
    """Played by FluidSynth, from the sound font that the puppet film uses."""
    import music
    music.midi(folder + "/drums.mid", 16, 128, [(t, 0.3, d, v) for t, d, v in beats()], [])
    subprocess.run(["fluidsynth", "-ni", "-q", "-r", str(SR), "-g", "0.5", "-R", "0", "-C", "0", "-O", "float", "-T", "wav", "-F", folder + "/drums_raw.wav", music.SOUNDFONT, folder + "/drums.mid"], check=True)
    sr, x = wavfile.read(folder + "/drums_raw.wav")
    os.remove(folder + "/drums_raw.wav")
    x = np.pad(x.astype(np.float64).T, ((0, 0), (0, max(0, N - len(x)))))[:, :N]
    # A compressor beside it makes them bigger.
    e = np.sqrt(filt(np.abs(x).mean(0) ** 2, "low", 18, 1).clip(1e-9))
    k = np.minimum(1, (0.06 / e) ** 0.7)
    return x + 0.8 * x * k * 2.0


# --------------------------------------------------- what nobody wants to hear
TONE = 1018.9                                           # so that what it settles on is a B: at home in C, D, E minor and G, and a nuisance


def howl():
    """The amplifier of the lecture hears itself. This is its loop, slowed
    down until what would be 98 MHz is a B; the capacitor is what the film
    shows at this moment."""
    out = np.zeros(N)
    for a, b in ((START["howl"] - 0.3, score.OFF + 1.2), (score.AGAIN, score.AGAIN + score.AGAIN_FOR + 0.3)):
        i, j = round(a * SR), round(b * SR)
        t, keys = np.arange(i, j) / SR, np.arange(a, b + 0.01, 0.001)
        # Eight steps for every sample, or the fast poles were too fast.
        cc = np.interp(a + np.arange((j - i) * 8) / (8 * SR), keys, [score.cap(v) for v in keys])
        y = circuits.follow(np.zeros(len(cc)), 1 / (8 * SR), cc, circuits.crossing(score.HOWLING)[0] / TONE, 2e-4)
        y = resample_poly(y, 1, 8)[:j - i]
        out[i:j] = filt(y, "high", 200, 2) * np.clip((t - a) / 0.05, 0, 1) * np.clip((b - t) / 0.1, 0, 1)
    return out


def make(job):
    folder, name = job
    x = {"rhythm1": lambda: rhythm(1), "rhythm2": lambda: rhythm(2), "gated": gated, "phased": phased, "electrons": electrons, "clean": clean, "twins": twins, "lead": lambda: alone(lead_notes(), 5000),
         "mirror": lambda: alone(mirror_notes(), 6000), "bass": bass, "drums": lambda: drums(folder), "howl": howl}[name]()
    wavfile.write(f"{folder}/{name}.wav", SR, np.asarray(x, np.float32).T)
    return f"{name}: peak {np.abs(x).max():.3f}"


NAMES = ("rhythm1", "rhythm2", "gated", "phased", "electrons", "clean", "twins", "lead", "mirror", "bass", "drums", "howl")


def main(folder, *names):
    os.makedirs(folder, exist_ok=True)
    with ProcessPoolExecutor(int(os.environ.get("THREADS", 4))) as pool:
        for r in pool.map(make, [(folder, n) for n in names or NAMES]):
            print(r, flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
