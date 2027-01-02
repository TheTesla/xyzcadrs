"""Every noise of the puppet film, computed like its pictures: wood, metal and
glass are resonators that something strikes, snow and chips are many small
cracks, cloth and breath are shaped noise.

    make("knock", seed)    -> mono, 48 kHz
"""

import math
import threading
import zlib

import numpy as np
from scipy.signal import butter, lfilter, sosfilt

SR = 48000
TAU = 2 * math.pi
KINDS = {}


class Dice(threading.local):
    """Random numbers. Every thread has its own: whoever mixes two films at the
    same time still hears the same noises every time."""

    def __init__(self):
        self.start()

    def start(self, name="", seed=8):
        self.now = np.random.default_rng([zlib.crc32(name.encode()), seed])

    def __getattr__(self, what):
        return getattr(self.now, what)


rng = Dice()


def sound(level):
    """`level`: how loud it is in its loudest 50 ms, in dB, speech being -20."""
    def add(f):
        KINDS[f.__name__.rstrip("_")] = (f, level)
        return f
    return add


# ----------------------------------------------------------------- material
def samples(seconds):
    return int(seconds * SR)


def clock(seconds):
    return np.arange(samples(seconds)) / SR


def noise(seconds):
    return rng.standard_normal(samples(seconds))


def about(x, share=0.08):
    return x * (1 + share * rng.uniform(-1, 1))


def filt(x, kind, f, order=2):
    return sosfilt(butter(order, f, kind, fs=SR, output="sos"), x)


def low(x, f, order=2):
    return filt(x, "low", f, order)


def high(x, f, order=2):
    return filt(x, "high", f, order)


def band(x, a, b, order=2):
    return filt(x, "band", (a, b), order)


def ring(x, *modes, tail=0.25):
    """What answers when `x` strikes something: (frequency, decay, gain)."""
    x = np.concatenate([x, np.zeros(samples(tail))])
    y = np.zeros(len(x))
    for f, decay, gain in modes:
        r = math.exp(-6.9 / (decay * SR))
        w = TAU * f / SR
        y += gain * lfilter([math.sin(w)], [1, -2 * r * math.cos(w), r * r], x)
    return y


def hits(seconds, *at, width=0.0015):
    """Short strikes at (time, strength)."""
    x = np.zeros(samples(seconds))
    n = samples(width)
    for t, k in at:
        i = samples(t)
        m = min(n, len(x) - i)
        if m > 0:
            x[i:i + m] += k * (np.hanning(n) * (0.6 + 0.4 * rng.standard_normal(n)))[:m]
    return x


def curve(t, *points):
    """Straight lines through (time, value)."""
    a, b = zip(*points)
    return np.interp(t, a, b)


def fall(t, attack, decay):
    """Quickly there, slowly gone."""
    return np.clip(t / attack, 0, 1) * np.exp(-np.maximum(t - attack, 0) * 6.9 / decay)


def tone(f):
    """A sine whose frequency is an array."""
    return np.sin(TAU * np.cumsum(f) / SR)


def pulses(f, sharp=0.9):
    """What vocal cords do: a buzz with the frequency `f` (an array)."""
    p = np.cumsum(f) / SR % 1.0
    return np.where(p < sharp, np.sin(math.pi * p / sharp) ** 2, 0.0) ** 2 - 0.3


def grains(seconds, rate, size=0.0012, spread=0.9):
    """Many small cracks; `rate` per second may change with time."""
    t = clock(seconds)
    k = np.broadcast_to(rate, t.shape)
    x = (rng.random(len(t)) < k / SR) * np.exp(spread * rng.standard_normal(len(t))) * rng.choice((-1, 1), len(t))
    e = np.exp(-np.arange(samples(size * 4)) / samples(size))
    return lfilter(e * rng.standard_normal(len(e)), [1], x)


def moving(x, f, width):
    """A formant that wanders: `f` is an array, `width` its breadth in Hz."""
    y = np.zeros(len(x))
    block = 240
    zi = np.zeros(2)
    for i in range(0, len(x), block):
        w = TAU * f[min(i, len(f) - 1)] / SR
        r = math.exp(-math.pi * width / SR)
        y[i:i + block], zi = lfilter([(1 - r * r) * math.sin(w)], [1, -2 * r * math.cos(w), r * r], x[i:i + block], zi=zi)
    return y


