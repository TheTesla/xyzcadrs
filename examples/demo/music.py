"""The sound of the film, a function of time as well: nothing is sampled,
every tone and noise is computed here::

    python music.py out.wav
"""

import math
import sys

import numpy as np
from numba import njit
from scipy.io import wavfile
from scipy.ndimage import gaussian_filter1d
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt

import script

SR = 48000
BEAT = SR * 60 // script.BPM            # 22500 samples
N = script.BEATS * BEAT
TAU = 2 * math.pi
rng = np.random.default_rng(128)


def hz(note):
    """Frequency of a MIDI note, 69 = 440 Hz."""
    return 440.0 * 2 ** ((np.asarray(note, float) - 69) / 12)


def time(beats):
    return np.arange(int(beats * BEAT)) / SR


def fade(x, start=0.002, end=0.01):
    """No clicks at the ends."""
    a, b = int(start * SR), int(end * SR)
    x = x.copy()
    if a:
        x[..., :a] *= np.linspace(0, 1, a)
    if b:
        x[..., -b:] *= np.linspace(1, 0, b)
    return x


def smooth(t, a, b):
    x = np.clip((np.asarray(t, float) - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


# ---------------------------------------------------------- oscillators
def saw(f, n, phase=0.0):
    """Sawtooth without aliasing; `f` is a number or an array."""
    step = np.broadcast_to(np.asarray(f, float) / SR, (n,))
    p = (phase + np.cumsum(step) - step[0]) % 1.0
    y = 2 * p - 1
    a, b = p < step, p > 1 - step
    u = p[a] / step[a]
    y[a] -= u + u - u * u - 1
    u = (p[b] - 1) / step[b]
    y[b] -= u * u + u + u + 1
    return y


def square(f, n, phase=0.0, width=0.5):
    return 0.5 * (saw(f, n, phase) - saw(f, n, phase + width))


def supersaw(notes, n, voices=7, spread=0.011, width=1.0):
    """Many slightly detuned saws per note, spread from left to right."""
    out = np.zeros((2, n))
    for note in np.atleast_1d(notes):
        for v in range(voices):
            x = 2 * v / (voices - 1) - 1 if voices > 1 else 0.0
            detune = np.sign(x) * abs(x) ** 1.3 * spread
            s = saw(hz(note) * 2 ** detune, n, rng.random())
            pan = x * (1 if v % 2 else -1) * width
            gain = 1.0 - 0.35 * abs(x)
            out[0] += s * gain * math.cos((pan + 1) * math.pi / 4)
            out[1] += s * gain * math.sin((pan + 1) * math.pi / 4)
    return out / math.sqrt(voices * np.size(notes))


def noise(n, channels=1):
    x = rng.standard_normal((channels, n)) * 0.33
    return x[0] if channels == 1 else x


# -------------------------------------------------------------- filters
@njit(cache=True)
def _svf(x, cut, q, kind):
    a = b = 0.0
    y = np.empty_like(x)
    for i in range(len(x)):
        g = math.tan(math.pi * min(cut[i], 21000.0) / 48000)
        k = 1 / q
        h = 1 / (1 + g * (g + k))
        v3 = x[i] - b
        v1 = h * a + g * h * v3
        v2 = b + g * v1
        a, b = 2 * v1 - a, 2 * v2 - b
        y[i] = v2 if kind == 0 else (v1 * k if kind == 1 else x[i] - k * v1 - v2)
    return y


def sweep(x, cut, q=0.8, kind="low"):
    """Filter whose frequency may change from sample to sample."""
    n = x.shape[-1]
    cut = np.broadcast_to(np.asarray(cut, float), (n,)).copy()
    k = {"low": 0, "band": 1, "high": 2}[kind]
    if x.ndim == 1:
        return _svf(x, cut, q, k)
    return np.stack([_svf(c.copy(), cut, q, k) for c in x])


def steep(x, kind, f, order=4):
    return sosfilt(butter(order, f, kind, fs=SR, output="sos"), x)


@njit(cache=True)
def _ring(x, f, decay, gain):
    """Sum of resonators that `x` strikes."""
    y = np.zeros(len(x))
    for f_, d_, g_ in zip(f, decay, gain):
        r = math.exp(-1 / (d_ * 48000))
        c, s = 2 * r * math.cos(2 * math.pi * f_ / 48000), r * r
        a = b = 0.0
        k = g_ * math.sin(2 * math.pi * f_ / 48000)
        for i in range(len(x)):
            v = k * x[i] + c * a - s * b
            y[i] += v
            a, b = v, a
    return y


def room(seconds, dark=5000.0, early=0.012):
    """Answer of a room to a clap: decaying noise, dull towards the end."""
    n = int(seconds * 1.3 * SR)
    t = np.arange(n) / SR
    r = np.random.default_rng(5)
    out = []
    for _ in range(2):
        x = r.standard_normal(n)
        low = sosfilt(butter(1, 500, "low", fs=SR, output="sos"), x) * np.exp(-4.0 * t / seconds)
        mid = sosfilt(butter(1, [500, dark], "band", fs=SR, output="sos"), x) * np.exp(-6.9 * t / seconds)
        high = sosfilt(butter(1, dark, "high", fs=SR, output="sos"), x) * np.exp(-14 * t / seconds)
        y = 0.5 * low + mid + 0.7 * high
        y[:int(early * SR)] *= np.linspace(0, 1, int(early * SR)) ** 2
        out.append(y / math.sqrt((y ** 2).sum()))
    return np.stack(out)


# --------------------------------------------------------------- tracks
class Tracks(dict):
    def __missing__(self, name):
        self[name] = np.zeros((2, N + 8 * BEAT))
        return self[name]


tracks = Tracks()


def put(name, sound, beat, gain=1.0, pan=0.0):
    """Mix a sound into a track; `pan` -1 = left, 1 = right."""
    i = int(round(beat * BEAT))
    track = tracks[name]
    if i < 0:
        sound, i = sound[..., -i:], 0
    n = min(sound.shape[-1], track.shape[1] - i)
    if n <= 0:
        return
    if sound.ndim == 1:
        left, right = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
        sound = np.stack([sound * left, sound * right]) * math.sqrt(2)
    track[:, i:i + n] += sound[:, :n] * gain


# ---------------------------------------------------------------- drums
def kick(length=0.95, low=51.0, punch=1.0):
    t = time(length)
    f = low + 78 * np.exp(-t / 0.034) + 260 * punch * np.exp(-t / 0.0065)
    body = np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / 0.13) * (1 - np.exp(-t / 0.0008))
    click = steep(noise(len(t)), "high", 2200) * np.exp(-t / 0.0045) * 0.9 * punch
    x = np.tanh((body * 1.9 + click) * 1.1) / np.tanh(2.0)
    return fade(x, 0.0, 0.06)


def clap():
    t = time(0.9)
    x = noise(len(t), 2)
    e = sum(np.where(t > d, np.exp(-(t - d) / 0.0045), 0) for d in (0, 0.011, 0.021))
    e = e * 0.8 + np.where(t > 0.029, np.exp(-(t - 0.029) / 0.085), 0)
    y = sweep(x, 1500, 0.9, "band") * 1.6 + sweep(x, 3800, 0.7, "band") * 0.8
    return fade(y * e * 2.0, 0, 0.05)


def hat(decay=0.032, tone=9000):
    t = time(min(1.0, decay * 10 * SR / BEAT))
    metal = sum(square(f, len(t), rng.random()) for f in (3187, 4321, 5419, 6773, 7919, 9241)) / 6
    x = steep(noise(len(t)) * 1.1 + metal * 0.5, "high", tone * 0.85)
    return fade(x * np.exp(-t / decay), 0.0005, 0.01)


def snare():
    t = time(0.5)
    tone = np.sin(TAU * np.cumsum(185 + 90 * np.exp(-t / 0.012)) / SR) * np.exp(-t / 0.055)
    x = sweep(noise(len(t)), 2600, 0.5, "band") * np.exp(-t / 0.075) * 2.4
    return fade(np.tanh(tone * 0.9 + x), 0, 0.03)


def crash(seconds=3.2):
    t = np.arange(int(seconds * SR)) / SR
    x = noise(len(t), 2)
    metal = sum(np.sin(TAU * f * t + rng.random() * 6) * np.exp(-t / d) for f, d in
                [(3130, .5), (4217, .7), (5303, .6), (6911, .8), (8123, .5), (9377, .6)]) * 0.05
    y = steep(x, "high", 3600) * (np.exp(-t / 0.75) * 0.8 + np.exp(-t / 0.05) * 0.7) + metal
    return fade(y, 0, 0.3)


def boom(seconds=2.2, start=92.0, end=31.0):
    """Impact: a deep fall and a burst of dull noise."""
    t = np.arange(int(seconds * SR)) / SR
    f = end + (start - end) * np.exp(-t / 0.16)
    low = np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / (0.36 * seconds))
    dirt = sweep(noise(len(t), 2), 200 + 5200 * np.exp(-t / 0.07), 0.6) * np.exp(-t / 0.22)
    return fade(np.tanh(low * 1.7) * 0.85 + dirt * 1.1, 0.0005, 0.3)


