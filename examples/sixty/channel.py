"""Inside of a MOSFET, seen by an electron.

The ground is as high as the energy that an electron needs to be there. Between
source and drain there is a hill, and the gate decides how high it is: 60 mV
less at the gate lift it by 60 meV, if everything is as good as it can be.
Nobody runs over that hill. But electrons are warm, they hop about, and a tenth
of them hops 60 meV higher than the rest.
"""

import functools
import math
import random

import numpy as np
from PIL import Image, ImageDraw

import circuits
import hall as H
import inside as I
import puppets                                          # noqa: F401  (what eyes are made of)
import score
import song
from inside import R, caption, charge, letter
from kit import *
from score import word
from song import EIGHTH, START, at

stuff("gate_metal", a="#c3c9d2", rough=0.34, metal=0.45, f0=0.10, clay=0.0008)
stuff("oxide", a="#a9d8e6", rough=0.12, f0=0.06)
stuff("field", a="#ffb222", glow=3.0)
stuff("ruler", a="#e9e2cf", rough=0.5, glow=0.12)
stuff("slate", a="#10131c", rough=0.6)
stuff("bead", a="#35a2ff", rough=0.25, glow=1.1)
stuff("curve_hot", a="#ffb222", glow=6.0)
stuff("bulk", a="#3a4460", rough=0.45, clay=0.001)

DECADE = 0.60                                           # meters for 60 meV: a tenth of the electrons gets that high
WARM = 2.4                                              # kT in rungs of the ladder that `band.hops` plays
RUNG = DECADE / (WARM * math.log(10))
LEFT, RIGHT, DROP = -1.0, 1.0, -0.85                    # edges of the hill, and the level of the drain
GAP = 1.45                                              # from the hill up to the gate
G = 15.0


def height(t):
    """Of the hill, in meters."""
    return DECADE * (1 + (score.REST - score.gate(t)) / circuits.DECADE)


# --------------------------------------------------------------- the ground
def plate(pic, t, x, top, name, color, mat, tone):
    """A name that is let into the front of a block."""
    s = stuff(f"caption_{name}_60", MAP, color, rough=0.28, f0=0.05, clay=0.0010, map=caption(name), size=(0.98, 0.182))
    t.box((0.98, 0.182, 0.08), mat, tuple(t.place.inside((x, top - 1.20, 1.0))), op=CUT)
    pic.thing(tone=tone).box((0.98, 0.182, 0.06), s, (x, top - 1.20, 0.97))


def ground(pic, h, tone=1.0, tilt=0.0, tunnel=False, names=True):
    """Source, hill and drain. The hill has soft flanks: what it is blended
    with lies just below the ground on both sides."""
    low = -3.0
    t = pic.thing(tone=tone)
    t.box((5.4, -low, 2.0), "n_type", (LEFT - 2.65, low / 2, 0), round=0.05)
    t.box((5.4, DROP - low, 2.0), "n_type", (RIGHT + 2.65, (low + DROP) / 2, 0), round=0.05)
    p = pic.thing(Place((0, h, 0), turn(0, 0, -tilt) if tilt else None), tone=tone)
    p.box((RIGHT - LEFT, h - low, 2.0), "p_type", (0, (low - h) / 2, 0), round=min(0.16, 0.45 * h))
    if not tilt and not tunnel:
        p.box((1.5, 1.0, 2.0), "p_type", (LEFT + 0.15, -h - 0.53, 0), k=0.45)
        p.box((1.5, 1.0, 2.0), "p_type", (RIGHT - 0.15, DROP - h - 0.53, 0), k=0.45)
    p.box((20, 20, 1.98), "p_type", op=COMMON, round=0.04)
    if tunnel:
        p.limb((LEFT - 0.5, 0.17 - h, 1.0), (RIGHT + 0.5, 0.17 - h, 1.0), 0.24, 0.24, "p_dark", op=CUT, k=0.02)
    if names:
        for x, top, n in ((-2.6, 0.0, "N"), (0.0, 0.0, "P"), (2.6, 0.0, "N")):
            letter(pic.thing(tone=tone), n, (x, top - 0.72, 1.0), 0.60, 0.058)
        for b, x, n, color, mat in ((t, -2.6, "Source", "#2c66c9", "n_type"), (p, 0.0, "Kanal", "#d8435f", "p_type"), (t, 2.6, "Drain", "#2c66c9", "n_type")):
            plate(pic, b, x, 0.0, n, color, mat, tone)