# ------------------------------------------------------------- his keyboard
@sound(-33)
def key():
    x = hits(0.18, (0, 0.7), (0.010, 1.5), (about(0.095, 0.2), 0.5))
    return ring(x, (about(310), 0.05, 1.0), (about(1150), 0.030, 0.8), (about(2500), 0.018, 0.7), (about(4300), 0.012, 0.5), tail=0.05)


@sound(-27)
def enter():
    x = hits(0.30, (0, 0.8), (0.013, 2.2), (0.030, 0.5), (0.047, 0.35), (0.14, 0.7))
    return ring(x, (172, 0.10, 1.5), (about(265), 0.08, 1.2), (about(930), 0.04, 0.8), (about(2100), 0.025, 0.6), (3900, 0.015, 0.4), tail=0.1)


@sound(-28)
def ping():
    """A computer that has news."""
    y = np.zeros(samples(0.75))
    for t0, f in ((0, 1046.5), (0.11, 1568.0)):
        t = clock(0.60)
        x = np.sign(np.sin(TAU * f * t)) * 0.35 + np.sin(TAU * f * t)
        x = x * fall(t, 0.003, 0.55)
        i = samples(t0)
        y[i:i + len(x)] += x
    return low(np.round(y * 14) / 14, 5200)


@sound(-36)
def off():
    """A screen that dies."""
    t = clock(0.9)
    y = 0.5 * tone(curve(t, (0, 7800), (0.28, 900), (0.9, 300))) * fall(t, 0.002, 0.45)
    y += 1.2 * tone(curve(t, (0, 95), (0.1, 48), (0.9, 40))) * fall(t, 0.004, 0.25)
    return y + 0.25 * high(grains(0.9, 900 * np.exp(-t * 7)), 2500)


# ------------------------------------------------------------------- metal
@sound(-30)
def slat():
    x = hits(0.22, (0, 1.0), (0.028, 0.6), (0.065, 0.35), (0.12, 0.2))
    return ring(x, (about(830), 0.16, 0.8), (about(1490), 0.13, 1.0), (about(2270), 0.10, 0.8), (about(3630), 0.07, 0.6), (about(5210), 0.05, 0.4))


@sound(-27)
def blind():
    """All the slats go up."""
    y = np.zeros(samples(1.5))
    t = 0.0
    for i in range(20):
        k = slat()[:samples(0.25)] * (0.5 + 0.5 * rng.random())
        a = samples(t)
        y[a:a + len(k)] += k[:len(y) - a]
        t += 0.062 - 0.0016 * i
    t = clock(1.5)
    return y / max(abs(y)) + 0.10 * band(noise(1.5), 1500, 5000) * curve(t, (0, 0), (0.1, 1), (0.85, 1), (0.95, 0), (1.5, 0))


@sound(-31)
def foil():
    d = about(0.85, 0.2)
    t = clock(d)
    e = np.interp(t, np.linspace(0, d, 9), [0, 1, 0.5, 0.9, 0.35, 0.7, 0.3, 0.15, 0])
    x = grains(d, 80 + 1300 * e, 0.0006, 1.1)
    return high(ring(x, (3100, 0.012, 0.8), (5300, 0.010, 1.0), (7900, 0.008, 0.8), (10900, 0.006, 0.5), tail=0.02), 1800)


@sound(-23)
def bell():
    """The church, far away."""
    f = 233.0
    x = hits(0.02, (0, 1), width=0.004)
    return low(ring(x, *((f * k, d, g) for k, d, g in ((0.5, 5.0, 0.7), (1, 3.8, 1.0), (1.183, 2.8, 0.8), (1.506, 2.2, 0.5), (2.0, 2.6, 0.9), (2.01, 2.4, 0.5), (2.514, 1.4, 0.3),
                                                         (2.662, 1.3, 0.3), (3.011, 1.1, 0.35), (4.166, 0.7, 0.25), (5.43, 0.4, 0.15))), tail=4.5), 2600)


