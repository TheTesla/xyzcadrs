"""Who is in it: the same professor with another guitar and another sign on his
shirt, his image in the mirror, and a mosquito that is amplified."""

import functools
import math
import random

import numpy as np
from PIL import Image, ImageDraw

import hall as H
import people
from kit import *
from puppets import felt

# ---------------------------------------------------------------- a guitar
# that is a printed board: what one sees on it is the amplifier of the lecture.
SHAPE, FINE = (0.62, 0.42), 1800                        # meters, and pixels a meter


@functools.lru_cache(None)
def _printed():
    w, h = round(SHAPE[0] * FINE), round(SHAPE[1] * FINE)
    im = Image.new("RGB", (w, h), (6, 74, 46))
    d, r = ImageDraw.Draw(im), random.Random(60)
    p = lambda x, y: ((x + SHAPE[0] / 2) * FINE, (SHAPE[1] / 2 - y) * FINE)
    gold, trace = (238, 190, 92), (20, 128, 82)
    # Traces in bundles, as they run to a chip.
    for x0, y0, way, n in ((-0.30, 0.10, (1, 0), 7), (-0.28, -0.14, (1, 0), 6), (0.02, 0.17, (0, -1), 6), (-0.02, -0.17, (0, 1), 5), (0.20, 0.10, (-1, 0), 4), (-0.20, 0.17, (0, -1), 7)):
        for k in range(n):
            x, y = x0 + 0.007 * k * abs(way[1]), y0 - 0.007 * k * abs(way[0])
            q, v = [(x, y)], way
            for l in (r.uniform(0.05, 0.09) + 0.003 * k, r.uniform(0.02, 0.05), r.uniform(0.05, 0.12)):
                x, y = x + v[0] * l, y + v[1] * l
                q.append((x, y))
                v = (v[0] or r.choice((-1, 1)), v[1] or r.choice((-1, 1))) if 0 in v else (v[0], 0)
            d.line([p(*s) for s in q], fill=gold if k % 3 == 0 else trace, width=5, joint="curve")
            a = p(*q[-1])
            d.ellipse((a[0] - 9, a[1] - 9, a[0] + 9, a[1] + 9), fill=gold)
            d.ellipse((a[0] - 4, a[1] - 4, a[0] + 4, a[1] + 4), fill=(20, 24, 20))
    for _ in range(70):
        a = p(r.uniform(-0.29, 0.21), r.uniform(-0.17, 0.17))
        d.ellipse((a[0] - 7, a[1] - 7, a[0] + 7, a[1] + 7), fill=gold)
        d.ellipse((a[0] - 3, a[1] - 3, a[0] + 3, a[1] + 3), fill=(20, 24, 20))
    for x, y, a, b in ((-0.215, 0.055, 0.060, 0.034), (-0.235, -0.055, 0.034, 0.034), (0.118, -0.085, 0.040, 0.020)):
        u, v = p(x - a / 2, y + b / 2), p(x + a / 2, y - b / 2)
        for k in range(7):
            for e in (u[1] - 9, v[1] + 2):
                d.rectangle((u[0] + (k + 0.3) * (v[0] - u[0]) / 7, e, u[0] + (k + 0.7) * (v[0] - u[0]) / 7, e + 8), fill=(210, 212, 216))
        d.rectangle((*u, *v), fill=(22, 22, 26))
        d.ellipse((u[0] + 6, v[1] - 16, u[0] + 16, v[1] - 6), fill=(70, 70, 76))
    f = H.maps.font("Oswald", 30)
    for x, y, s in ((-0.215, 0.083, "U60"), (-0.235, -0.083, "MILLER"), (0.118, -0.062, "M1 M2"), (-0.13, 0.135, "60 dB")):
        d.text(p(x, y), s, font=f, fill=(232, 236, 230), anchor="mm")
    return im


class Lecturer(people.Professor):
    """The guitar is lacquered like a board, and on his shirt is a MOSFET."""

    def sign(self, t):
        w = "print"
        t.ring(0.041, 0.0036, w, axis=(0, 0, 1))
        t.limb((-0.062, 0.0, 0), (-0.022, 0.0, 0), 0.0036, 0.0036, w)
        t.limb((-0.022, -0.020, 0), (-0.022, 0.020, 0), 0.0036, 0.0036, w)
        for y in (-0.019, 0.0, 0.019):                  # the channel is broken: there is none without a voltage
            t.limb((-0.011, y - 0.0052, 0), (-0.011, y + 0.0052, 0), 0.0036, 0.0036, w)
        for y in (-0.019, 0.019):
            t.limb((-0.011, y, 0), (0.014, y, 0), 0.0036, 0.0036, w)
            t.limb((0.014, y, 0), (0.014, 3 * y, 0), 0.0036, 0.0036, w)
        t.limb((-0.011, 0, 0), (0.014, 0, 0), 0.0036, 0.0036, w)
        t.limb((0.014, 0, 0), (0.014, -0.019, 0), 0.0036, 0.0036, w)
        t.cone(0.0085, 0.001, 0.014, w, (-0.001, 0, 0.001), rot=along((-1, 0, 0)))