@functools.lru_cache(None)
def _word(text, w, h, size, ink, back):
    im = Image.new("RGB", (w, h), back)
    H.formula(ImageDraw.Draw(im), w / 2, h / 2 + size * 0.34, text, size, ink, "Fredoka", "m")
    return im


def gate(pic, t, h, tone=1.0, volts=None, pull=1.0):
    """It hangs on the hill, or the hill on it. Every plus is worth 60 mV."""
    u = score.gate(t) if volts is None else volts
    y = h + GAP
    b = pic.thing(tone=tone)
    b.box((2.3, 0.36, 2.1), "gate_metal", (0, y + 0.30, 0), round=0.05)
    b = pic.thing(tone=tone)
    b.box((2.2, 0.10, 2.0), "oxide", (0, y + 0.05, 0), round=0.02)
    p = Place((0, y + 0.30, 1.05))
    case = pic.thing(p, tone=tone)
    case.box((1.72, 0.30, 0.03), "anthracite", round=0.015)
    H.inlay(pic, case, p, H.sheet("gate_name", _word("U_{GS}", 360, 240, 176, (235, 232, 222), H.ANTHRACITE), (0.42, 0.28), rough=0.5), (0.42, 0.28), (-0.62, 0, 0.015), tone)
    H.inlay(pic, case, p, H.sheet("gate_volt", _word("V", 140, 240, 150, (235, 232, 222), H.ANTHRACITE), (0.14, 0.24), rough=0.5), (0.14, 0.24), (0.72, 0, 0.015), tone)
    H.digits(pic, p.moved(-0.42, -0.095, 0.022), f"{u:.2f}".replace(".", ","), 0.19, "line_mv", tone=tone)
    # Plus after plus on the edge, and the field from there to the hill.
    n = u / circuits.DECADE
    for k in range(8):
        r = clamp(n - k + 0.5) if k < 8 else 0
        if r > 0.05:
            charge(pic, (-0.98 + 0.28 * k, y - 0.10, 0.98), (0.0, -0.5), r=0.085 * r, kind="hole", tone=tone)
    f = pic.thing(tone=tone)
    for x in np.linspace(-0.84, 0.84, 7):
        for z in (0.75, -0.75):
            k = 0.5 + 0.5 * math.sin(7 * t - 5 * x + z)
            a, b_ = y - 0.02, h + 0.05
            m = mix(a, b_, (0.9 * t + 0.13 * x * 7) % 1.0)
            f.limb((x, a, z), (x, b_, z), 0.007, 0.007, "field")
            f.ball(0.020 + 0.006 * k, "field", (x, m, z))


def light(pic, k=1.0):
    pic.lamp((-2.8, 4.9, 5.5), (84 * k, 78 * k, 68 * k), 0.35)
    pic.lamp((4.6, 3.4, 4.4), (30 * k, 32 * k, 42 * k), 0.35)
    pic.lamp((0.4, 3.6, -2.6), (26 * k, 16 * k, 8 * k), 0.35)


def world(pic):
    I.world(pic)
    pic.look.update(sky=(0.030, 0.020, 0.060), zenith=(0.012, 0.006, 0.030), ambient=(0.11, 0.10, 0.15), mist=(0.016, 0.010, 0.040))


