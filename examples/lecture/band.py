"""The band. The guitar is calculated from the string to the loudspeaker:

    plucked string -> pickup -> two transistor stages -> cabinet

As long as the signal is small, both transistors stay in the forward active
region and the tone is clean. Turned up, each of them runs into saturation
once in every period, and the flat tops that it cuts are the distortion. So
verse and chorus sound like what they are about.

    band.py OUT_FOLDER           one file per instrument, 48 kHz, float
"""

import math
import os
import random
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "eight"))

import numba
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, resample_poly, sosfilt

import song
import transistor
from song import EIGHTH, LINES, START, at, chords, pitch

SR = 48000
N = round(song.LENGTH * SR)


def filt(x, kind, f, order=2):
    return sosfilt(butter(order, f, kind, fs=SR, output="sos"), x)


def peak(x, f, q, gain):
    """Boost or cut around a frequency (RBJ cookbook)."""
    a, w = 10 ** (gain / 40), 2 * math.pi * f / SR
    k, c = math.sin(w) / (2 * q), math.cos(w)
    return sosfilt(np.array([[1 + k * a, -2 * c, 1 - k * a, 1 + k / a, -2 * c, 1 - k / a]]) / (1 + k / a), x)


# ---------------------------------------------------------------- strings
@numba.njit(cache=True)
def string(out, start, freq, decay, dull, pick, hard, seed, stop, mute_at):
    """A string that is struck (Karplus and Strong, with the fine print): noise
    runs round in a loop as long as a period. `freq` is an array, so that it
    can be bent. `decay`: seconds until it has fallen by 60 dB, `dull`: how
    much faster the treble goes, `pick`: where it is struck, `hard`: how
    bright, `mute_at`: when the hand stops it."""
    np.random.seed(seed)
    size = 4096
    line = np.zeros(size)
    f0 = freq[0]
    p = SR / f0
    n = int(p)
    # The pluck: a burst as long as one period, softened, with the comb that
    # comes from the place of the pick.
    burst = np.random.uniform(-1, 1, n)
    y = 0.0
    for i in range(n):
        y += hard * (burst[i] - y)
        burst[i] = y
    m = max(1, int(pick * n))
    shaped = np.zeros(n)
    for i in range(n):
        shaped[i] = burst[i] - burst[(i - m) % n]
    mean = shaped.mean()
    power = 0.0
    for i in range(n):
        shaped[i] -= mean
        power += shaped[i] ** 2
    k = 1 / math.sqrt(power / n + 1e-12)
    w, low, last_x, ap = 0, 0.0, 0.0, 0.0
    g = 10 ** (-3 * p / SR / decay)
    for i in range(stop):
        if start + i >= len(out):
            break
        f = freq[min(i, len(freq) - 1)]
        d = SR / f - dull                               # the filter takes its time, too
        j = int(d)
        r = d - j
        if r < 0.2:
            r += 1
            j -= 1
        a, b = line[(w - j) % size], line[(w - j - 1) % size]
        # Fractions of a sample by an all-pass: it keeps the treble.
        c = (1 - r) / (1 + r)
        x = c * a + b - c * ap
        ap = x
        if i < n:
            x += shaped[i] * k
        low = x * (1 - dull) + last_x * dull
        last_x = x
        gg = g if i < mute_at else 0.9 * g
        line[w] = low * gg
        out[start + i] += x
        w = (w + 1) % size


@numba.njit(cache=True)
def choke(x, a, n):
    for i in range(n):
        if 0 <= a + i < len(x):
            x[a + i] *= 1 - i / n


def pluck(out, t, midi, dur, vel=1.0, decay=5.0, dull=0.28, pick=0.13, hard=0.55, seed=0, bend=None, vibrato=0.0, mute=False):
    """One note. `bend`: semitones at the start that are pulled up to pitch."""
    n = int((dur + 0.10) * SR)
    f = np.full(n, 440 * 2 ** ((midi - 69) / 12))
    u = np.arange(n) / SR
    if bend:
        f *= 2 ** (bend * np.clip(1 - u / 0.14, 0, 1) ** 1.5 / 12)
    if vibrato:
        f *= 2 ** (vibrato * np.clip((u - 0.18) / 0.25, 0, 1) * np.sin(2 * np.pi * 5.8 * (u - 0.18)) / 12)
    # A string that is struck hard starts a little sharp.
    f *= 1 + 0.0022 * vel * np.exp(-u / 0.09)
    x = np.zeros(n)
    if mute:
        decay, dull, hard = 0.42, 0.62, hard * 0.8
    string(x, 0, f, decay * (110 / f[0]) ** 0.35, dull, pick, hard * (0.55 + 0.45 * vel), seed % 2 ** 31, n, int(dur * SR))
    k = int(0.035 * SR)
    a = int(dur * SR)
    x[a:a + k] *= np.linspace(1, 0, k)
    x[a + k:] = 0
    i = round(t * SR)
    m = min(n, len(out) - i)
    if i >= 0 and m > 0:
        out[i:i + m] += x[:m] * vel