def riser(beats, start=250.0, end=9000.0, curve=1.6):
    n = int(beats * BEAT)
    u = np.linspace(0, 1, n)
    f = start * (end / start) ** (u ** 1.2)
    x = sweep(noise(n, 2), f, 1.7, "band") * u ** curve * 2.0
    return fade(x, 0.01, 0.004)


def whoosh(beats, low=300.0, high=3600.0, peak=0.5):
    n = int(beats * BEAT)
    u = np.linspace(0, 1, n)
    e = np.where(u < peak, (u / peak) ** 2, ((1 - u) / (1 - peak)) ** 1.6)
    x = sweep(noise(n, 2), low + (high - low) * e, 1.3, "band") * e * 2.0
    pan = np.linspace(-0.8, 0.8, n)
    return x * np.stack([np.sqrt(0.5 - pan / 2), np.sqrt(0.5 + pan / 2)]) * 1.4


# ----------------------------------------------------- notes of the song
# Four bars F minor: i VI III VII, written as MIDI notes.
FM = [[41, 53, 56, 60, 63, 65], [37, 53, 56, 61, 63, 68], [44, 51, 56, 60, 63, 67], [39, 51, 55, 58, 65, 67]]
# The bright one for the second drop: VI VII i III.
UP = [[37, 53, 56, 61, 63, 68], [39, 55, 58, 63, 65, 70], [41, 56, 60, 65, 67, 72], [44, 56, 60, 63, 67, 72]]
# (beat in the bar, length, note)
HOOK = [
    [(0, .75, 77), (.75, .75, 75), (1.5, .5, 72), (2, .5, 75), (2.5, .5, 77), (3, 1, 80)],
    [(0, .75, 77), (.75, .75, 75), (1.5, .5, 73), (2, .5, 75), (2.5, .5, 77), (3, 1, 72)],
    [(0, .75, 75), (.75, .75, 72), (1.5, .5, 68), (2, .5, 72), (2.5, .5, 75), (3, 1, 77)],
    [(0, .75, 79), (.75, .75, 77), (1.5, .5, 75), (2, .5, 77), (2.5, .5, 79), (3, .5, 82), (3.5, .5, 84)],
]
ANTHEM = [
    [(0, .75, 80), (.75, .75, 77), (1.5, 1, 80), (2.5, .5, 82), (3, 1, 84)],
    [(0, .75, 82), (.75, .75, 79), (1.5, 1, 82), (2.5, .5, 84), (3, 1, 87)],
    [(0, .75, 84), (.75, .75, 80), (1.5, 1, 84), (2.5, .5, 82), (3, 1, 80)],
    [(0, .75, 79), (.75, .75, 80), (1.5, 1, 82), (2.5, .5, 84), (3, .5, 80), (3.5, .5, 77)],
]


def pluck(note, beats=0.9, bright=1.0):
    n = int(beats * BEAT)
    t = np.arange(n) / SR
    x = supersaw([note], n, 3, 0.006, 0.5) + 0.35 * square(hz(note) / 2, n, rng.random())
    y = sweep(x, 380 + 8500 * bright * np.exp(-t / 0.06), 1.5) * np.exp(-t / 0.16)
    return fade(y, 0.001, 0.02)


def bell(note, seconds=2.6, bright=1.0):
    """Music box: tuned tines with a hard attack."""
    t = np.arange(int(seconds * SR)) / SR
    f = float(hz(note))
    y = sum(a * np.sin(TAU * f * r * t + p) * np.exp(-t / d) for r, a, d, p in
            [(1, 1.0, 0.75, 0), (2.0, 0.30, 0.45, 1), (3.01, 0.22 * bright, 0.20, 2),
             (5.93, 0.20 * bright, 0.09, 3), (9.2, 0.10 * bright, 0.035, 4)])
    tick = steep(noise(len(t)), "high", 5000) * np.exp(-t / 0.002) * 0.15
    return fade(y * 0.6 + tick, 0.0006, 0.1)


def pad(notes, beats, low=300.0, high=1400.0):
    n = int(beats * BEAT)
    u = np.linspace(0, 1, n)
    x = supersaw(notes, n, 7, 0.009)
    y = sweep(x, low + (high - low) * np.sin(np.pi * np.clip(u, 0, 1)) ** 1.0, 0.7)
    a = int(0.25 * BEAT)
    e = np.minimum(1, np.arange(n) / max(a, 1)) * np.minimum(1, (n - np.arange(n)) / (0.35 * BEAT))
    return y * e