# ------------------------------------------------------------- electrons
def _crowd():
    r, out = random.Random(6), []
    while len(out) < 40:
        q = (r.uniform(-4.5, -1.55), r.uniform(-0.80, 0.80))
        if all(math.hypot(q[0] - a, q[1] - b) > 2.15 * R for a, b, _ in out):
            out.append((*q, r.random()))
    return sorted(out)


CROWD = _crowd()


def waiting(pic, t, calm=0.0, tone=1.0, without=()):
    """There are always more of them."""
    b = score.beat(t)
    for i, (x, z, s) in enumerate(CROWD):
        if i in without:
            continue
        h = (1 - calm) * 0.07 * abs(math.sin(math.pi * (b + 0.25 * (s > 0.6)))) * (0.4 + 0.6 * s)
        charge(pic, (x, R + h, z), (0.75 - 0.4 * s, 0.35), lids=1.0 if (t * 0.4 + s * 7) % 1.0 < 0.03 else 0.0, kind="electron" if i % 3 else "electron_b", tone=tone)


def flight(u, x0, z, top, hill, seed=0.0):
    """Where an electron is `u` seconds after it has jumped `top` high, and how
    it feels. If that is higher than the hill, it stays over there."""
    up = math.sqrt(2 * top / G)
    if top <= hill:
        v = u - 2 * up
        if u < 0 or v > 0.5:
            return None
        y = G * u * (up - u / 2) if v < 0 else 0.0
        near = smooth(u, 0, up) * 0.18
        return (x0 + near, R + y, z), 0.5 * (v < 0), 20 * math.sin(6 * u) * (v < 0)
    down = math.sqrt(2 * (top - hill) / G)
    land = up + down
    if u < 0:
        return None
    if u < land:
        x = mix(x0, LEFT + 0.35, smooth(u, 0.30 * land, land))
        return (x, R + G * u * (up - u / 2), z), 1.0, 0.0
    # Over there, and down on the other side.
    run = (RIGHT + 0.10 - LEFT - 0.35) / 1.5
    v = u - land
    if v < run:
        return (LEFT + 0.35 + 1.5 * v, hill + R + 0.05 * abs(math.sin(math.pi * v / 0.19 + seed)), z), 0.8, 0.0
    v -= run
    fall = math.sqrt(2 * (hill - DROP) / G)
    if v < fall:
        return (RIGHT + 0.10 + 1.3 * v, R + hill - G * v * v / 2, z), 1.0, -25 * v / fall
    w = v - fall
    x = RIGHT + 0.10 + 1.3 * fall + 1.9 * w
    if x > 5.6:
        return None
    return (x, DROP + R + 0.28 * math.exp(-2.2 * w) * abs(math.sin(math.pi * w / 0.30)), z), 0.9, 0.0


def _starts():
    """Who of the crowd jumps when: nobody twice before he is back."""
    import band
    r, out, busy = random.Random(3), [], {}
    first = [i for i, (x, _, _) in enumerate(CROWD) if x > -3.1]
    for t, k, _, _ in band.hops():
        free = [i for i in first if busy.get(i, -1e9) < t] or first
        # Who gets over stands right before the hill.
        i = max(free, key=lambda i: CROWD[i][0]) if k >= 6 else r.choice(free)
        busy[i] = t + (1.1 if k < 6 else 1.6)
        out.append((t, k, i))
    return out


@functools.lru_cache(None)
def starts():
    return _starts()


def hopping(pic, t, tone=1.0, calm=0.2, hill=None):
    """Every note is an electron."""
    hill = height(t) if hill is None else hill
    away = set()
    for t0, k, i in starts():
        if not -0.1 < t - t0 < 7:
            continue
        x, z, s = CROWD[i]
        q = flight(t - t0, x, z, RUNG * (k + 0.55), hill, s)
        if t - t0 < 1.6 if k >= 6 else q is not None:
            away.add(i)
        if q:
            p, glee, lean = q
            charge(pic, p, (0.7, 0.2), glee=glee, lean=lean, tone=tone, kind="electron" if i % 3 else "electron_b")
    waiting(pic, t, calm, tone, away)