@sound(-47)
def tick():
    """The clock in his room."""
    k = rng.choice((1.0, 0.86))
    return ring(hits(0.03, (0, 1.0), (0.006, 0.5)), (1830 * k, 0.018, 1.0), (3260 * k, 0.012, 0.8), (640 * k, 0.02, 0.5), tail=0.04)


@sound(-28)
def spanner():
    return ring(hits(0.1, (0, 1), (0.03, 0.4)), (2210, 0.5, 1), (3480, 0.4, 0.8), (5120, 0.3, 0.5), tail=0.5)


# -------------------------------------------------------------------- wood
@sound(-24)
def knock():
    x = hits(0.05, (0, 1.0), width=0.003)
    return ring(x, (about(172, 0.03), 0.10, 1.2), (about(331, 0.03), 0.08, 1.0), (about(590, 0.03), 0.05, 0.7), (about(1150), 0.03, 0.4), tail=0.2)


@sound(-25)
def door():
    """It falls into its lock."""
    x = hits(0.30, (0, 0.5), (0.035, 2.2), (0.060, 0.8), (0.14, 0.2))
    y = ring(x, (74, 0.22, 2.0), (128, 0.20, 1.6), (233, 0.14, 1.0), (410, 0.08, 0.6), (980, 0.04, 0.35), (2300, 0.03, 0.25), tail=0.3)
    return y


@sound(-30)
def creak():
    """A hinge: it sticks, slips, sticks."""
    d = about(0.95, 0.15)
    t = clock(d)
    rate = np.interp(t, np.linspace(0, d, 7), [38, 70, 120, 95, 150, 110, 60]) * (1 + 0.05 * np.cumsum(rng.standard_normal(len(t))) / math.sqrt(SR))
    p = np.cumsum(rate) / SR
    x = np.diff(np.floor(p), prepend=0) * (0.6 + 0.5 * rng.random(len(t)))
    y = ring(x, (430, 0.05, 0.7), (770, 0.045, 1.0), (1240, 0.035, 0.9), (1910, 0.03, 0.6), (2950, 0.02, 0.35), tail=0.05)
    return y[:len(t)] * curve(t, (0, 0), (0.08, 1), (d - 0.25, 0.8), (d, 0))


@sound(-24)
def thud():
    t = clock(0.5)
    y = tone(curve(t, (0, 105), (0.07, 58), (0.5, 42))) * fall(t, 0.003, 0.30)
    y += 0.5 * low(noise(0.5), 420) * fall(t, 0.002, 0.14)
    return y + 0.25 * ring(hits(0.25, (0.05, 0.5), (0.09, 0.3), (0.13, 0.2)), (610, 0.04, 1), (1330, 0.03, 0.6))


@sound(-29)
def click():
    return ring(hits(0.05, (0, 1), (0.016, 0.5)), (1400, 0.03, 1.0), (3100, 0.02, 0.8), (260, 0.03, 0.6), tail=0.08)


@sound(-25)
def switch():
    return ring(hits(0.06, (0, 0.5), (0.014, 1.4)), (240, 0.05, 1.1), (1310, 0.035, 1.0), (2900, 0.022, 0.8), (5200, 0.012, 0.4), tail=0.1)


@sound(-27)
def plug():
    t = clock(0.22)
    x = 0.10 * band(noise(0.22), 900, 3800) * curve(t, (0, 0.4), (0.10, 1), (0.13, 0), (0.22, 0))
    return ring(x + hits(0.22, (0.115, 1.6), (0.130, 0.6)), (190, 0.05, 1.0), (430, 0.04, 1.0), (920, 0.03, 0.9), (2150, 0.02, 0.6), tail=0.08)


# ------------------------------------------------------------------- light
@sound(-32)
def buzz():
    t = clock(0.12)
    return high(np.sign(np.sin(TAU * 100 * t)) * (0.4 + 0.6 * (rng.random(len(t)) > 0.2)) * fall(t, 0.002, 0.16), 300)


@sound(-27)
def lamp():
    """A bulb begins to shine."""
    y = ring(hits(0.05, (0, 1), (0.012, 0.6)), (1310, 0.04, 0.8), (2130, 0.30, 0.35), (3170, 0.26, 0.28), (4630, 0.18, 0.2), tail=0.7)
    t = clock(len(y) / SR)[:len(y)]
    return y / max(abs(y)) + 0.10 * np.sin(TAU * 100 * t[:len(y)]) * curve(t, (0, 0), (0.1, 1), (0.7, 0))