def chord(notes, beats, cut, q=0.8):
    """Supersaw stack for the drops; `cut` is the filter frequency over time."""
    n = int(beats * BEAT)
    x = supersaw(notes, n, 7, 0.0125)
    return fade(sweep(x, cut if np.isscalar(cut) else np.interp(np.linspace(0, 1, n), *cut), q), 0.003, 0.02)


def lead(note, beats, glide=None):
    n = int((beats + 0.10) * BEAT)
    t = np.arange(n) / SR
    f = hz(note) * np.ones(n)
    if glide is not None:
        f = f * (hz(glide) / hz(note)) ** np.exp(-t / 0.018)
    f = f * (1 + 0.0035 * np.sin(TAU * 5.6 * t) * smooth(t, 0.12, 0.3))
    x = np.zeros((2, n))
    for k, v in enumerate((-0.10, -0.045, 0.0, 0.05, 0.095)):
        s = saw(f * 2 ** (v / 12), n, rng.random())
        pan = (-0.7, 0.5, 0, -0.5, 0.7)[k]
        x += np.stack([s * math.cos((pan + 1) * math.pi / 4), s * math.sin((pan + 1) * math.pi / 4)])
    x += 0.8 * square(f, n, 0.0, 0.3)
    x = x / 3.2
    y = sweep(x, 5200 + 8000 * np.exp(-t / 0.14), 0.9)
    e = np.minimum(1, t / 0.004) * np.where(t < beats * BEAT / SR, 1, np.exp(-(t - beats * BEAT / SR) / 0.02))
    return fade(y * e * (0.72 + 0.28 * np.exp(-t / 0.10)), 0.001, 0.005)


def sub(note, beats):
    n = int(beats * BEAT)
    t = np.arange(n) / SR
    x = np.sin(TAU * hz(note) * t) + 0.18 * np.sin(TAU * 2 * hz(note) * t)
    return fade(np.tanh(1.3 * x) * 0.8, 0.004, 0.012)


def growl(note, beats, open_=1.0):
    """Short driving bass note: saw and square through a closing filter."""
    n = int(beats * BEAT)
    t = np.arange(n) / SR
    f = float(hz(note))
    x = saw(f, n) * 0.6 + square(f * 1.004, n, 0.2, 0.35) * 0.5 + 0.35 * np.sin(TAU * f * t + 2.2 * np.sin(TAU * 2 * f * t))
    y = sweep(x, 180 + 3400 * open_ * np.exp(-t / 0.05), 1.9)
    return fade(np.tanh(2.6 * y) * 0.7, 0.002, 0.012)


# ------------------------------------------------------------- effects
def key(strength, k):
    """A mechanical key."""
    t = time(0.25)
    hit = noise(len(t)) * np.exp(-t / 0.0011)
    f = np.array([1850 + 260 * (k % 5), 3900 + 310 * (k % 7), 320 + 30 * (k % 3)], float)
    y = _ring(hit, f, np.array([0.006, 0.004, 0.012]), np.array([0.9, 0.7, 0.9]))
    return fade(y * strength * 1.4, 0, 0.01)


def shot(f):
    """A laser."""
    t = time(1.6)
    sweep_ = f * (1 + 7.0 * np.exp(-t / 0.045) + 0.9 * np.exp(-t / 0.25))
    phase = TAU * np.cumsum(sweep_) / SR
    x = np.sin(phase + 1.8 * np.exp(-t / 0.2) * np.sin(phase * 1.5)) * np.exp(-t / 0.24)
    hum = saw(f / 2, len(t)) * 0.16 * np.exp(-t / 0.5)
    return fade(np.tanh(1.6 * x) * 0.6 + sweep(hum, 1800, 1.0), 0.001, 0.05)


def drill(f):
    """Cutting through metal with light: buzz and sparks."""
    t = time(0.95)
    e = np.exp(-t / 0.16) + 0.25 * np.exp(-t / 0.5)
    buzz = square(f * (1 + 0.5 * np.exp(-t / 0.03)), len(t), 0, 0.2) * np.sin(TAU * 61 * t) ** 2
    sparks = noise(len(t), 2) * (rng.random((2, len(t))) < 0.02 + 0.2 * np.exp(-t / 0.05)) * 3
    y = sweep(buzz, 900 + 5000 * np.exp(-t / 0.1), 2.0) * 0.7 * e + steep(sparks, "high", 3500) * e
    return fade(y, 0.0005, 0.03)