# ------------------------------------------------------ what Boltzmann says
BOARD = Place((-3.05, 1.92, -1.15))


@functools.lru_cache(None)
def _law():
    im = Image.new("RGB", (900, 200), (16, 19, 28))
    H.formula(ImageDraw.Draw(im), 450, 138, "N ~ e^{−E/kT}", 150, (255, 196, 70), "Oswald", "m")
    return im


def counted(pic, t, tone=1.0, curve=None):
    """How many have been how high: a bead for every jump, and in the end the
    curve that they follow."""
    b = pic.thing(BOARD, tone=tone)
    b.box((2.75, 1.62, 0.06), "slate", (0, 0, -0.04), round=0.04)
    left, low, up, side = -1.18, -0.66, 0.146, 0.105
    b = pic.thing(BOARD, tone=tone)
    b.limb((left - 0.08, low - 0.09, 0), (left - 0.08, low + 8.6 * up, 0), 0.008, 0.008, "ruler")
    b.cone(0.028, 0.002, 0.07, "ruler", (left - 0.08, low + 8.75 * up, 0))
    n = [0] * 9
    for t0, k, _ in starts():
        if t0 > START["pre1"]:
            break
        u = (t - t0 - math.sqrt(2 * RUNG * (k + 0.55) / G)) / 0.15
        if u > 0:
            pic.thing(BOARD, tone=tone).ball(0.046 * (1 + 0.5 * math.sin(math.pi * min(u, 1))) * min(1, 0.4 + u), "bead", (left + side * n[k], low + up * k, 0.03))
        n[k] += 1
    pic.thing(BOARD, tone=tone).box((1.62, 0.36, 0.02), H.sheet("boltzmann", _law(), (1.62, 0.36), glow=1.5), (0.46, 0.50, 0.0))
    if curve is not None and t > curve:
        m = clamp((t - curve) / 0.7)
        q = [(left + 0.07 + side * (n[0] - 0.5) * math.exp(-k / WARM), low + up * k) for k in np.linspace(-0.2, 8.4, 25)]
        b = pic.thing(BOARD, tone=tone)
        for i, (p, w) in enumerate(zip(q, q[1:])):
            if i < m * 24:
                b.limb((*p, 0.075), (*w, 0.075), 0.016, 0.016, "curve_hot")


# ---------------------------------------------------- drift and diffusion
def drifting(pic, t, hill, tilt, tone=1.0):
    """What it is not: everybody rolls the same way, downhill."""
    r = random.Random(12)
    for i in range(22):
        z, s, k = r.uniform(-0.75, 0.75), r.uniform(0.9, 1.2), r.random()
        x = LEFT - 0.1 + ((1.5 * s * t + 2.1 * k) % 2.1)
        y = hill - math.tan(math.radians(tilt)) * x
        charge(pic, (x, y + R + 0.01, z), (0.9, -0.2), kind="electron" if i % 3 else "electron_b", tone=tone)


@functools.lru_cache(None)
def _walks():
    """Every eighth a step in any direction. On the left there are always new
    ones, on the right they fall down: so there are fewer and fewer on the way,
    and more go right than left although nobody pushes them."""
    r = random.Random(21)
    now, rows, n, one = [], [], 0, {}
    for e in range(-40, 36):
        for _ in range(3):
            n += 1
            now.append([n, LEFT + 0.10 + 0.25 * r.random(), r.uniform(-0.8, 0.8)])
        for _ in range(6):                              # nobody stands where somebody else is
            for i, p in enumerate(now):
                for q in now[:i]:
                    d = math.hypot(p[1] - q[1], p[2] - q[2])
                    if d < 1.9 * R:
                        k = (0.95 * R / max(d, 1e-3) - 0.5) / 2
                        u, v = k * (p[1] - q[1]), k * (p[2] - q[2])
                        p[1], p[2], q[1], q[2] = p[1] + u, clamp(p[2] + v, -0.88, 0.88), q[1] - u, clamp(q[2] - v, -0.88, 0.88)
        rows.append((e, [tuple(q) for q in now]))
        keep = []
        for q in now:
            a = r.uniform(0, math.tau)
            x, z = q[1] + 0.21 * math.cos(a), q[2] + 0.21 * math.sin(a)
            z = math.copysign(min(abs(z), 1.64 - abs(z)), z)
            if x > LEFT + 0.05 and x < RIGHT - 0.02:
                keep.append([q[0], x, z])
            else:
                one[q[0]] = (e, x, z)                   # where it leaves the hill
        now = keep
    return dict(rows), one