@sound(-33)
def squeak():
    d = about(0.19, 0.15)
    t = clock(d)
    f = curve(t, (0, about(1500)), (d * 0.5, about(2150)), (d, about(1750)))
    a = 0.55 + 0.45 * np.sign(np.sin(TAU * 46 * t))
    return (tone(f) + 0.4 * tone(f * 2.01)) * low(a, 400) * np.sin(math.pi * t / d) ** 0.7


# ------------------------------------------------------------------- paper
def pencil(seconds):
    t = clock(seconds)
    x = band(noise(seconds), 1700, 6200) * (0.45 + 0.55 * np.abs(low(noise(seconds), 160)) * 9)
    return x * np.sin(math.pi * np.clip(t / seconds, 0, 1)) ** 0.5


@sound(-37)
def scratch():
    return pencil(about(0.085, 0.4))


@sound(-32)
def stroke():
    return pencil(0.5)


# -------------------------------------------------------------------- food
@sound(-26)
def crunch():
    t = clock(0.30)
    x = hits(0.30, (0, 2.5), (0.030, 1.5), (0.075, 1.0), width=0.002)
    x += grains(0.30, 420 * np.exp(-t * 11), 0.0013, 1.2)
    return ring(x, (900, 0.02, 0.5), (1900, 0.016, 1.0), (3300, 0.012, 0.9), (5600, 0.008, 0.6), tail=0.05)


@sound(-33)
def chew():
    y = np.zeros(samples(1.9))
    for i, t in enumerate((0, 0.36, 0.70, 1.06, 1.40)):
        k = low(crunch(), 3200 - 380 * i)
        a = samples(about(t + 0.001, 0.05))
        y[a:a + len(k)] += k[:len(y) - a] * 0.8 ** i
    return y


# ----------------------------------------------------- what a body can do
@sound(-30)
def gulp():
    t = clock(0.26)
    f = curve(t, (0, 260), (0.07, 120), (0.10, 150), (0.21, 430), (0.26, 300))
    y = tone(f) * curve(t, (0, 0), (0.01, 1), (0.065, 0.5), (0.085, 0), (0.10, 0.8), (0.20, 0.7), (0.26, 0))
    return low(y + 0.5 * hits(0.26, (0.0, 1)), 1100)


@sound(-31)
def jump():
    t = clock(0.35)
    return band(noise(0.35), 300, 2200) * np.sin(math.pi * np.clip(t / 0.35, 0, 1)) ** 2


@sound(-33)
def cloth():
    t = clock(0.30)
    return band(noise(0.30), 700, 5200) * np.sin(math.pi * np.clip(t / 0.30, 0, 1)) ** 2 * (0.7 + 0.3 * np.abs(low(noise(0.30), 60)) * 9)


@sound(-31)
def inhale():
    t = clock(0.55)
    return band(noise(0.55), 900, 3800) * curve(t, (0, 0), (0.38, 1), (0.50, 0.9), (0.55, 0))


@sound(-26)
def blow():
    t = clock(1.0)
    x = low(noise(1.0), 2400) * (1 + 0.5 * np.sin(TAU * 17 * t))
    return high(x, 130) * curve(t, (0, 0), (0.05, 1), (0.65, 0.75), (0.85, 0.15), (1.0, 0))


@sound(-26)
def whistle():
    """A railway man's, with a pea in it."""
    d = 0.62
    t = clock(d)
    w = 33 + 4 * np.sin(TAU * 2 * t)
    p = np.cumsum(w) / SR * TAU
    f = 2870 + 150 * np.sin(p) + 40 * np.sin(2.3 * p)
    y = tone(f) * (0.55 + 0.45 * np.cos(p)) + 0.35 * tone(f * 1.27) * (0.5 - 0.5 * np.cos(p))
    y += 0.12 * band(noise(d), 2200, 5200)
    return y * curve(t, (0, 0), (0.03, 1), (d - 0.06, 0.9), (d, 0))


