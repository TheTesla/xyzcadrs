"""Inside of the transistor, seen by an electron.

The ground is as high as the energy that an electron needs to be there (the
edge of the conduction band). The base-emitter voltage lowers the step up to
the base; the base-collector voltage decides how deep it goes down on the
other side. That is why it is a slide in the forward active region. In
saturation it is flat, and the base fills up.
"""

import functools
import math
import random

import numpy as np

import score
import song
from hall import display, formula
import maps
from kit import *
from PIL import Image, ImageDraw

# ------------------------------------------------------------- materials
stuff("n_type", a="#2c66c9", rough=0.28, f0=0.05, clay=0.0010)
stuff("n_dark", a="#1d4690", rough=0.35, f0=0.05)
stuff("p_type", a="#d8435f", rough=0.28, f0=0.05, clay=0.0010)
stuff("p_dark", a="#9c2a42", rough=0.35, f0=0.05)
stuff("letter", a="#f4f1e6", rough=0.4, glow=0.25)
stuff("chute", a="#f2c11f", rough=0.22, f0=0.06)
stuff("rail", a="#e2372b", rough=0.25, f0=0.06)
stuff("electron", a="#35a2ff", rough=0.22, f0=0.06, glow=0.10)
stuff("electron_b", a="#1f86ea", rough=0.22, f0=0.06, glow=0.08)
stuff("hole", a="#ff3d33", rough=0.22, f0=0.06, glow=0.15)
stuff("atom", a="#4d5f86", rough=0.35, metal=0.5)
stuff("bond", a="#27324d", rough=0.5, metal=0.3)
stuff("pipe", a="#c9ccd2", rough=0.25, metal=1.0)
stuff("dust", a="#cfd6e6", rough=1.0)

LEFT, RIGHT, EDGE = -0.55, 0.55, 1.75                   # of the base; the lower end of the slide
DEPTH = 1.0
R = 0.105                                               # of an electron


def heights(t):
    """(base, collector), the emitter is at zero."""
    _, _, _, ube, ubc = score.state(t)
    b = 1.1 * (0.85 - max(ube, 0.15))
    return b, b - min(0.52 * (0.85 - ubc), 1.85)


def world(pic):
    """What never moves: atoms of silicon, far behind."""
    for z, k in ((-3.6, 0), (-5.0, 1)):
        t = pic.thing()
        rows = range(-2, 5)
        cols = range(-7, 8)
        for i in cols:
            for j in rows:
                x, y = i * 1.25 + 0.5 * k, j * 1.15 + 0.45 * k
                t.ball(0.15, "atom", (x, y, z))
        t = pic.thing()
        for i in cols:
            x = i * 1.25 + 0.5 * k
            t.limb((x, -2.3 + 0.45 * k, z), (x, 4.6 + 0.45 * k, z), 0.035, 0.035, "bond")
        for j in rows:
            y = j * 1.15 + 0.45 * k
            t.limb((-8.75, y, z), (8.75, y, z), 0.035, 0.035, "bond")
    pic.look.update(sky=(0.016, 0.026, 0.075), zenith=(0.006, 0.008, 0.03), ambient=(0.10, 0.11, 0.16), haze=0.010, mist=(0.010, 0.016, 0.045),
                    exposure=1.0, vignette=0.3, bloom=0.07)


def letter(t, which, at, h, r):
    """N or P out of round bars."""
    x, y, z = at
    w = h * 0.62
    a, b, c, d = (x - w / 2, y - h / 2, z), (x - w / 2, y + h / 2, z), (x + w / 2, y - h / 2, z), (x + w / 2, y + h / 2, z)
    t.limb(a, b, r, r, "letter")
    if which == "N":
        t.limb(b, c, r, r, "letter")
        t.limb(c, d, r, r, "letter")
    else:
        q = h * 0.27
        t.limb(b, (x + w / 2 - q, y + h / 2, z), r, r, "letter")
        t.limb((x - w / 2, y + h / 2 - 2 * q, z), (x + w / 2 - q, y + h / 2 - 2 * q, z), r, r, "letter")
        t.arc(q, r, 90, "letter", (x + w / 2 - q, y + h / 2 - q, z), rot=turn(0, 0, -90))