def strolling(pic, t, hill, tone=1.0):
    rows, last = _walks()
    e = (t - START["pre1"]) / EIGHTH
    k, u = math.floor(e), e - math.floor(e)
    there = {i: (x, z) for i, x, z in rows.get(k + 1, [])}
    for i, x, z in rows.get(k, []):
        if i in there:
            a, b = there[i]
        elif i in last:
            _, a, b = last[i]
        else:
            a, b = x, z
        v = smooth(u, 0.0, 0.7)
        charge(pic, (mix(x, a, v), hill + R + 0.055 * math.sin(math.pi * min(u / 0.7, 1)), mix(z, b, v)), (1.3 * clamp((a - x) * 5, -1, 1), 0.0), kind="electron" if i % 3 else "electron_b", tone=tone)
    for i, (e0, x, z) in last.items():                  # and down
        v = (e - e0 - 1) * EIGHTH
        if 0 <= v < 2.2:
            s, h = (1, hill - DROP) if x > 0 else (-1, hill)
            y = max(hill - G * v * v / 2, hill - h)
            charge(pic, (x + s * 1.2 * v, y + R, z), (s, 0.0), glee=0.9 if s > 0 else 0.0, kind="electron" if i % 3 else "electron_b", tone=tone)


# ------------------------------------------------------ one of ten gets over
TEN = [-math.log(1 - (k + 0.5) / 10) / math.log(10) for k in range(10)]     # decades more than they need
ORDER = (3, 7, 0, 5, 8, 2, 9, 1, 6, 4)                  # from behind to the front: the best one is in the middle


def ten(pic, t, t0, hill, tone=1.0):
    """Ten in a row jump at the same time, at least 60 meV high."""
    for i in range(10):
        z, k = -0.86 + 0.191 * i, ORDER[i]
        q = flight(t - t0, LEFT - 0.62, z, DECADE * (1 + TEN[k]), hill, 0.7 * i)
        if t < t0 + 0.02 or q is None:
            b = 0.05 * abs(math.sin(math.pi * score.beat(t)))
            q = (LEFT - 0.62, R + b, z), 0.0, 0.0
        p, glee, lean = q
        charge(pic, p, (0.8, 0.3), r=0.088, glee=glee, lean=lean, kind="electron" if i % 3 else "electron_b", tone=tone)


def falling(pic, t, hill, tone=1.0):
    """Ganz aus ist er nie: every now and then one of them."""
    for k, t0 in enumerate(score.SPARK):
        top = hill + 0.16 + 0.05 * k
        up = math.sqrt(2 * top / G)
        q = flight(t - t0 + up + 0.10, LEFT - 0.55, (0.35, -0.25, 0.1)[k], top, hill, k)
        if q:
            p, glee, lean = q
            charge(pic, p, (0.7, 0.1), r=R * 1.25, glee=glee, lean=lean, tone=tone)
            pic.lamp((p[0], p[1] + 0.25, p[2] + 0.25), (0.5, 1.0, 1.9), 0.06)