def dressed():
    """Everything that has another color than in the first lecture."""
    stuff("lacquer", a="#0a5a38", rough=0.12, f0=0.06)
    stuff("lacquer_top", MAP, "#0a5a38", rough=0.12, f0=0.06, map=_printed(), size=SHAPE)
    stuff("strap", STRIPES, "#1c1c20", "#d9a23a", rough=0.8, scale=0.030)


# -------------------------------------------------- a mosquito, or an elephant
stuff("tusk", a="#f4ead2", rough=0.3, f0=0.05)
stuff("toe", a="#d8cdb8", rough=0.5)
SKINS = 8


def _skin(m):
    k = round(clamp(m) * SKINS)
    a, b = np.array([62, 52, 50]), np.array([138, 142, 158])
    c, d = ("#%02x%02x%02x" % tuple(int(v) for v in q * (a + (b - a) * k / SKINS)) for q in (1.0, 0.90))
    return felt(f"beast_{k}", c, d, sheen=0.9) or f"beast_{k}"


def beast(pic, p, m, size, t, look=(0, 0), tone=1.0, beat=0.0, trumpet=0.0):
    """One and the same animal: `m` = 0 is a mosquito, 1 an elephant, `size` is
    its length in meters. The sting becomes the trunk, the wings the ears. It
    looks towards z."""
    s, e = size, soft_(m)
    skin = _skin(m)
    mixed = lambda a, b: mix(np.array(a, float), np.array(b, float), e) * s
    num = lambda a, b: mix(a, b, e) * s
    q = Place(p.t, p.r)
    new = lambda g=None: pic.thing(q if g is None else q * g, tone=tone)
    # The trunk of the body
    t0 = new()
    t0.egg(tuple(mixed((0.060, 0.060, 0.34), (0.29, 0.275, 0.40))), skin, tuple(mixed((0, 0.20, -0.30), (0, 0.56, -0.10))), rot=turn(0, mix(12, 0, e)))
    t0.egg(tuple(mixed((0.085, 0.090, 0.11), (0.25, 0.24, 0.24))), skin, tuple(mixed((0, 0.27, 0.02), (0, 0.60, 0.14))), k=0.05 * s)
    # Legs: six that are thin, or four like columns.
    for side in (1, -1):
        for k, (z, far, y) in enumerate(((0.10, 0.32, 0.46), (0.02, 0.04, 0.44), (-0.05, -0.42, 0.52))):
            gone = 1 - e if k == 1 else 1.0
            if gone < 0.08:
                continue
            walk = 0.05 * math.sin(math.pi * beat + (0 if (k == 0) == (side > 0) else math.pi)) * e
            hip = mixed((side * 0.05, 0.25, z), (side * 0.165, 0.45, (0.17, 0.0, -0.30)[k]))
            knee = mixed((side * 0.24, y, mix(z, far, 0.5)), (side * 0.175, 0.26, (0.18, 0.0, -0.30)[k] + walk * 0.5))
            foot = mixed((side * 0.34, 0.0, far), (side * 0.175, 0.055, (0.18, 0.0, -0.31)[k] + walk))
            r0, r1 = num(0.011, 0.098) * gone, num(0.006, 0.088) * gone
            t0.limb(tuple(hip), tuple(knee), r0, mix(r0, r1, 0.5), skin, k=num(0.005, 0.06))
            t0.limb(tuple(knee), tuple(foot), mix(r0, r1, 0.5), r1, skin, k=num(0.004, 0.03))
            if e > 0.5 and k != 1:
                f = new()
                for a in (-34, 0, 34):
                    w = math.radians(a)
                    f.egg((0.026 * s, 0.022 * s, 0.014 * s), "toe", tuple(foot + vec(0.084 * math.sin(w), -0.026, 0.084 * math.cos(w)) * s))
    if e > 0.3:                                         # a tail with a tuft
        w = 0.06 * math.sin(math.pi * beat)
        a, b, c = vec(0, 0.66, -0.47) * s, vec(0.04 + w, 0.52, -0.60) * s, vec(0.05 + 2 * w, 0.34, -0.57) * s
        t0.wire(tuple(a), tuple(b), tuple(c), 0.022 * s * e, skin, 0.011 * s * e, k=0.02 * s)
        t0.ball(0.030 * s * e, "pupil", tuple(c))
    # The head
    h = Place(mixed((0, 0.28, 0.20), (0, 0.80, 0.40)), turn(0, mix(0, -8 - 10 * trumpet, e)))
    t0 = new(h)
    r = num(0.080, 0.205)
    t0.egg((r, r * mix(0.95, 1.05, e), r * 0.98), skin)
    if e > 0.2:
        t0.egg((0.13 * s, 0.10 * s, 0.10 * s), skin, (0, 0.11 * s, 0.02 * s), k=0.06 * s)
    # Sting or trunk
    sway = math.sin(math.pi * beat)
    a = mixed((0, -0.02, 0.06), (0, -0.05, 0.16))
    b = mixed((0, -0.05, 0.22), (0.03 * sway, -0.30 + 0.20 * trumpet, 0.30))
    c = mixed((0, -0.09, 0.40), (0.10 * sway, -0.34 + 0.66 * trumpet, 0.50))
    t0.wire(tuple(a), tuple(b), tuple(c), num(0.011, 0.082), skin, num(0.005, 0.044), k=num(0.004, 0.05))
    if e < 0.7:                                         # feelers
        for side in (1, -1):
            new(h).wire((side * 0.03 * s, 0.06 * s, 0.05 * s), (side * 0.09 * s, 0.15 * s, 0.12 * s), (side * 0.15 * s, 0.17 * s, 0.20 * s), 0.005 * s * (1 - e), skin, 0.003 * s * (1 - e))
    if e > 0.45:
        t0 = new(h)
        for side in (1, -1):
            t0.wire((side * 0.085 * s, -0.10 * s, 0.14 * s), (side * 0.105 * s, -0.20 * s, 0.25 * s), (side * 0.095 * s, -0.16 * s, 0.36 * s), 0.024 * s * e, "tusk", 0.008 * s * e)
    # Wings that beat so fast that they stand still, or ears
    for side in (1, -1):
        flap = mix(0.0, 12 * math.sin(math.pi * beat), e)
        g = Place(mixed((side * 0.05, 0.345, -0.06), (side * 0.155, 0.84, 0.37)), turn(side * mix(28, 38 + flap, e), 0, side * mix(-6, -6, e)))
        out = mix(0.0, 1.0, e)
        m_ = new(g)
        m_.egg(tuple(mixed((0.105, 0.010, 0.33), (0.185, 0.235, 0.026))), "wing" if e < 0.25 else skin, tuple(mixed((side * 0.06, 0.02, -0.30), (side * 0.155, -0.02, -0.03))))
        if out > 0.5:
            new(g).egg((0.130 * s, 0.170 * s, 0.014 * s), "ear_in", (side * 0.160 * s, -0.03 * s, -0.010 * s))
    # Eyes are the same all the time.
    t0 = new(h)
    for side in (1, -1):
        q_ = mixed((side * 0.046, 0.030, 0.056), (side * 0.085, 0.045, 0.166))
        w = num(0.032, 0.036)
        t0.egg((w, w * 1.15, w * 0.7), "white", tuple(q_))
        t0.ball(w * 0.42, "pupil", tuple(q_ + vec(0.35 * look[0], 0.35 * look[1], 0.56) * w))


stuff("wing", a="#b9cfe0", rough=0.15, f0=0.08, glow=0.05)
stuff("ear_in", FELT, "#c79aa4", "#b98993", rough=0.95, sheen=0.8, scale=0.01, bump=0.001, extra=1.0)


def soft_(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


# ----------------------------------------------------------- in the mirror
def mirrored(pic, puppet, pose, point, normal, tone=1.0, **state):
    """The puppet once more, the other way round, and with hands that play
    something else: `state` is what is set while it is built."""
    from playground import reflected
    old = {k: getattr(puppet, k) for k in state}
    for k, v in state.items():
        setattr(puppet, k, v)
    seen = getattr(puppet, "seen", None)
    try:
        reflected(pic, lambda q: puppet.build(q, pose), point, normal, tone)
    finally:
        for k, v in old.items():
            setattr(puppet, k, v)
        puppet.seen = seen