@functools.lru_cache(None)
def caption(text):
    im = Image.new("RGBA", (700, 130), (244, 241, 230, 0))
    formula(ImageDraw.Draw(im), 350, 96, text, 104, (244, 241, 230, 255), "Fredoka", "m")
    return im


def block(pic, x0, x1, top, which, name, tone=1.0, low=-3.4):
    """A layer of the crystal with its name."""
    a, b = (("n_type", "n_dark") if which == "N" else ("p_type", "p_dark"))
    t = pic.thing(tone=tone)
    t.box((x1 - x0, top - low, 2 * DEPTH), a, ((x0 + x1) / 2, (top + low) / 2, 0), round=0.07)
    wide = min(x1 - x0, 2.6)
    mid = x1 - wide / 2 if x0 < -1 else x0 + wide / 2 if x1 > 2 else (x0 + x1) / 2
    letter(pic.thing(tone=tone), which, (mid, top - 0.66, DEPTH + 0.01), 0.66, 0.062)
    color, rough = ("#2c66c9", 0.28) if which == "N" else ("#d8435f", 0.28)
    s = stuff(f"caption_{name}", MAP, color, rough=rough, f0=0.05, clay=0.0010, map=caption(name), size=(0.98, 0.182))
    # Let in: on top of the block one would see the edge of the plate.
    t.box((0.98, 0.182, 0.08), a, (mid, top - 1.20, DEPTH), op=CUT)
    pic.thing(tone=tone).box((0.98, 0.182, 0.06), s, (mid, top - 1.20, DEPTH - 0.03))
    return mid


def ground(pic, t, drop=(0, 0, 0), tone=1.0):
    """The three layers and the slide. `drop`: how high above their place they
    still are."""
    yb, yc = heights(t)
    block(pic, -6.2, LEFT - 0.06, drop[0], "N", "Emitter", tone, -3.4 + drop[0])
    block(pic, LEFT, RIGHT, yb + drop[1], "P", "Basis", tone, -3.4 + drop[1])
    block(pic, EDGE, 7.4, yc + drop[2], "N", "Kollektor", tone, -3.4 + drop[2])
    if max(drop) < 0.02:
        slide(pic, yb, yc, tone)
        t = pic.thing(tone=tone)
        # A small ramp up to the base.
        d = unit(vec(0.34, yb, 0))
        t.box((math.hypot(0.34, yb) + 0.04, 0.05, 1.2), "chute", (LEFT - 0.18, yb / 2 - 0.015, 0), rot=turn(0, 0, math.degrees(math.atan2(d[1], d[0]))), round=0.02)
    return yb, yc


def on_slide(x, yb, yc):
    """Its height: level at both ends."""
    u = clamp((x - RIGHT) / (EDGE - RIGHT))
    return yb + (yc - yb) * (0.15 * u + 0.85 * u * u * (3 - 2 * u))


def slide(pic, yb, yc, tone=1.0):
    n = 9
    xs = np.linspace(RIGHT - 0.03, EDGE + 0.08, n + 1)
    t = pic.thing(tone=tone)
    for a, b in zip(xs, xs[1:]):
        p, q = vec(a, on_slide(a, yb, yc) + 0.012, 0), vec(b, on_slide(b, yb, yc) + 0.012, 0)
        d = q - p
        t.box((np.linalg.norm(d) + 0.035, 0.05, 1.50), "chute", tuple((p + q) / 2 - (0, 0.02, 0)), rot=turn(0, 0, math.degrees(math.atan2(d[1], d[0]))), round=0.02, k=0.02)
    t = pic.thing(tone=tone)
    for s in (1, -1):
        for a, b in zip(xs, xs[1:]):
            t.limb((a, on_slide(a, yb, yc) + 0.10, s * 0.76), (b, on_slide(b, yb, yc) + 0.10, s * 0.76), 0.038, 0.038, "rail", k=0.01)