# ------------------------------------------------------------ electronics
def shelf(x, f, gain):
    """More or less of everything below a frequency."""
    return x + (10 ** (gain / 20) - 1) * filt(x, "low", f, 1)


def pickup(x, dark=0.0):
    """A coil with a resonance, and a place under the string."""
    x = x - 0.35 * np.concatenate([np.zeros(38), x[:-38]])
    return shelf(peak(filt(x, "low", 5200), 3000, 1.4, 3.0), 260, dark)


def transistors(x, drive, second=2.2):
    """Two stages, one after the other. The first one cuts off one side of the
    wave, and because it turns the wave upside down, the second one the other.
    Calculated four times as finely, or new tones would fold back."""
    x = resample_poly(x * drive, 4, 1)
    rest = float(transistor.amplify(np.zeros(1))[0][0])
    uce, ubc = transistor.amplify(x)
    y = uce - rest
    sos = butter(1, 30, "high", fs=4 * SR, output="sos")   # the capacitor between them
    y = sosfilt(sos, y)
    y = transistor.amplify(y, second * 0.42)[0] - rest
    return resample_poly(sosfilt(sos, y), 1, 4)[:len(x) // 4]


def cabinet(x, lows=8.0, bright=2.0):
    """Four old loudspeakers in a box. The thirds of an octave are within three
    decibels of what the recorded guitars of the sound font have."""
    x = shelf(filt(x, "high", 72), 230, lows)
    x = peak(x, 105, 1.2, 3.0)
    x = peak(x, 480, 0.9, -3.0)
    x = peak(x, 2400, 1.0, bright)
    return filt(filt(x, "low", 4300, 4), "low", 7000, 2)


def wide(x, seed, depth=0.0016, rate=0.63, delay=0.011):
    """Chorus: the same once more, now a little late, now less."""
    t = np.arange(len(x))
    d = (delay + depth * np.sin(2 * np.pi * rate * t / SR + seed)) * SR
    return np.interp(t - d, t, x)


# ----------------------------------------------------------- what they play
ROOT = {"E": 40, "F#m": 42, "G": 43, "A": 45, "B": 47, "C#m": 49, "D": 50}
OPEN = {"A": (45, 52, 57, 61, 64), "G": (43, 50, 55, 59, 62), "D": (50, 57, 62, 66), "E": (40, 47, 52, 56, 59, 64), "F#m": (42, 49, 54, 57, 61)}
LOUD = ("riff", "chorus1", "break", "chorus2", "chorus3", "tag")


def power(name):
    return (ROOT[name], ROOT[name] + 7, ROOT[name] + 12)


def strokes():
    """What the right hand of the rhythm guitar does: (time, chord, length,
    strength, muted, loud, down). The film reads it, too."""
    out = []
    for s in START:
        for e, n, c in chords(s):
            t = at(s, e)
            if s in LOUD:
                stop = s in ("chorus1", "chorus2", "chorus3") and e in (56, 60)
                if s.startswith("chorus") and 32 <= e < 48:
                    # Minus, null: one blow, and let it ring.
                    out.append((t, c, n * 0.92, 1.0, False, True, True))
                elif s.startswith("chorus") and 48 <= e < 64:
                    hits = (0, 3, 4, 5, 6, 7) if e == 48 else (0, 2, 3, 4)
                    for i, h in enumerate(hits):
                        l = (hits[i + 1] if i + 1 < len(hits) else {48: 8, 56: 5}[e]) - h
                        out.append((t + h * EIGHTH, c, l * EIGHTH * (0.9 if e == 48 or h < 4 else 0.75) / EIGHTH, 1.0 if h in (0, 3, 4) else 0.85, False, True, True))
                elif n < 8:
                    out.append((t, c, n * 0.93, 1.0, False, True, True))
                    if n > 3 and s not in ("tag",):
                        out[-1] = (t, c, 1.6, 1.0, False, True, True)
                        out += [(t + h * EIGHTH, c, 0.8, 0.9, False, True, h % 2 == 0) for h in range(2, n)]
                else:
                    for h in range(n):
                        big = h in (0, 3, 6)
                        out.append((t + h * EIGHTH, c, 0.94 if big else 0.8, 1.0 if big else 0.78, not big and s != "chorus3", True, h % 2 == 0))
            elif s in ("pre1", "pre2"):
                bar = e // 8
                if bar in (0, 2):
                    out += [(t + h * EIGHTH, c, 0.7, 0.75 + 0.03 * h, True, True, True) for h in range(8)]
                elif bar in (1, 3):
                    out += [(t, c, 1.7, 1.0, False, True, True), (t + 2 * EIGHTH, c, 1.7 if bar == 1 else 1.0, 1.0, False, True, True)] if bar == 1 else [(t, c, 2.6, 1.0, False, True, True)]
                elif bar == 4:
                    out += [(t + h * EIGHTH, c, 0.8, 0.85, True, True, True) for h in range(n)]
                else:
                    out.append((t, c, 7.6, 1.0, False, True, True))
            elif s == "solo":
                out += [(t + h * EIGHTH, c, 0.9 if h in (0, 3, 6) else 0.7, 0.8 if h in (0, 3, 6) else 0.6, h not in (0, 3, 6), True, h % 2 == 0) for h in range(n)]
                if e >= 56:
                    out = [q for q in out if q[0] < at("solo", 56)] + [(at("solo", 56), "D", 2.0, 1.0, False, True, True)]
            elif s == "end" and e == 0:
                out.append((t, c, 15.5, 1.0, False, True, True))
    return sorted(out)


def rhythm(seed):
    """One of two tracks that play the same and are never quite together."""
    r = random.Random(seed)
    x = np.zeros(N + SR)
    for i, (t, c, l, v, mute, loud, down) in enumerate(strokes()):
        up = next(song.KEY[s] for s in reversed(START) if t >= START[s] - 1e-6)
        late = r.gauss(0, 0.004)
        for j, p in enumerate(power(c)):
            order = j if down else 2 - j
            pluck(x, t + late + 0.0035 * order, p + up + r.gauss(0, 0.02), l * EIGHTH, v * r.uniform(0.9, 1.0) * (1.0 if j == 0 else 0.8), 6.0, 0.24, 0.10 + 0.05 * r.random(), 0.72,
                  seed * 7919 + i * 31 + j, mute=mute)
    return cabinet(transistors(pickup(x[:N], 9.0), 0.7, 3.2))


def clean(seed=3):
    """Broken chords, small enough for the forward active region."""
    r = random.Random(seed)
    x = np.zeros(N + SR)
    for s in ("verse1", "verse2"):
        for e, n, c in chords(s):
            v = OPEN[c]
            order = (0, 2, 3, 4, 3, 2, 4, 3) if len(v) > 4 else (0, 1, 2, 3, 2, 1, 3, 2)
            for h in range(n):
                p = v[order[h]]
                pluck(x, at(s, e + h) + r.gauss(0, 0.003), p, (n - h if h in (0, 3) else 2.5) * EIGHTH, 0.85 if h in (0, 3, 6) else 0.6, 5.0, 0.20, 0.16, 0.60, seed * 101 + int(e + h) * 7 + len(s))
    for s in ("lab",):
        for e, n, c in chords(s)[:2]:
            for j, p in enumerate(OPEN[c]):
                pluck(x, at(s, e) + 0.014 * j, p, 7.5 * EIGHTH, 0.55, 5.0, 0.20, 0.16, 0.5, 900 + j + e)
    x = pickup(x[:N])
    y = transistors(x, 0.10, 1.0) / 0.10 * 0.5
    y = peak(filt(y, "high", 90), 2800, 0.8, 3.0)
    return filt(y, "low", 6500, 2)


# The lead guitar: where, what, how. "~" trembles, "^" is pulled up to pitch.
MELODY = song.HOOK.replace("um!/A3/2", "um!/A3/3")
SOLO = ("A4^~/6 C#5/1 E5/1 F#5^~/5 E5/1 C#5/1 B4/1 A4/.5 B4/.5 C#5/.5 E5/.5 F#5/.5 E5/.5 C#5/.5 B4/.5 A4/.5 B4/.5 C#5/.5 E5/.5 F#5/.5 A5/.5 F#5/.5 E5/.5 "
        "A5^~/3 F#5/1 A5/3 B5/1 C#6^~/6 B5/1 A5/1 B5/.5 G#5/.5 E5/.5 G#5/.5 B5/.5 C#6/.5 B5/.5 G#5/.5 E5/.5 G#5/.5 B5/.5 E6/.5 D#6/.5 B5/.5 G#5/.5 B5/.5 "
        "C#6/.5 A5/.5 F#5/.5 A5/.5 C#6/.5 A5/.5 F#5/.5 A5/.5 C#6/.5 E6/.5 C#6/.5 A5/.5 E6/.5 F#6/.5 E6/.5 C#6/.5 E6^~/4")


def lead_notes():
    """(time, pitch, seconds, trembles, pulled, loud) of everything that is played alone."""
    out = []

    def hook(s, first, part, up, loud):
        for n in part:
            out.append((at(s, first + n.at), n.pitch + up, n.len * EIGHTH * 0.97, n.len >= 2, n.len >= 3 and loud, loud))
    tune = song.notes(MELODY)
    one, two = [n for n in tune if n.at < 16], [n for n in tune if n.at >= 16]
    hook("riff", 0, tune, 12, True)
    hook("lab", 16, one, 12, False)
    hook("lab", 32, two, 12, True)                      # bars seven and eight
    t = 0.0
    for w in SOLO.split():
        p, l = w.split("/")
        out.append((at("solo", t), pitch(p.strip("^~")), float(l) * EIGHTH * 0.98, "~" in p, "^" in p, True))
        t += float(l)
    # A third above the last chorus.
    for s, first in (("chorus3", 0), ("chorus3", 64)):
        hook(s, first, [song.Note(n.text, "", n.at, n.len, THIRD[n.pitch]) for n in tune], 12 + song.KEY[s], True)
    for e, l, p in ((0, 15, "A5"),):
        out.append((at("end", e), pitch(p) + 2, l * EIGHTH, True, True, True))
    return sorted(out)


THIRD = {pitch(a): pitch(b) for a, b in {"A3": "C#4", "C#4": "E4", "E4": "G#4", "F#4": "A4", "G#3": "B3", "B3": "D4", "D4": "F#4", "F#3": "A3"}.items()}


def lead():
    x, y = np.zeros(N + SR), np.zeros(N + SR)
    for i, (t, p, l, trembles, pulled, loud) in enumerate(lead_notes()):
        pluck(x if loud else y, t, p, l, 0.95, 9.0, 0.10, 0.09, 0.62, 5000 + i, bend=-1.0 if pulled else None, vibrato=0.28 if trembles else 0.0)
    a = cabinet(transistors(pickup(x[:N], 4.0), 1.2, 3.4), 3.0, 2.0)
    b = transistors(pickup(y[:N]), 0.10, 1.0) / 0.10 * 0.55
    b = filt(peak(filt(b, "high", 110), 2800, 0.8, 3.0), "low", 6500, 2)
    return a, b


def bass():
    x = np.zeros(N + SR)
    r = random.Random(4)
    i = 0

    def note(t, p, l, v):
        nonlocal i
        i += 1
        up = next(song.KEY[s] for s in reversed(START) if t >= START[s] - 1e-6)
        p = p + up
        pluck(x, t + r.gauss(0, 0.002), p if p < 52 else p - 12, l * EIGHTH, v, 7.0, 0.42, 0.18, 0.42, 9000 + i)
    for s in START:
        for e, n, c in chords(s):
            p = ROOT[c] - 12
            p = p + 12 if p < 28 else p
            if s.startswith("verse"):
                for h, l in ((0, 2.7), (3, 2.7), (6, 1.8)) if n == 8 else ((0, 2.6), (3, 0.9)):
                    if h < n:
                        note(at(s, e + h), p, l, 0.8)
            elif s == "class":
                continue
            elif s.startswith("pre") and e // 8 in (1, 3):
                for h, l in ((0, 1.8), (2, 1.8)) if e // 8 == 1 else ((0, 2.6),):
                    note(at(s, e + h), p, l, 0.95)
            elif s.startswith("chorus") and 56 <= e < 64:
                for h, l in ((0, 1.8), (2, 0.9), (3, 0.9), (4, 1.2)):
                    note(at(s, e + h), p, l, 1.0)
            elif s == "lab":
                if e >= 40:
                    for h in range(n):
                        note(at(s, e + h), p, 0.9, 0.9)
                elif e < 32:
                    note(at(s, e), p, 7.5, 0.6)
            elif s == "end":
                if e == 0:
                    note(at(s, 0), p, 15, 1.0)
            elif s == "tag" and e >= 24:
                note(at(s, e), p, n * 0.95, 1.0)
            elif s == "solo" and e >= 56:
                if e == 56:
                    note(at(s, e), p, 2, 1.0)
            else:
                for h in range(n):
                    octave = 12 if s in ("chorus3", "solo") and h % 8 == 7 else 0
                    note(at(s, e + h), p + octave, 0.9, 1.0 if h in (0, 3, 6) else 0.85)
    x = filt(x[:N], "low", 2600, 1)
    y = transistors(filt(x, "high", 35), 0.45, 1.6)          # it growls a little
    x = 0.55 * x / np.abs(x).max() + 0.45 * y / np.abs(y).max()
    return peak(peak(filt(x, "high", 38), 90, 0.9, 2.0), 850, 1.0, 2.5)


# ------------------------------------------------------------------ drums
KICK, SNARE, RIM, HAT, PEDAL, OPENED, RIDE, CRASH, CRASH2, BELL = 36, 38, 37, 42, 44, 46, 51, 49, 57, 53
TOMS = (48, 47, 45, 43, 41)


def beats():
    """(time, drum, strength). The film reads it for lights and sticks."""
    out = []

    def hit(s, e, d, v=100):
        out.append((at(s, e), d, v))

    def fill(s, e, kind=0):
        """Half a bar or a whole one over the toms."""
        if kind == 0:
            for k, (d, v) in enumerate(((SNARE, 92), (SNARE, 100), (TOMS[1], 104), (TOMS[1], 96), (TOMS[2], 108), (TOMS[2], 100), (TOMS[4], 114), (TOMS[4], 110))):
                hit(s, e + k * 0.5, d, v)
        else:
            for k in range(8):
                hit(s, e + k * 0.5, SNARE, 66 + 7 * k)
    for s, bars in song.BARS.items():
        for b in range(bars):
            o = 8 * b
            big = s in LOUD or s == "solo"
            if s == "class":
                # Feet and hands of the class: stomp, stomp, clap.
                continue
            if s.startswith("verse"):
                for h in range(8):
                    hit(s, o + h, HAT, 84 if h % 2 == 0 else 62)
                for h in (0, 3, 4) if b % 2 == 0 else (0, 4, 7):
                    hit(s, o + h, KICK, 98)
                for h in (2, 6):
                    hit(s, o + h, RIM if s == "verse1" else SNARE, 92 if s == "verse1" else 88)
                if b == 0:
                    hit(s, o, CRASH, 92)
                if b == 7:
                    for k in range(4):
                        hit(s, o + 6 + k * 0.5, SNARE, 70 + 10 * k)
            elif s.startswith("pre"):
                if b in (0, 2, 4):
                    for h in range(0, 8, 2):
                        hit(s, o + h, KICK, 104)
                    for h in range(8):
                        hit(s, o + h, TOMS[4] if h % 2 == 0 else TOMS[3], 78 + 3 * h)
                elif b == 1:
                    for h in (0, 2):
                        hit(s, o + h, KICK, 115), hit(s, o + h, CRASH, 100), hit(s, o + h, SNARE, 108)
                elif b == 3:
                    hit(s, o, KICK, 120), hit(s, o, CRASH2, 112), hit(s, o, SNARE, 112)
                else:
                    hit(s, o, KICK, 120), hit(s, o, CRASH, 115)
                    fill(s, o + 4, 0)
            elif s == "lab":
                if b in (0, 1):
                    for h in (2, 6):
                        hit(s, o + h, PEDAL, 70)
                elif b in (2, 3):
                    for h in range(8):
                        hit(s, o + h, HAT, 66 if h % 2 == 0 else 48)
                    for h in (0, 4):
                        hit(s, o + h, KICK, 84)
                elif b == 4:
                    hit(s, o, KICK, 118), hit(s, o, CRASH, 112)
                elif b == 5:
                    fill(s, o + 4, 0)
                else:
                    big = True
            if big and s != "end":
                stop = s.startswith("chorus") and b == 7
                last = s == "tag" and b == 3
                if s == "solo" and b == 7:
                    hit(s, o, KICK, 120), hit(s, o, CRASH, 112), hit(s, o, SNARE, 110)
                    continue
                if stop:
                    for h in (0, 2, 3, 4):
                        hit(s, o + h, KICK, 118), hit(s, o + h, SNARE, 112 if h else 0), hit(s, o + h, CRASH2 if h == 4 else CRASH, 112 if h in (0, 4) else 0)
                    continue
                if last:
                    for h in (0, 2, 4):
                        hit(s, o + h, KICK, 122), hit(s, o + h, SNARE, 116), hit(s, o + h, CRASH if h != 2 else CRASH2, 116)
                    for k in range(8):
                        hit(s, o + 6 + k * 0.25, TOMS[min(k // 2 + 1, 4)], 90 + 3 * k)
                    continue
                hats = RIDE if s in ("chorus2", "chorus3", "tag") and b % 12 >= 8 or s == "solo" else OPENED if s in LOUD else HAT
                for h in range(0, 8, 2 if hats == OPENED else 1):
                    hit(s, o + h, hats, 92 if h % 2 == 0 else 70)
                for h in (0, 3, 4) if b % 2 == 0 else (0, 3, 5):
                    hit(s, o + h, KICK, 116 if h == 0 else 106)
                for h in (2, 6):
                    hit(s, o + h, SNARE, 116)
                if b % 4 == 0 or s == "lab" and b == 6:
                    hit(s, o, CRASH if b % 8 == 0 else CRASH2, 112)
                if b % 4 == 3 and s != "lab":
                    fill(s, o + 6, 1) if b % 8 == 3 else None
            if s == "end" and b == 0:
                hit(s, 0, KICK, 124), hit(s, 0, CRASH, 122), hit(s, 0, CRASH2, 118), hit(s, 0, SNARE, 116)
    for k in range(4):                                  # the professor counts on his amplifier
        hit("riff", -8 + 2 * k, PEDAL, 88)
    return sorted(q for q in out if q[2] > 0)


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


def stomps():
    """Feet and hands for the chorus without a band: stomp, stomp, clap."""
    r = np.random.default_rng(6)
    x = np.zeros((2, N))
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    for s, rows in (("class", [8 * b + o for b in range(4) for o in (0, 4)]),):
        for e in rows:
            for h, kind in ((e, "foot"), (e + 1, "foot"), (e + 2, "hand")):
                for who in range(14):
                    a = round((at(s, h) + abs(r.normal(0, 0.009))) * SR)
                    if kind == "foot":
                        y = np.sin(2 * np.pi * np.cumsum(52 + 60 * np.exp(-t / 0.018)) / SR) * np.exp(-t / 0.085) + 0.25 * filt(r.standard_normal(n), "low", 500) * np.exp(-t / 0.03)
                        y *= 1.5
                    else:
                        f = r.uniform(900, 1700)
                        y = filt(r.standard_normal(n), "band", (f * 0.7, min(f * 2.6, 9000)), 1) * np.exp(-t / 0.011) * 3
                    pan = (r.uniform(-0.8, 0.8) + 1) * math.pi / 4
                    g = r.uniform(0.6, 1.0)
                    x[0, a:a + n] += y * g * math.cos(pan)
                    x[1, a:a + n] += y * g * math.sin(pan)
    return x


def make(job):
    folder, name = job
    if name.startswith("rhythm"):
        x = rhythm(int(name[-1]))
    elif name == "lead":
        x, y = lead()
        wavfile.write(f"{folder}/lick.wav", SR, y.astype(np.float32))
    else:
        x = dict(clean=clean, bass=bass, stomps=stomps, drums=lambda: drums(folder))[name]()
    wavfile.write(f"{folder}/{name}.wav", SR, np.asarray(x, np.float32).T)
    return f"{name}: peak {np.abs(x).max():.3f}"


def main(folder, *names):
    os.makedirs(folder, exist_ok=True)
    jobs = [(folder, n) for n in (names or ("rhythm1", "rhythm2", "lead", "clean", "bass", "stomps", "drums"))]
    with ProcessPoolExecutor(int(os.environ.get("THREADS", 4))) as pool:
        for r in pool.map(make, jobs):
            print(r, flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