@sound(-29)
def clap():
    """Some people clap, not quite together."""
    y = np.zeros(samples(0.25))
    for _ in range(6):
        f = rng.uniform(850, 1700)
        x = hits(0.06, (0, 0.6), (0.004, 0.5), (0.009, 1.2), width=0.003)
        k = ring(x, (f, 0.022, 1.0), (f * 1.9, 0.014, 0.6), (f * 3.1, 0.008, 0.3), tail=0.08)
        a = samples(rng.uniform(0, 0.022))
        y[a:a + len(k)] += k * rng.uniform(0.5, 1.0)
    return y


# ----------------------------------------------------------------- animals
def throat(f, formants, breath=0.15):
    """A voice of some animal: pitch and formants change with time."""
    x = pulses(f) + breath * rng.standard_normal(len(f))
    return sum(g * moving(x, np.broadcast_to(a, f.shape), w) for a, w, g in formants)


@sound(-29)
def yawn():
    """Mr Inspector is not convinced."""
    d = 1.35
    t = clock(d)
    f = curve(t, (0, 430), (0.25, 620), (0.70, 560), (1.1, 400), (d, 290)) * (1 + 0.012 * np.sin(TAU * 6 * t))
    y = throat(f, ((curve(t, (0, 420), (0.35, 1050), (0.8, 980), (d, 420)), 130, 1.0), (curve(t, (0, 2300), (0.35, 1900), (0.9, 1350), (d, 900)), 170, 0.7), (3400, 300, 0.25)), 0.22)
    return y * curve(t, (0, 0), (0.12, 0.7), (0.40, 1), (1.0, 0.6), (d, 0))


@sound(-21)
def bark():
    d = about(0.17, 0.12)
    t = clock(d)
    f = curve(t, (0, 330), (0.035, about(620)), (0.09, 520), (d, 240))
    y = throat(f, ((curve(t, (0, 600), (0.05, 1150), (d, 600)), 200, 1.0), (curve(t, (0, 1500), (0.05, 2100), (d, 1400)), 260, 0.8), (3300, 400, 0.4)), 0.6)
    y = np.tanh(2.5 * y / max(abs(y)))
    return y * curve(t, (0, 0), (0.012, 1), (0.10, 0.7), (d, 0))


@sound(-40)
def purr():
    d = 2.2
    t = clock(d)
    x = np.zeros(len(t))
    p = np.cumsum(25 + 1.5 * np.sin(TAU * 0.45 * t)) / SR
    x[np.diff(np.floor(p), prepend=0) > 0] = 1
    return low(ring(x, (85, 0.05, 1.0), (170, 0.04, 0.7), (330, 0.03, 0.4), tail=0.0)[:len(t)], 700) * (0.6 + 0.4 * np.sin(TAU * 0.45 * t)) * np.sin(math.pi * t / d) ** 0.5


# ------------------------------------------------------------ on the street
@sound(-24)
def car(dur=2.5):
    """A small yellow one with two strokes. It coughs before it is quiet."""
    d = dur + 1.0
    t = clock(d)
    rate = curve(t, (0, 62), (dur * 0.5, 52), (dur - 0.2, 27), (dur, 15), (dur + 0.25, 7), (d, 4))
    p = np.cumsum(rate) / SR
    x = np.diff(np.floor(p), prepend=0) * (0.75 + 0.5 * rng.random(len(t)))
    x = x * (t < dur + 0.62)
    y = ring(x, (92, 0.045, 1.4), (178, 0.035, 1.0), (395, 0.022, 0.8), (880, 0.012, 0.5), (1900, 0.008, 0.25), tail=0.0)[:len(t)]
    y += 0.08 * ring(x * (rng.random(len(t)) < 0.6), (2400, 0.03, 1), (3700, 0.025, 0.7), tail=0.0)[:len(t)]
    far = curve(t, (0, 0.10), (dur * 0.6, 0.55), (dur, 1), (d, 1))
    return low(y, 900) * (1 - far) * far * 2 + y * far * far


@sound(-29)
def brake():
    t = clock(0.5)
    f = curve(t, (0, 1480), (0.3, 1620), (0.5, 1540)) * (1 + 0.004 * np.sin(TAU * 31 * t))
    y = tone(f) + 0.5 * tone(f * 1.503) + 0.3 * tone(f * 2.02)
    return y * np.sin(math.pi * np.clip(t / 0.5, 0, 1)) ** 0.6 * (0.8 + 0.2 * np.sign(np.sin(TAU * 62 * t)))