def charge(pic, at, look=(0.6, 0.0), r=R, kind="electron", up=0.0, lids=0.0, glee=0.0, tone=1.0, lean=0.0, fine=True):
    """An electron; its mouth is its sign. Seen from where z is large."""
    yaw = clamp(look[0], -1, 1) * 48
    p = Place(at, turn(yaw, -look[1] * 20, lean))
    t = pic.thing(p, tone=tone)
    t.ball(r, kind)
    if not fine:
        return
    for s in (1, -1):
        e = vec(s * r * 0.36, r * 0.30, r * 0.80)
        t.egg((r * 0.27, r * 0.33 * (1 - 0.8 * lids), r * 0.18), "white", tuple(e))
        t.ball(r * 0.125, "pupil", tuple(e + vec(0.05 * r * look[0], 0.07 * r * look[1], r * 0.125)))
    if glee > 0.3:
        t.egg((r * 0.26, r * 0.20 * glee, r * 0.10), "mouth", (0, -r * 0.30, r * 0.90))
    else:
        t.limb((-r * 0.24, -r * 0.30, r * 0.94), (r * 0.24, -r * 0.30, r * 0.94), r * 0.055, r * 0.055, "letter")
        if kind == "hole":
            t.limb((0, -r * 0.52, r * 0.86), (0, -r * 0.08, r * 0.985), r * 0.055, r * 0.055, "letter")


# ------------------------------------------------------- those who wait
def _crowd():
    r = random.Random(4)
    out = []
    while len(out) < 46:
        q = (r.uniform(-4.4, -0.95), r.uniform(-0.82, 0.82))
        if all(math.hypot(q[0] - a, q[1] - b) > 2.05 * R for a, b, _ in out):
            out.append((*q, r.random()))
    return out


CROWD = _crowd()


def waiting(pic, t, calm=0.0, tone=1.0):
    """Electrons in the emitter; there are always more of them."""
    b = score.beat(t)
    for i, (x, z, s) in enumerate(CROWD):
        h = (1 - calm) * 0.10 * abs(math.sin(math.pi * (b + 0.25 * (s > 0.6)))) * (0.5 + 0.5 * s)
        blink = 1.0 if (t * 0.4 + s * 7) % 1.0 < 0.03 else 0.0
        charge(pic, (x, R + h, z), (0.75 - 0.4 * s, 0.10), lids=blink, kind="electron" if i % 3 else "electron_b", tone=tone)


# --------------------------------------------------------- those who run
LANES = 64
_r = random.Random(7)
_ORDER = list(range(LANES))
_r.shuffle(_ORDER)
_LANE = [((-0.60, 0.20, -0.20, 0.60)[i % 4] + _r.uniform(-0.05, 0.05), _r.random()) for i in range(LANES)]
TRIP = 2.0                                              # seconds from the emitter into the collector


def many(t):
    """How many of the lanes are in use: the collector current."""
    return LANES * clamp(score.state(t)[2] / 5.0)


def running(pic, t, tone=1.0, share=1.0):
    yb, yc = heights(t)
    full = flooded(t)
    for i in range(LANES):
        z, s = _LANE[i]
        u = (t / TRIP + i / LANES) % 1.0
        if _ORDER[i] >= many(t - u * TRIP) * share:
            continue
        # Where: slowly over the base, fast down the slide.
        xs = (-1.75, LEFT - 0.05, RIGHT, EDGE, 6.2)
        us = (0.0, 0.22, 0.44, 0.62, 1.0) if full < 0.3 else (0.0, 0.16, 0.48, 0.72, 1.0)
        x = float(np.interp(u, us, xs))
        y = ramp(x, yb, yc)
        hop = 0.10 * abs(math.sin(math.pi * (u * 9 + s))) if x < RIGHT or x > EDGE + 0.1 else 0.0
        steep = clamp((yb - yc) / 1.3)
        glee = steep if RIGHT - 0.1 < x < EDGE + 0.9 else 0.0
        charge(pic, (x, y + R + hop, z), (0.8, -0.25 * glee), kind="electron" if i % 3 else "electron_b", glee=glee, tone=tone, lean=-14 * glee)


def ramp(x, yb, yc):
    if x <= LEFT - 0.34:
        return 0.0
    if x < LEFT:
        return yb * (x - LEFT + 0.34) / 0.34
    if x <= RIGHT:
        return yb
    return on_slide(x, yb, yc) + 0.03 if x < EDGE else yc