# ------------------------------------------------------- the two others
def fins(pic, t, t0, tone=1.0):
    """A FinFET: the channel stands up, and the gate holds it from three
    sides. `t0`: it comes down."""
    b = pic.thing(tone=tone)
    b.box((5.0, 0.6, 3.2), "bulk", (0, -0.3, 0), round=0.06)
    for z in (-0.72, 0.0, 0.72):
        f = pic.thing(tone=tone)
        f.box((4.4, 0.95, 0.20), "n_type", (0, 0.42, z), round=0.03)
    y = 2.4 * (1 - clamp((t - t0) / 0.35)) ** 2
    g = pic.thing(Place((0, y, 0)), tone=tone)
    g.box((1.05, 1.16, 2.5), "gate_metal", (0, 0.62, 0), round=0.05)
    for z in (-0.72, 0.0, 0.72):
        g.box((1.3, 1.02, 0.30), "gate_metal", (0, 0.44, z), op=CUT, round=0.03)
    o = pic.thing(Place((0, y, 0)), tone=tone)
    for z in (-0.72, 0.0, 0.72):
        o.box((1.01, 1.00, 0.295), "oxide", (0, 0.44, z), round=0.03)
        o.box((1.2, 0.96, 0.215), "oxide", (0, 0.41, z), op=CUT, round=0.02)
    # Somebody who wants to know it exactly.
    b_ = score.beat(t)
    for k, (x, z, s) in enumerate(((-1.5, -0.72, 0.2), (-1.75, 0.0, 0.7), (-1.4, 0.72, 0.4), (1.5, 0.0, 0.1), (1.7, 0.72, 0.9))):
        charge(pic, (x, 0.895 + R * 0.8 + 0.10 * abs(math.sin(math.pi * (b_ + s))), z), (0.6 if x < 0 else -0.3, 0.1), r=R * 0.8, tone=tone)


def slope(pic, p, n, tone=1.0, mat="line_mv"):
    """What an instrument says: so many millivolts per decade."""
    b = pic.thing(p, tone=tone)
    b.box((1.78, 0.46, 0.08), "anthracite", round=0.03)
    H.digits(pic, p.moved(-0.78, -0.14, 0.05), f"{n:2d}", 0.28, mat, tone=tone)
    H.inlay(pic, b, p, H.sheet("per_decade", _word("mV/Dekade", 1000, 300, 176, (255, 196, 70), H.ANTHRACITE), (1.0, 0.30), rough=0.5), (1.0, 0.30), (0.34, 0, 0.04), tone)


def digging(pic, t, t0, hill, tone=1.0):
    """A tunnel FET: why climb? `t0`: one of them goes in."""
    for k in range(3):
        u = t - t0 - 0.42 * k
        x = LEFT - 1.1 + 1.9 * u
        if x > 5.0:
            continue
        x = max(x, LEFT - 1.1 - 0.3 * k)
        step = abs(math.sin(math.pi * 2.9 * u)) * 0.045 if u > 0 else 0.0
        y = 0.0 if x < RIGHT + 0.15 else max(-G * ((x - RIGHT - 0.15) / 1.9) ** 2 / 2, DROP)
        p = (x, y + R + step, 0.90)
        charge(pic, p, (0.9, 0.0), glee=0.7 if u > 0 else 0.0, tone=tone)
        if k == 0:
            pic.lamp((x + 0.22, y + 0.28, 1.05), (0.4, 0.34, 0.22), 0.03)


def crossed(pic, p, k, size=1.0, tone=1.0):
    """Wrong! `k` grows from 0 to 1."""
    b = pic.thing(p, tone=tone)
    for i, (x, y) in enumerate(((-1, 1), (1, 1))):
        u = clamp(2 * k - i)
        if u > 0.02:
            a = vec(x, y, 0) * size
            b.limb(tuple(a), tuple(a - 2 * u * a), 0.055 * size, 0.055 * size, "alarm_x")


stuff("alarm_x", a="#ff3320", glow=5.0)