@sound(-25)
def cardoor():
    x = hits(0.16, (0, 1.6), (0.018, 0.9), (0.05, 0.4), (0.08, 0.3), width=0.002)
    return ring(x, (118, 0.12, 1.5), (212, 0.10, 1.1), (430, 0.07, 0.8), (985, 0.05, 0.6), (2300, 0.05, 0.4), (3350, 0.04, 0.25), tail=0.2)


@sound(-33)
def snow():
    """A step in fresh snow: it gives way, then it cracks."""
    d = about(0.24, 0.15)
    t = clock(d)
    e = curve(t, (0, 0), (0.03, 0.7), (0.10, 1), (d, 0))
    x = grains(d, 2600 * e, 0.0010, 0.8)
    y = band(x, 700, 6500) + 0.5 * tone(curve(t, (0, 90), (d, 60))) * e * 0.4
    return y + 0.4 * moving(rng.standard_normal(len(t)) * e, curve(t, (0, 1100), (d, 2100)), 500)


@sound(-36)
def slipper():
    t = clock(0.20)
    y = tone(curve(t, (0, 130), (0.05, 85), (0.2, 70))) * fall(t, 0.005, 0.10)
    return y + 0.35 * band(noise(0.20), 350, 2600) * curve(t, (0, 0), (0.02, 1), (0.06, 0.4), (0.17, 0.25), (0.2, 0))


@sound(-32)
def shoe():
    x = hits(0.10, (0, 1.2), (0.045, 0.6), width=0.003)
    return ring(x, (96, 0.08, 1.2), (190, 0.06, 1.0), (420, 0.04, 0.6), (1250, 0.02, 0.35), (2900, 0.01, 0.15), tail=0.12)


@sound(-24)
def horns():
    """Paper trumpets that unroll."""
    y = np.zeros(samples(1.6))
    for f0, t0, d in ((311, 0.0, 0.95), (247, 0.10, 1.15), (392, 0.22, 0.70), (294, 0.55, 0.8)):
        t = clock(d)
        f = f0 * curve(t, (0, 0.80), (0.07, 1.02), (d * 0.7, 1.0), (d, 0.88)) * (1 + 0.01 * np.sin(TAU * 7 * t + f0))
        x = np.sign(np.sin(TAU * np.cumsum(f) / SR)) + 0.1 * rng.standard_normal(len(t))
        k = ring(x, (1150, 0.006, 1.0), (2500, 0.004, 0.7), (600, 0.008, 0.6), tail=0.0)[:len(t)] * curve(t, (0, 0), (0.04, 1), (d - 0.15, 0.9), (d, 0))
        a = samples(t0)
        y[a:a + len(k)] += k[:len(y) - a]
    return y


# --------------------------------------------------------------------------
def loudness(x):
    """The loudest 50 ms, in dB, weighted a little like the ear does."""
    y = high(x, 90, 1) + 0.6 * high(x, 1700, 1)
    n = samples(0.05)
    p = np.convolve(y * y, np.ones(n) / n)[::240] if len(y) > n else np.array([np.mean(y * y)])
    return 10 * math.log10(max(p.max(), 1e-12))


def make(name, seed=0, **o):
    """The noise `name`, as loud as it should be; every seed a little different."""
    f, level = KINDS[name]
    rng.start(name, seed)
    x = f(**o)
    x = x - np.mean(x)
    n = min(len(x) // 4, 96)
    x[-n:] *= np.linspace(1, 0, n)
    return x * 10 ** ((level - loudness(x)) / 20)


if __name__ == "__main__":
    import sys
    from scipy.io import wavfile
    for name in sys.argv[2:] or KINDS:
        x = np.concatenate([np.concatenate([make(name, i), np.zeros(4800)]) for i in range(3)])
        wavfile.write(f"{sys.argv[1]}/{name}.wav", SR, (x * 3).clip(-1, 1).astype(np.float32))
        print(f"{name:9} {len(make(name)) / SR:5.2f} s  peak {20 * math.log10(max(abs(make(name)))):6.1f} dB")