# --------------------------------------------------- the base is flooded
def _pile():
    """Places in the base, from the lowest up. Only those that can be seen."""
    r = random.Random(3)
    out, d = [], 1.90 * R
    for k in range(6):
        for i in range(7):
            for j in range(11):
                x = (i - 3) * d + (k % 2) * d / 2 - d / 4 + r.uniform(-0.012, 0.012)
                z = (j - 5) * d + (k % 2) * d / 2 - d / 4 + r.uniform(-0.012, 0.012)
                y = R + k * d * 0.80
                room = 0.52 - 0.05 * k
                if abs(x) < room and abs(z) < 0.94 - 0.03 * k:
                    hidden = k < 4 and z < 0.94 - 2.6 * d and abs(x) < room - d
                    out.append((y, x, z, r.random(), hidden))
    return sorted(out, key=lambda q: q[0] + 0.03 * q[3])


PILE = _pile()


def flooded(t):
    """0: an empty base, 1: full to the brim."""
    return ease_((score.state(t)[4] + 0.12) / 0.70)


def ease_(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def pile(pic, t, level=None, tone=1.0, around=None):
    """Charge that is stored in the base. `around`: somebody stands in it."""
    yb, _ = heights(t)
    level = flooded(t) if level is None else level
    n = level * len(PILE)
    b = score.beat(t)
    for i, (y, x, z, s, hidden) in enumerate(PILE):
        k = clamp((n - i) / 6)
        if k <= 0.02 or hidden and level > 0.9:
            continue
        if around and math.hypot(x - around[0], z - around[1]) < around[2] and y > 0:
            continue
        j = 0.012 * math.sin(math.tau * (b + s)) + 0.02 * abs(math.sin(math.pi * b)) * (y > 0.5)
        charge(pic, (x, yb + y + j, z), (1.2 * (s - 0.5), 0.3 * math.sin(t * 2 + 9 * s)), r=R * (0.4 + 0.6 * k), kind="electron" if i % 3 else "electron_b",
               lids=1.0 if (t * 0.5 + s * 5) % 1.0 < 0.04 else 0.0, glee=0.6 if s > 0.75 else 0.0, tone=tone, fine=z > -0.5)


# ------------------------------------------------------- the base current
SPOUT = vec(0.0, 2.02, 0.10)


def spout(pic, tone=1.0):
    t = pic.thing(tone=tone)
    t.drum(0.17, 2.0, "pipe", (SPOUT[0], SPOUT[1] + 1.02, SPOUT[2]))
    t.ring(0.17, 0.035, "pipe", (SPOUT[0], SPOUT[1] + 0.04, SPOUT[2]))
    t.drum(0.135, 0.5, "pipe", tuple(SPOUT), op=CUT)


def dripping(pic, t, drops, tone=1.0):
    """Positive charges that fall into the base at these times."""
    yb, _ = heights(t)
    for t0 in drops:
        u = t - t0
        if not -0.25 <= u < 1.6:
            continue
        top, low = SPOUT[1] + 0.12, yb + R
        fall = 0.42
        if u < 0:
            y = top + 0.10 * -u
        elif u < fall:
            y = top - (top - low) * (u / fall) ** 2
        else:
            v = (u - fall) / 0.34
            y = low + 0.16 * 4 * v * (1 - v) * (v < 1)
        k = 1 - ease_((u - 1.1) / 0.45)                 # it gives itself up
        if k > 0.03:
            charge(pic, (SPOUT[0], y, SPOUT[2] + 0.35 * ease_((u - fall) / 0.4)), (0.3 * math.sin(6 * u), 0.4 if u > fall else -0.6), r=R * 1.05 * k, kind="hole", tone=tone)


def numbers(pic, t, at=(3.0, 1.55, -0.4), tone=1.0):
    _, uce, _, _, ubc = score.state(t)
    display(pic, at, "BC", ubc if uce < 4.95 else -4.5, "neon_b" if ubc < -0.05 else "neon_r" if ubc > 0.05 else "neon", tone=tone)


def light(pic, k=1.0):
    pic.lamp((-2.5, 4.6, 5.5), (88 * k, 86 * k, 84 * k), 0.35)
    pic.lamp((4.8, 3.2, 4.2), (34 * k, 35 * k, 40 * k), 0.35)
    pic.lamp((0.6, 3.4, -2.4), (9 * k, 14 * k, 30 * k), 0.35)