def metal(f=420.0, seconds=1.6, hard=1.0):
    """A struck steel part."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    hit = np.zeros(n)
    hit[:96] = rng.standard_normal(96)
    ratio = np.array([1, 2.32, 3.87, 5.11, 6.6, 8.2, 9.9])
    y = _ring(hit, f * ratio, seconds * 0.22 / ratio ** 0.6, np.array([1, .8, .7, .6, .5, .4, .3]) * hard)
    return fade(y * 0.55 / max(1e-9, np.abs(y).max()) * (1 + 0 * t), 0, 0.05)


def morph(up=1.0, seconds=0.55):
    """The thing changes: a rubbery zap."""
    t = np.arange(int(seconds * SR)) / SR
    f = 190 * up * (1 + 3.2 * np.exp(-t / 0.05)) * (1 + 0.18 * np.sin(TAU * 13 * t) * np.exp(-t / 0.2))
    x = np.sin(TAU * np.cumsum(f) / SR) + 0.4 * saw(f * 1.01, len(t))
    return fade(sweep(x, 500 + 6000 * np.exp(-t / 0.08), 2.2) * np.exp(-t / 0.15) * 0.8, 0.001, 0.05)


def drop_(f=640.0):
    """A drop of metal parts from the others."""
    t = time(0.45)
    g = f * (0.55 + 0.75 * (1 - np.exp(-t / 0.035)))
    return fade(np.sin(TAU * np.cumsum(g) / SR) * np.exp(-t / 0.055), 0.002, 0.02)


def tick(k, hard=1.0):
    """Escapement of a watch: tick and tock differ."""
    t = time(0.3)
    hit = noise(len(t)) * (np.exp(-t / 0.0006) + 0.5 * np.where(t > 0.0075, np.exp(-(t - 0.0075) / 0.0005), 0))
    f = np.array([2350, 3720, 5480, 7900], float) * (1.0 if k % 2 == 0 else 0.86)
    y = _ring(hit, f, np.array([0.010, 0.007, 0.006, 0.004]), np.array([1, .9, .8, .6]))
    return fade(y * hard * 1.2, 0, 0.02)


def pop(note):
    """A foil balloon jumps into shape: air, rubbery tone, crackling foil."""
    t = time(1.1)
    air = sweep(noise(len(t), 2), 900 + 5200 * smooth(t, 0, 0.13), 0.9, "band")
    air = air * np.where(t < 0.12, (t / 0.12) ** 1.5, np.exp(-(t - 0.12) / 0.05)) * 1.3
    f = hz(note) * (0.45 + 0.55 * smooth(t, 0.0, 0.10)) * (1 + 0.03 * np.sin(TAU * 17 * t) * np.exp(-t / 0.1))
    tone = np.sin(TAU * np.cumsum(f) / SR + 0.8 * np.sin(TAU * 0.5 * np.cumsum(f) / SR))
    tone = tone * np.minimum(1, t / 0.01) * np.exp(-t / 0.20) * 0.8
    foil = noise(len(t), 2) * (rng.random((2, len(t))) < 0.035 * np.exp(-t / 0.12)) * 4.5
    foil = steep(foil, "high", 3000) * 0.8
    thump = np.sin(TAU * np.cumsum(60 + 120 * np.exp(-t / 0.02)) / SR) * np.exp(-t / 0.08) * 0.7
    return fade(air + tone + foil + thump, 0.0005, 0.05)


def cannon():
    """Confetti: a dull shot and a cloud of paper."""
    t = np.arange(int(2.8 * SR)) / SR
    thud = np.sin(TAU * np.cumsum(52 + 130 * np.exp(-t / 0.018)) / SR) * np.exp(-t / 0.13)
    blast = sweep(noise(len(t), 2), 500 + 6500 * np.exp(-t / 0.05), 0.7) * np.exp(-t / 0.09) * 1.8
    paper = noise(len(t), 2) * (rng.random((2, len(t))) < 0.012 * np.exp(-t / 0.8)) * 3
    return fade(thud + blast + steep(paper, "high", 4500) * smooth(t, 0, 0.25) * 0.7, 0.0005, 0.3)


def leak(beats):
    """The last letter loses its air. Lips of foil, flying around, and then
    past the listener: the way is that of `act` in word.rs."""
    n = int(beats * BEAT)
    t = np.arange(n) / SR
    a = np.arange(n) / BEAT
    u = np.minimum(a / 3.1, 1)
    far = np.interp(a, [0, 1, 1.5, 2, 2.3, 2.5, 2.7, 2.8, 2.9, 3, 3.1, 3.5],
                    [9.5, 8.1, 7.5, 5.6, 4.1, 3.0, 2.0, 1.5, 1.05, 0.9, 1.3, 4.5])
    side = np.interp(a, [0, 0.4, 0.7, 1, 1.3, 2, 2.4, 2.6, 2.8, 3],
                     [0.5, 0.35, 0.1, -0.05, 0.05, 0.12, 0.2, 0.35, 0.7, 1])
    far, side = (gaussian_filter1d(x, 0.04 * BEAT, mode="nearest") for x in (far, side))
    # What comes closer sounds higher. More so here than in real life.
    shift = 1 - 6 * np.gradient(far) * SR / 343
    # The lips flutter, slower as the pressure falls, and not evenly.
    wobble = np.cumsum(rng.standard_normal(n)) / math.sqrt(SR) * 2.2
    wobble = steep(wobble, "high", 1.5, 2)
    f = (150 - 62 * u) * (1 + 0.20 * np.sin(TAU * 3.1 * t) + 0.25 * np.tanh(wobble)) * shift
    p = np.cumsum(f) / SR % 1.0
    flap = np.exp(-p / 0.13) - 0.35
    y = np.tanh(2.2 * flap) + 0.5 * noise(n) * (p < 0.3)
    wah = (620 + 420 * np.sin(TAU * 2.3 * t + 1) + 500 * (1 - u)) * shift
    y = sweep(y, wah, 2.6, "band") * 1.3 + sweep(y, 2.6 * wah, 3.0, "band") * 0.7
    hiss = sweep(noise(n), (4200 - 1500 * u) * shift, 0.9, "band") * (0.4 + 0.7 / far)
    e = smooth(t, 0, 0.05) * (1 - 0.45 * u) * (1 - smooth(a, 3.0, beats))
    # It circles a bit more than one sees.
    turn = 5.4 * a + 0.35 * np.sin(9 * a)
    free = 1 - smooth(a, 1.3, 2.2)
    pan = np.clip(side + 0.45 * np.cos(turn) * free, -1, 1)
    x = (y + hiss) * e * (1 + 0.3 * np.sin(turn) * free) * (8 / far) ** 0.55
    return np.stack([x * np.cos((pan + 1) * np.pi / 4), x * np.sin((pan + 1) * np.pi / 4)]) * 1.1


def flop():
    """It falls down somewhere behind us."""
    t = time(0.25)
    thump = np.sin(TAU * np.cumsum(70 + 90 * np.exp(-t / 0.02)) / SR) * np.exp(-t / 0.045)
    crackle = sweep(noise(len(t)), 1500 + 1500 * np.exp(-t / 0.03), 0.8, "band") * np.exp(-t / 0.035)
    crackle *= 0.5 + 0.5 * (rng.random(len(t)) < 0.15)
    return fade(0.9 * thump + 0.8 * crackle, 0.001, 0.05)


def squeal(beats):
    """Before that: a thin whistle, something is wrong."""
    n = int(beats * BEAT)
    t = np.arange(n) / SR
    u = t / t[-1]
    f = 1900 + 1300 * u ** 2 + 130 * np.sin(TAU * 23 * t) * u
    x = np.sin(TAU * np.cumsum(f) / SR) * 0.35 + sweep(noise(n), f * 1.5, 3.0, "band") * 0.9
    return fade(x * smooth(u, 0, 0.25) * (0.4 + 0.6 * u), 0.01, 0.01)


# --------------------------------------------------------- arrangement
KICKS = []                  # beats, for the sidechain


def drum_kit():
    return {"kick": kick(), "clap": clap(), "hat": hat(), "open": hat(0.13, 8000), "ride": hat(0.20, 10500),
            "snare": snare(), "crash": crash()}


def watch_ticks():
    """Beats at which the escapement moves; the same rule as in the picture."""
    out = [96.0 + i for i in range(16)] + [112.0 + 0.5 * i for i in range(16)]
    n = 1
    while True:
        u = -2 + math.sqrt(4 + 2 * (n - 1))     # 2 u + u² / 2 = n - 1
        if 120 + u >= 126.8:
            return out
        out.append(120 + u)
        n += 1


def intro(kit):
    n = int(13 * BEAT)
    u = np.linspace(0, 1, n)
    low = supersaw([29, 41], n, 5, 0.006)
    put("pad", fade(sweep(low, 70 + 260 * u ** 2, 0.8) * u ** 1.2, 0.5, 0.05), 0, 0.9)
    # Every axis adds a tone to the chord.
    for beat, note, pan in [(4, 53, -0.45), (5, 60, 0.45), (6, 65, 0.0), (7, 68, 0.0)]:
        beats = 12 - beat + 0.3
        m = int(beats * BEAT)
        x = supersaw([note], m, 5, 0.007)
        v = np.linspace(0, 1, m)
        put("pad", fade(sweep(x, 350 + 2600 * np.exp(-v * 9) + 1500 * v ** 3, 1.0), 0.01, 0.1), beat, 0.55, pan)
        if beat < 7:
            put("fx", shot(float(hz(note + 12))), beat, 0.9, pan)
    put("solo", tick(0), 7, 0.9)
    for beat in (7, 11, 15):
        put("fx", boom(1.6, 80, 34), beat, 0.55)
    for i in range(16):
        put("drums", kit["hat"], 8 + 0.25 * i, 0.10 + 0.25 * i / 16, 0.3 * (-1) ** i)
    put("fx", riser(3.0, 300, 5000), 9, 0.35)


def arpeggio(first, last, chords, steps, gain, bright, track="pluck"):
    """Sixteenths over the chords; gain and brightness grow from a to b."""
    for i in range(int((last - first) * 4)):
        beat = first + i / 4
        notes = chords[int(beat // 4) % 4][1:]
        scale = notes + [x + 12 for x in notes]
        k = i / max(1, (last - first) * 4)
        step = steps[i % len(steps)]
        if step is None:
            continue
        accent = 1.0 if i % 4 == 0 else 0.72
        put(track, pluck(scale[step] + 12, 0.8, bright[0] + (bright[1] - bright[0]) * k), beat,
            accent * (gain[0] + (gain[1] - gain[0]) * k), 0.45 * math.sin(i * 1.3))


UPWARD = [0, 2, 4, 1, 3, 5, 2, 4, 6, 3, 5, 7, 4, 6, 5, 2]
THREES = [7, None, 4, 5, None, 2, 7, None, 6, 4, None, 5, 2, 4, 6, 8]


def bass_offbeat(first, last, chords, open_):
    for i in range(int(last - first)):
        root = chords[int((first + i) // 4) % 4][0] - 12
        root += 12 if root < 28 else 0
        put("bass", growl(root, 0.42, open_[0] + (open_[1] - open_[0]) * i / (last - first)), first + i + 0.5)
        put("sub", sub(root, 0.42), first + i + 0.5)


def bass_rolling(first, last, chords, open_=1.0):
    for i in range(int(last - first) * 4):
        if i % 4 == 0:
            continue
        beat = first + i / 4
        root = chords[int(beat // 4) % 4][0] - 12
        root += 12 if root < 28 else 0
        jump = 12 if i % 16 in (11, 15) else 0
        put("bass", growl(root + jump, 0.23, open_ * (1.0 if i % 4 == 2 else 0.75)), beat, 1.0 if i % 4 == 2 else 0.85)
        put("sub", sub(root, 0.23), beat, 0.9)


def beat_(kit, first, last, clap=True, hats=1, ride=False, skip=()):
    for i in range(int(last - first)):
        beat = first + i
        if beat in skip:
            continue
        put("kick", kit["kick"], beat)
        KICKS.append(beat)
        if clap and beat % 2 == 1:
            put("drums", kit["clap"], beat, 0.9)
        if hats:
            put("drums", kit["open"], beat + 0.5, 0.55, 0.15)
        if hats > 1:
            for q, g in ((0, 0.28), (0.25, 0.42), (0.75, 0.42)):
                put("drums", kit["hat"], beat + q, g, -0.25)
        if ride:
            put("drums", kit["ride"], beat, 0.35, -0.3)
            put("drums", kit["ride"], beat + 0.5, 0.22, -0.3)


def roll(kit, parts, up=7.0):
    """Snare roll: list of (from, to, hits per beat), louder and higher."""
    a, b = parts[0][0], parts[-1][1]
    for first, last, rate in parts:
        for i in range(int(round((last - first) * rate))):
            beat = first + i / rate
            k = (beat - a) / (b - a)
            s = kit["snare"]
            pitch = 2 ** (up * k ** 2 / 12)
            m = int(len(s) / pitch)
            put("drums", np.interp(np.arange(m) * pitch, np.arange(len(s)), s), beat, 0.18 + 0.50 * k ** 1.5)


def groove(kit):
    """16 to 48: the line of code and what becomes of it."""
    put("fx", boom(2.0), 12, 0.9)
    put("fx", metal(523, 2.4), 12, 0.6)
    put("pad", pad(FM[0][1:], 4.2, 500, 2400), 12, 0.9)
    arpeggio(12, 16, FM, UPWARD[::2] + UPWARD[1::2], (0.25, 0.5), (0.05, 0.2))
    put("fx", riser(2.0, 400, 7000), 14, 0.45)
    roll(kit, [(15, 15.5, 4), (15.5, 16, 8)], 5)
    beat_(kit, 16, 24, clap=False, hats=1)
    beat_(kit, 24, 32, clap=True, hats=1)
    beat_(kit, 32, 48, clap=True, hats=2, skip=(47,))
    for beat in (16, 32):
        put("drums", kit["crash"], beat, 0.6)
    bass_offbeat(16, 47, FM, (0.35, 0.9))
    arpeggio(16, 48, FM, UPWARD, (0.45, 0.95), (0.18, 0.85))
    for bar in range(4, 12):
        put("pad", pad(FM[bar % 4][1:], 4.25, 380 + 70 * bar, 1100 + 180 * bar), bar * 4, 0.6)
    # The melody, still small.
    for bar in range(8, 11):
        for b, length, note in HOOK[bar % 4]:
            put("bells", bell(note, 1.6, 0.8), bar * 4 + b, 0.55, 0.2)
    for beat, up in [(16, 1.0), (20, 1.19), (24, 1.5), (32, 1.0)]:
        put("fx", morph(up), beat, 0.55)
        put("fx", whoosh(0.9), beat - 0.75, 0.35)
    for beat, f in [(33, 520), (34, 590), (35, 660), (35.12, 700), (36, 780), (37, 880), (38, 990)]:
        put("fx", drop_(f), beat, 0.55, 0.5 * math.sin(beat * 2))
    put("fx", whoosh(2.0, 200, 2500, 0.9), 38.1, 0.4)
    put("fx", metal(180, 2.2), 40, 1.1)
    put("fx", boom(1.4), 40, 0.5)
    for beat, note, pan in [(44, 53, -0.4), (45, 60, 0.4), (46, 65, 0)]:
        put("fx", shot(float(hz(note + 12))), beat, 0.55, pan)
        put("fx", drill(float(hz(note - 12))), beat, 0.95)
        put("fx", metal(340 * 2 ** ((note - 53) / 12), 1.2), beat + 0.45, 0.35, pan)
    roll(kit, [(47, 48, 4)], 4)


def rise(kit):
    """48 to 64: every level of the sponge has 20 times as many cubes."""
    beat_(kit, 48, 56, clap=True, hats=2)
    u = np.linspace(0, 1, 15 * BEAT)
    for bar in range(12, 16):
        length = 4 if bar < 15 else 3.1
        k = (bar - 12) / 4
        put("chords", chord(FM[bar % 4][1:], length, ([0, 1], [350 * 20 ** k, 350 * 20 ** (k + 0.25)]), 1.1), bar * 4,
            0.5 + 0.4 * k)
    bass_offbeat(48, 56, FM, (0.6, 0.2))
    arpeggio(48, 63, FM, UPWARD, (0.7, 1.0), (0.5, 1.3))
    put("fx", riser(15.1, 220, 11000, 2.2), 48, 0.9)
    siren = saw(hz(41) * 2 ** (2.0 * u ** 1.5), len(u)) * u ** 2.5
    put("fx", fade(sweep(siren, 300 + 5000 * u ** 2, 1.2), 0.1, 0.01), 48, 0.20)
    roll(kit, [(48, 52, 1), (52, 56, 2), (56, 60, 4), (60, 63.1, 8)], 9)
    for k, beat in enumerate((48, 52, 56, 58)):
        put("fx", boom(1.3, 110, 40), beat, 0.55)
        for i, note in enumerate((77, 80, 84, 89, 92)):
            put("bells", bell(note + 12 * (k > 1), 1.0, 1.2), beat + 0.0625 * i, 0.5, 0.3 * (i - 2))
    for k, (beat, note) in enumerate([(60, 53), (61, 56), (62, 60)]):
        put("fx", boom(1.0, 150 + 30 * k, 48 + 8 * k), beat, 0.9)
        put("fx", shot(float(hz(note + 12))), beat, 0.7, (-0.5, 0.5, 0)[k])
        put("fx", whoosh(1.0, 400, 5000, 0.25), beat, 0.55)
    # Hold your breath.
    put("solo", whoosh(0.5, 900, 7000, 0.4), 63.12, 0.8)
    put("solo", riser(0.52, 500, 12000, 2.0), 63.48, 1.3)


def first_drop(kit):
    """64 to 96: the flight."""
    put("fx", boom(3.0, 105, 30), 64, 1.5)
    for beat, g in [(64, 1.0), (80, 0.8)]:
        put("drums", kit["crash"], beat, g)
    beat_(kit, 64, 96, hats=2, ride=False)
    for beat in range(80, 92):
        put("drums", kit["ride"], beat + 0.5, 0.30, -0.35)
    bass_rolling(64, 96, FM)
    stabs = [0, 0.75, 1.5, 2.25, 3.0, 3.5]
    for bar in range(16, 24):
        for i, b in enumerate(stabs):
            length = (stabs + [4])[i + 1] - b
            put("chords", chord(FM[bar % 4][1:], length * 0.92, ([0, 0.15, 1], [11000, 7500, 2600]), 0.9), bar * 4 + b, 0.95)
    arpeggio(64, 96, FM, THREES, (0.9, 1.0), (1.0, 1.3))
    before = None
    for bar in range(20, 24):
        for b, length, note in HOOK[bar % 4]:
            put("lead", lead(note, length * 0.95, before), bar * 4 + b, 1.0)
            before = note
    for beat, length in [(71.6, 1.6), (73.2, 2.4), (79.5, 1.6), (83.6, 2.6), (87.5, 1.6)]:
        put("fx", whoosh(length, 250, 4200), beat, 0.75)
    put("fx", morph(0.8, 0.9), 74, 0.7)
    # In the clockwork every sixteenth is a tooth.
    for i in range(0, 32):
        beat = 86.25 + i * 0.25
        if beat < 95 and i % 4 != 3:
            put("fx", metal((740, 990, 880, 1180)[i % 4], 0.35), beat, 0.34, 0.7 * math.sin(i * 2.1))


def breakdown(kit):
    """96 to 128: the watch plays the melody that is still to come."""
    for k, beat in enumerate(watch_ticks()):
        put("ticks", tick(k), beat + 0.015, 1.0 if beat < 112 else 0.85, 0.25 * (-1) ** k)
    for k in range(4):
        beat = 96 + 8 * k
        notes = UP[k]
        last = k == 3
        put("pad", pad(notes[1:], 7.1 if last else 8.3, 260 + 120 * k, 900 + 500 * k), beat, 0.75 + 0.12 * k)
        put("sub", sub(notes[0] - (12 if notes[0] > 40 else 0), 7.0 if last else 7.9), beat, 0.32 + 0.06 * k)
        for b, length, note in ANTHEM[k]:
            if last and 2 * b >= 7:
                continue
            put("bells", bell(note, 3.4), beat + 2 * b, 1.0, 0.15)
            put("bells", bell(note - 12, 3.0, 0.5), beat + 2 * b, 0.35, -0.2)
        # Broken chords below.
        for i in range(14 if last else 16):
            scale = notes[2:] + [x + 12 for x in notes[2:]]
            put("bells", bell(scale[(0, 2, 1, 3, 2, 4, 3, 5)[i % 8]], 1.6, 0.4), beat + 0.5 * i, 0.20, 0.5 * math.sin(i * 1.7))
    for beat in range(112, 120):
        put("fx", boom(0.7, 66, 40), beat, 0.16 + 0.02 * (beat - 112))
    # The movement flies apart ...
    for i, note in enumerate((72, 75, 77, 80, 84, 87, 89)):
        put("fx", metal(float(hz(note)), 2.2), 120 + 0.25 * i, 0.45, 0.35 * (i - 3))
        put("fx", whoosh(0.8, 800, 6000, 0.2), 120 + 0.25 * i, 0.25)
    put("chords", chord(UP[3][1:], 7.0, ([0, 0.7, 1], [260, 1800, 6500]), 1.0), 120, 0.6)
    put("fx", riser(7.0, 240, 10000, 2.0), 120, 0.8)
    roll(kit, [(120, 124, 2), (124, 126, 4), (126, 127, 8)], 8)
    put("fx", riser(1.4, 700, 12000, 3.0), 125.6, 0.8)
    # ... and together again. Silence.
    put("solo", metal(150, 1.1, 1.0), 127, 1.3)
    put("solo", metal(610, 0.5, 1.0), 127, 0.7)
    put("solo", kick(0.5, 60, 1.0), 127, 0.7)
    put("solo", tick(0, 1.0), 127.5, 1.2)


POP_NOTES = [65, 68, 70, 72, 75, 77, 80, 84]


def second_drop(kit):
    """128 to 160: one letter per beat, then all of them."""
    song = {bar: UP[(bar - 34) % 4] for bar in range(32, 40)}
    chords = [song[bar] for bar in range(32, 40)]
    put("fx", boom(3.0, 105, 30), 128, 1.5)
    for beat, g in [(128, 1.0), (136, 1.0), (144, 0.7), (152, 1.0)]:
        put("drums", kit["crash"], beat, g)
    beat_(kit, 128, 136, hats=1)
    beat_(kit, 136, 160, hats=2, ride=True)
    for i, note in enumerate(POP_NOTES):
        put("pops", pop(note), 128 + i, 1.0, 0.15 * (i - 3.5) / 3.5)
        put("bells", bell(note + 12, 1.4, 1.3), 128.02 + i, 0.6)
        if i:
            put("fx", whoosh(0.5, 500, 3000, 0.85), 127.5 + i, 0.3)
    for bar in range(32, 40):
        notes = chords[bar - 32]
        put("chords", chord(notes[1:], 3.97, ([0, 0.1, 1], [14000, 10000, 8000]), 0.8), bar * 4, 1.0)
        root = notes[0] - 12
        root += 12 if root < 28 else 0
        for i in range(16):
            if i % 4:
                put("bass", growl(root, 0.23, 0.9 if i % 4 == 2 else 0.6), bar * 4 + i / 4, 1.0 if i % 4 == 2 else 0.8)
        put("sub", sub(root, 3.97), bar * 4, 0.95)
    before = None
    for bar in range(34, 40):
        for b, length, note in ANTHEM[(bar - 34) % 4]:
            put("lead", lead(note, length * 0.96, before), bar * 4 + b)
            if bar >= 36:
                put("lead", lead(note - 12, length * 0.96), bar * 4 + b, 0.45)
            before = note
    order = [chords[(k - 32) % 8] for k in range(36, 40)]
    for i in range(16 * 4):
        beat = 144 + i / 4
        notes = order[i // 16][1:]
        scale = notes + [x + 12 for x in notes]
        put("pluck", pluck(scale[UPWARD[i % 16]] + 12, 0.8, 1.2), beat, 0.9 if i % 4 == 0 else 0.65, 0.5 * math.sin(i * 1.3))
    for beat in (136, 144, 152, 160):
        put("fx", cannon(), beat, 1.1)
    for turn in (144, 148):
        for i in range(8):
            put("fx", whoosh(0.9, 400 + 90 * i, 2600 + 500 * i, 0.4), turn + 0.25 * i, 0.30, 0.2 * (i - 3.5))
    roll(kit, [(150, 151, 4), (151, 152, 8)], 5)
    roll(kit, [(158, 159, 4), (159, 160, 8)], 6)
    put("fx", riser(4.0, 300, 9000, 2.0), 148, 0.6)
    put("fx", riser(4.0, 300, 9000, 2.0), 156, 0.7)


def ending(kit):
    """160 to 180: the last chord, a leak, and the name."""
    put("fx", boom(2.4, 100, 30), 160, 1.6)
    put("drums", kit["crash"], 160, 1.1)
    put("kick", kit["kick"], 160)
    KICKS.append(160)
    final = [44, 51, 56, 60, 63, 68, 72]
    n = int(4.5 * BEAT)
    t = np.arange(n) / SR
    x = sweep(supersaw(final, n, 7, 0.0125), 300 + 6500 * np.exp(-t / 0.5), 0.8) * np.exp(-t / 0.75)
    put("last", fade(x, 0.002, 0.2), 160, 1.0)
    put("sub", sub(32, 3.0) * np.linspace(1, 0, int(3.0 * BEAT)) ** 1.5, 160, 0.9)
    for i, note in enumerate((80, 84, 87, 92)):
        put("bells", bell(note, 3.6), 160 + 0.02 * i, 0.9, 0.3 * (i - 1.5))
    put("solo", squeal(0.72), 163.5, 0.7, 0.5)
    put("solo", leak(3.35), 164.2, 1.9)
    put("solo", flop(), 167.56, 0.5, 0.6)
    # Light off.
    put("solo", key(1.0, 2), script.BLACK, 1.2)
    put("solo", kick(0.3, 70, 0.6), script.BLACK, 0.25)
    for (beat, _, _), note in zip(script.NAME, POP_NOTES):
        put("bells", bell(note + 12, 2.4), beat, 0.55)
    put("pad", pad([44, 56, 60, 63, 68, 75], 9.0, 300, 1100), 170.6, 0.55)
    for beat, note in [(171, 80), (172, 84), (173.5, 87), (175, 92)]:
        put("bells", bell(note, 3.4, 0.7), beat, 0.5)
    put("solo", tick(1), 177, 0.45)


# ----------------------------------------------------------------- mix
def weighted(x):
    """Filter of ITU-R BS.1770: how loud the ear finds it."""
    a = np.array([[1.53512485958697, -2.69169618940638, 1.19839281085285, 1, -1.69065929318241, 0.73248077421585],
                  [1, -2, 1, 1, -1.99004745483398, 0.99007225036621]])
    return sosfilt(a, x)


def loudest(x, seconds=3.0):
    """Loudness of the loudest passage in LUFS."""
    p = (weighted(x) ** 2).sum(0)
    n = int(seconds * SR)
    c = np.concatenate([[0.0], np.cumsum(p)])
    return -0.691 + 10 * math.log10(((c[n:] - c[:-n]) / n).max() + 1e-12)


def integrated(x):
    p = (weighted(x) ** 2).sum(0)
    n, hop = int(0.4 * SR), int(0.1 * SR)
    c = np.concatenate([[0.0], np.cumsum(p)])
    block = (c[n::hop] - c[:-n:hop][:len(c[n::hop])]) / n
    loud = -0.691 + 10 * np.log10(block + 1e-12)
    gate = -0.691 + 10 * math.log10(block[loud > -70].mean()) - 10
    return -0.691 + 10 * math.log10(block[(loud > -70) & (loud > gate)].mean())


def ducking(depth, back=0.72):
    """Everything makes room for the bass drum."""
    g = np.ones(N + 8 * BEAT)
    n = int(back * BEAT)
    shape = 1 - depth * (1 - smooth(np.arange(n) / n, 0.08, 1.0))
    for beat in KICKS:
        i = int(beat * BEAT)
        g[i:i + n] = np.minimum(g[i:i + n], shape[:len(g) - i])
    return g


def echo(x, beats=0.75, back=0.45, times=6):
    """Echoes that jump from side to side and get duller."""
    out = np.zeros_like(x)
    d = int(beats * BEAT)
    y = x
    for k in range(1, times):
        y = sosfilt(butter(1, [300, 4200], "band", fs=SR, output="sos"), y[::-1])
        if k * d >= x.shape[1]:
            break
        out[:, k * d:] += y[:, :-k * d] * back ** k
    return out


def reverb(x, answer):
    return np.stack([fftconvolve(x[c], answer[c])[:x.shape[1]] for c in (0, 1)])


@njit(cache=True)
def _limit(peak, ceiling, ahead, release):
    """Gain that keeps the peaks below the ceiling, seen ahead of time."""
    n = len(peak)
    need = np.empty(n)
    for i in range(n):
        need[i] = ceiling / peak[i] if peak[i] > ceiling else 1.0
    # Smallest gain within the next samples.
    low = np.empty(n)
    queue = np.empty(n, np.int64)
    a = b = 0
    for i in range(n + ahead):
        if i < n:
            while b > a and need[queue[b - 1]] >= need[i]:
                b -= 1
            queue[b] = i
            b += 1
        j = i - ahead
        if j >= 0:
            while queue[a] < j:
                a += 1
            low[j] = need[queue[a]]
    gain = np.empty(n)
    g = 1.0
    for i in range(n):
        g = min(low[i], g + (1 - g) * release)
        gain[i] = g
    # Average over the time seen ahead, so the gain never jumps.
    out = np.empty(n)
    s = gain[0] * ahead
    for i in range(n):
        s += gain[i] - gain[max(0, i - ahead)]
        out[i] = s / ahead
    return out


def peaks(x):
    """Highest level around each sample, between the samples too."""
    up = np.abs(resample_poly(x, 4, 1, axis=1)).max(0)
    return up.reshape(-1, 4).max(1)


def limit(x, ceiling):
    return x * _limit(peaks(x), ceiling, int(0.004 * SR), 1 / (0.09 * SR))


def stop_tape(x, start, end):
    """Like a turntable that is switched off."""
    a, b = int(start * BEAT), int(end * BEAT)
    u = np.arange(b - a) / (b - a)
    way = a + np.cumsum((1 - u) ** 1.3)
    y = x.copy()
    k = way.astype(int)
    f = way - k
    y[:, a:b] = (x[:, k] * (1 - f) + x[:, k + 1] * f) * (1 - smooth(u, 0.85, 1.0))
    return y


def mute(x, a, b, soft=0.06):
    """Silence from beat a to beat b."""
    t = np.arange(x.shape[1]) / BEAT
    return x * (1 - smooth(t, a, a + soft) * (1 - smooth(t, b - 0.002, b)))


# Loudest passage of each track in LUFS before the sum, and the shares that
# go to the hall and to the echo, the sidechain and the lowest frequency.
MIX = {
    #          level  hall  echo  duck  lowest
    "kick":   (-16.0, 0.00, 0.00, 0.00, 34),
    "drums":  (-16.8, 0.06, 0.00, 0.00, 180),
    "bass":   (-17.0, 0.00, 0.00, 0.90, 80),
    "sub":    (-23.0, 0.00, 0.00, 0.97, 32),
    "chords": (-16.0, 0.16, 0.00, 0.82, 170),
    "pad":    (-22.5, 0.30, 0.00, 0.70, 110),
    "pluck":  (-20.5, 0.18, 0.35, 0.50, 260),
    "lead":   (-15.5, 0.16, 0.26, 0.35, 260),
    "bells":  (-20.0, 0.42, 0.22, 0.25, 240),
    "fx":     (-16.5, 0.22, 0.00, 0.20, 34),
    "pops":   (-16.5, 0.16, 0.00, 0.00, 40),
    "last":   (-16.0, 0.45, 0.20, 0.00, 90),
    "ticks":  (-25.0, 0.20, 0.00, 0.00, 300),
}
# How loud the song may get: beat and dB. The drops need room above the rest.
LEVEL = [(0, 0), (12, 0), (14, -1), (16, -4.5), (31.9, -4), (32, -3), (47.9, -2.5), (48, -2.5), (60, -1), (63, -1),
         (64, 0), (126, 0), (128, -0.8), (135.9, -0.8), (136, 0), (180, 0)]


def shelf(x, f, gain, kind):
    """Raise or lower everything below or above a frequency."""
    part = sosfilt(butter(1, f, kind, fs=SR, output="sos"), x)
    return x + part * (10 ** (gain / 20) - 1)


def mix():
    hall = room(2.6)
    total = np.zeros((2, N + 8 * BEAT))
    sends = np.zeros_like(total)
    echoes = np.zeros_like(total)
    for name, (level, to_hall, to_echo, duck, lowest) in MIX.items():
        x = steep(tracks[name], "high", lowest, 2)
        if name in ("bass", "sub", "kick"):
            x = np.repeat(x.mean(0, keepdims=True), 2, 0)       # deep tones from the middle
        gain = 10 ** ((level - loudest(x)) / 20)
        if duck:
            x = x * ducking(duck)
        x = x * gain
        total += x
        sends += x * to_hall
        echoes += x * to_echo
        print(f"{name:7s} {20 * math.log10(gain):6.1f} dB  peak {np.abs(x).max():.2f}")
    echoes = echo(echoes) * ducking(0.5)
    sends = steep(sends + 0.3 * echoes, "high", 180, 2)
    total += echoes + reverb(sends, hall) * 1.6 * ducking(0.45)
    total = stop_tape(total, 94.0, 95.9)
    for a, b in [(63.1, 64.0), (95.9, 96.0), (127.04, 128.0)]:
        total = mute(total, a, b)
    # Sounds that are heard in the silence too, in a small room.
    keys = np.zeros_like(total)
    for k, (beat, strength) in enumerate(script.keys()):
        y = key(strength, k)
        i = int(beat * BEAT)
        keys[:, i:i + len(y)] += y * 0.16
    solo = tracks["solo"] * 0.42 + keys
    total += solo + reverb(solo, room(0.7, 6000, 0.004)) * 0.28
    total = total[:, :N]
    at, level = zip(*LEVEL)
    total *= 10 ** (np.interp(np.arange(N) / BEAT, at, level) / 20)
    total = shelf(shelf(shelf(total, 90, -1.5, "low"), 2500, 3.0, "high"), 11000, -5.0, "high")
    # A little warmth, then as loud as it should be.
    total = np.tanh(total * 1.25) / 1.25
    dry = total
    gain = 0.0
    for _ in range(5):
        total = limit(dry * 10 ** (gain / 20), 10 ** (-1.6 / 20))
        gain += -11.0 - integrated(total)
    for a, b in [(16, 32), (32, 48), (64, 94), (96, 120), (136, 160)]:
        i, j = a * BEAT, b * BEAT
        less = 20 * np.log10(np.abs(dry[:, i:j]).max() * 10 ** (gain / 20) / np.abs(total[:, i:j]).max())
        print(f"beats {a:3d}-{b:3d}: {integrated(total[:, i:j]):6.1f} LUFS, highest peak lowered by {less:.1f} dB")
    end = np.arange(N) / BEAT
    total *= 1 - smooth(end, script.BEATS - 3.0, script.BEATS - 0.1)
    return total


def main(path):
    kit = drum_kit()
    for part in (intro, groove, rise, first_drop, breakdown, second_drop, ending):
        part(kit)
    total = mix()
    print(f"{integrated(total):.1f} LUFS, peak {20 * math.log10(np.abs(total).max()):.1f} dB, {total.shape[1] / SR:.2f} s")
    wavfile.write(path, SR, (total.T * 32767).round().astype(np.int16))


if __name__ == "__main__":
    main(sys.argv[1])
