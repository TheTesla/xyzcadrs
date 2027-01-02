"""Where circuits play: a printed board, seen by somebody who is as small as a
transistor. The twins of the differential pair have a seesaw here, the current
mirror is a mirror, and the two poles of the amplifier are pushed apart by a
capacitor that is bigger than it looks."""

import functools
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageOps

import circuits
import hall as H
import people
import score
import song
from board import HEX, LILAC
from inside import charge
from kit import *
from score import ease as soft, word
from song import EIGHTH, START, at

# ------------------------------------------------------------- materials
stuff("epoxy", a="#17171b", rough=0.42, f0=0.05, clay=0.0008)
stuff("tin", a="#cfd3d8", rough=0.25, metal=0.85)
stuff("copper", a="#d08a4a", rough=0.28, metal=0.9)
stuff("gold", a="#e6b65a", rough=0.25, metal=0.8)
stuff("can", a="#2b4fa0", rough=0.28, f0=0.06)
stuff("can_b", a="#26262c", rough=0.30, f0=0.06)
stuff("can_top", a="#c9ced6", rough=0.28, metal=0.7)
stuff("resist", a="#1f2024", rough=0.35)
stuff("plank", WOOD, "#e2b36a", "#c08a45", rough=0.35, scale=0.10, bump=0.0, extra=0)
stuff("steel", a="#9aa4b2", rough=0.28, metal=0.8)
stuff("iron", a="#3a3e48", rough=0.35, metal=0.5)
stuff("flex", a="#26272c", rough=0.5)
stuff("flex_y", a="#f2c11f", rough=0.45)
stuff("disc", a="#d9772b", rough=0.30, f0=0.06, clay=0.0008)
stuff("pole_a", a="#37d6ff", rough=0.3, glow=0.9)
stuff("pole_b", a="#ff5fa8", rough=0.3, glow=0.9)
stuff("rope", a="#fff1c0", glow=3.0)
stuff("amber", a=HEX["mv"], glow=2.2)
stuff("glass_face", a="#f3efe2", rough=0.35)


# ---------------------------------------------------------------- the board
SIZE, DOT = (17.0, 13.0), 120


@functools.lru_cache(None)
def _layout():
    """Solder mask, copper under it, gold where it is open, and white print."""
    w, h = round(SIZE[0] * DOT), round(SIZE[1] * DOT)
    im = Image.new("RGB", (w, h), (9, 66, 44))
    d, r = ImageDraw.Draw(im), random.Random(60)
    at_ = lambda x, z: ((x + SIZE[0] / 2) * DOT, (z + SIZE[1] / 2) * DOT)
    for _ in range(120):
        x, z = r.uniform(-8, 8), r.uniform(-6.2, 6)
        way, p = r.choice(((1, 0), (0, 1), (-1, 0), (0, -1))), [(x, z)]
        for _ in range(r.randint(2, 4)):                # only in steps of 45 degrees, as it is done
            l = r.uniform(0.5, 2.2)
            x, z = x + way[0] * l, z + way[1] * l
            p.append((x, z))
            way = r.choice([(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if a * way[0] + b * way[1] > 0])
        q = [at_(*v) for v in p]
        d.line(q, fill=(22, 104, 70), width=r.choice((8, 10, 16)), joint="curve")
        for v in (q[0], q[-1]):
            d.ellipse((v[0] - 13, v[1] - 13, v[0] + 13, v[1] + 13), fill=(214, 172, 84))
            d.ellipse((v[0] - 5, v[1] - 5, v[0] + 5, v[1] + 5), fill=(8, 20, 16))
    f = H.maps.font("Oswald", 46)
    for x, z, s in ((-5.6, 2.2, "R60"), (5.4, 2.4, "C60"), (-3.4, 3.6, "M1 M2"), (3.3, 3.5, "I0"), (-6.2, -1.2, "U2"), (5.9, -0.6, "Q1")):
        d.text(at_(x, z), s, font=f, fill=(226, 232, 226), anchor="mm")
    return ImageOps.flip(im)                            # its upper edge lies near the viewer


def _chip(pic, x, z, w, d, h, name, yaw=0, pins=6):
    p = Place((x, 0, z), turn(yaw))
    t = pic.thing(p)
    t.box((w, h, d), "epoxy", (0, 0.12 + h / 2, 0), round=0.03)
    t.drum(0.05, 0.03, "resist", (-w / 2 + 0.14, 0.12 + h, d / 2 - 0.14))
    s = H.sheet(f"chip_{name}", H.label_map(name, 480, 140, 110, (190, 194, 200), (23, 23, 27), "Oswald"), (w * 0.72, w * 0.21), rough=0.42)
    pic.thing(p).box((w * 0.72, 0.01, w * 0.21), s, (0, 0.123 + h, 0))
    pic.thing(p).box((w * 0.72, w * 0.21, 0.01), s, (0, 0.12 + h / 2, d / 2 + 0.002)) if h > w * 0.25 else None
    t = pic.thing(p)
    for k in range(pins):
        q = -w / 2 + w * (k + 0.5) / pins
        for s in (1, -1):
            t.box((0.09, 0.03, 0.20), "tin", (q, 0.20, s * (d / 2 + 0.08)), round=0.01)
            t.box((0.09, 0.20, 0.03), "tin", (q, 0.11, s * (d / 2 + 0.17)), round=0.01)
            t.box((0.09, 0.03, 0.14), "tin", (q, 0.015, s * (d / 2 + 0.23)), round=0.01)


def _can(pic, x, z, r, h, mat="can"):
    t = pic.thing(Place((x, 0, z)))
    t.drum(r, h, mat, (0, h / 2 + 0.05, 0), round=0.05)
    t.ring(r * 1.0, 0.035, mat, (0, 0.16, 0), k=0.03)
    t = pic.thing(Place((x, 0, z)))
    t.drum(r * 0.86, 0.04, "can_top", (0, h + 0.05, 0), round=0.01)
    for a in (0, 60, 120):
        t.box((r * 1.5, 0.05, 0.03), "can_top", (0, h + 0.075, 0), rot=turn(a), op=CUT)


def _smd(pic, x, z, w, yaw, code=None):
    p = Place((x, 0, z), turn(yaw))
    t = pic.thing(p)
    t.box((w, w * 0.30, w * 0.5), "resist" if code else "plank", (0, w * 0.16, 0), round=0.02)
    for s in (1, -1):
        t.box((w * 0.18, w * 0.33, w * 0.53), "tin", (s * w * 0.46, w * 0.16, 0), round=0.02)
    if code:
        s = H.sheet(f"smd_{code}", ImageOps.flip(H.label_map(code, 300, 160, 130, (235, 235, 235), (31, 32, 36), "Oswald")), (w * 0.5, w * 0.27))
        pic.thing(p).box((w * 0.5, 0.01, w * 0.27), s, (0, w * 0.312, 0))


def world(pic):
    """What never moves."""
    pic.thing().box((SIZE[0], 0.2, SIZE[1]), stuff("layout", MAP, "#094a30", rough=0.25, f0=0.05, map=_layout(), size=SIZE), (0, -0.1, 0))
    for x, z, w, d, h, n, yaw, pins in ((-4.9, -3.4, 2.6, 1.5, 0.75, "OP60", 8, 7), (4.6, -4.0, 2.2, 1.3, 0.65, "LM 741", -12, 6), (0.3, -5.2, 3.2, 1.6, 0.8, "µE II", 2, 8)):
        _chip(pic, x, z, w, d, h, n, yaw, pins)
    for x, z, r, h, m in ((-2.6, -5.0, 0.55, 2.3, "can"), (-7.0, -1.0, 0.62, 2.0, "can_b"), (2.5, -5.2, 0.50, 2.7, "can_b"), (6.7, -2.0, 0.66, 2.4, "can"), (6.3, -5.4, 0.5, 3.1, "can"), (-6.6, -5.4, 0.6, 3.2, "can")):
        _can(pic, x, z, r, h, m)
    for x, z, w, yaw, c in ((-4.3, 0.1, 0.9, 20, "600"), (4.4, 0.3, 0.9, -25, "601"), (-2.9, -2.9, 0.7, 90, None), (2.7, -3.0, 0.7, 75, None), (3.8, -1.9, 0.6, 10, "102")):
        _smd(pic, x, z, w, yaw, c)
    for x, z in ((-1.6, -3.6), (1.7, -3.7)):            # coils
        t = pic.thing(Place((x, 0.42, z)))
        t.ring(0.34, 0.13, "iron", axis=(0, 0, 1))
        t = pic.thing(Place((x, 0.42, z)))
        for k in range(18):
            a = math.tau * k / 18
            t.ring(0.145, 0.026, "copper", (0.34 * math.cos(a), 0.34 * math.sin(a), 0), axis=(-math.sin(a), math.cos(a), 0))
    pic.look.update(sky=(0.045, 0.125, 0.125), zenith=(0.015, 0.032, 0.075), ambient=(0.20, 0.23, 0.24), haze=0.010, mist=(0.018, 0.052, 0.052), exposure=1.15, vignette=0.3, bloom=0.07)


def light(pic, k=1.0, tint=(1.0, 0.92, 0.78)):
    pic.lamp((-3.4, 5.6, 5.5), tuple(140 * k * v for v in tint), 0.45)
    pic.lamp((4.8, 3.4, 4.6), (33 * k, 51 * k, 54 * k), 0.4)
    pic.lamp((0.5, 4.2, -3.2), (24 * k, 60 * k, 45 * k), 0.4)


# --------------------------------------------------------------- transistors
def fet(pic, p, t, name=None, look=(0.0, 0.0), glee=0.5, lids=0.0, open_=0.0, tone=1.0, arms=None, brow=0.0):
    """A small MOSFET: two legs to stand on, one on its head, and a face.
    `arms`: where its hands are, seen from the middle of its body."""
    t0 = pic.thing(p, tone=tone)
    t0.box((0.50, 0.40, 0.26), "epoxy", (0, 0.46, 0), round=0.045)
    t0 = pic.thing(p, tone=tone)
    for s in (1, -1):
        t0.box((0.10, 0.16, 0.035), "tin", (s * 0.145, 0.19, 0.0), round=0.012)
        t0.box((0.10, 0.035, 0.16), "tin", (s * 0.145, 0.018, 0.045), round=0.012, k=0.02)
        t0.box((0.10, 0.035, 0.06), "tin", (s * 0.145, 0.26, 0.0), round=0.012)
    t0.box((0.10, 0.17, 0.035), "tin", (0, 0.73, 0.0), round=0.012)
    t0.box((0.10, 0.035, 0.10), "tin", (0, 0.81, 0.035), round=0.012, k=0.02)
    f = pic.thing(p, tone=tone)
    for s in (1, -1):
        e = vec(s * 0.088, 0.535, 0.125)
        f.egg((0.062, 0.074 * (1 - 0.85 * lids), 0.034), "white", tuple(e))
        f.ball(0.026, "pupil", tuple(e + (0.022 * look[0], 0.024 * look[1] - 0.030 * lids, 0.024)))
        f.limb((s * 0.040, 0.635 + 0.015 * brow, 0.135), (s * 0.135, 0.640 - 0.020 * brow, 0.130), 0.010, 0.008, "print")
    f = pic.thing(p, tone=tone)
    if open_ > 0.05:
        f.egg((0.060 + 0.02 * open_, 0.012 + 0.055 * open_, 0.02), "mouth", (0, 0.375, 0.128))
    else:
        f.arc(0.085, 0.010, 28 + 20 * glee, "print", (0, 0.375 + 0.085, 0.130), rot=turn(0, 0, 180))
    if name:
        s = H.sheet(f"name_{name}", H.label_map(name, 200, 110, 92, (235, 232, 222), (23, 23, 27), "Oswald"), (0.13, 0.0715), rough=0.42)
        pic.thing(p, tone=tone).box((0.13, 0.0715, 0.01), s, (0.165, 0.305, 0.128))
    if arms:
        a = pic.thing(p, tone=tone)
        for s, h in zip((1, -1), arms):
            shoulder, h = vec(s * 0.25, 0.47, 0.0), vec(*h)
            e, h = bend(shoulder, h, 0.22, 0.22, (s, -0.4, 0.2))
            a.wire(tuple(shoulder), tuple(e), tuple(h), 0.020, "tin")
            a.ball(0.042, "print", tuple(h))


def glow_lamp(pic, at_, much, tone=1.0, mat="amber", color=(1.0, 0.68, 0.18)):
    """A lamp on a stalk; `much` says how much current it gets."""
    t = pic.thing(tone=tone)
    t.cone(0.07, 0.05, 0.07, "tin", at_)
    t = pic.thing(tone=tone)
    r = 0.06 + 0.06 * much
    t.ball(r, mat if much > 0.06 else "bulb_off", vec(*at_) + (0, 0.05 + r, 0))
    if much > 0.06:
        pic.lamp(tuple(vec(*at_) + (0, 0.12 + r, 0.22)), tuple(1.5 * much * v for v in color), 0.10)


# ---------------------------------------------------------------- the seesaw
LONG, HIGH, SPOUT, RATE = 1.75, 1.02, 3.25, 9.0         # meters, and electrons a second
FALL, ROLL = math.sqrt(2 * (SPOUT - HIGH - 0.1) / 9.0), 0.5       # seconds down to the plank, and along it


@functools.lru_cache(None)
def _split():
    """Which side the n-th one rolls to, so that the shares are right."""
    out, left = [], 0.0
    for i in range(round((START["chorus2"] - START["verse2"] + 4) * RATE)):
        t = START["verse2"] - 2 + i / RATE
        left += 0.5 + 0.5 * score.tilt(t + FALL)
        go = left >= 0.5
        left -= go
        out.append((t, -1 if go else 1))
    return out


def humming(t):
    """The mains come in with the third line, and then they are gone."""
    return soft((t - word("w3", "Was")[0] + 0.4) / 0.4) * (1 - soft((t - score.HUM[1] + 0.02) / 0.08))


def both(t):
    """How far the mains lift both of them."""
    return 0.20 * math.sin(math.tau * 2 * t) * humming(t)


def seesaw(pic, t, tone=1.0):
    """One current from above, and two who share it."""
    lift, a = both(t), 13.0 * score.tilt(t)
    p = Place((0, HIGH + lift, 0), turn(0, 0, a))
    b = pic.thing(p, tone=tone)
    b.box((2 * LONG + 0.9, 0.07, 0.62), "plank", (0, 0, 0), round=0.02)
    b = pic.thing(p, tone=tone)
    for s in (1, -1):
        b.limb((-LONG - 0.45, 0.05, s * 0.30), (LONG + 0.45, 0.05, s * 0.30), 0.025, 0.025, "steel")
    # What carries them is the sign of a current source.
    b = pic.thing(Place((0, lift, 0)), tone=tone)
    b.ring(0.40, 0.045, "gold", (0, HIGH - 0.48, 0), axis=(0, 0, 1))
    b.limb((-0.40, HIGH - 0.48, 0), (0.40, HIGH - 0.48, 0), 0.04, 0.04, "gold")
    b.limb((0, HIGH - 0.10, -0.33), (0, HIGH - 0.10, 0.33), 0.05, 0.05, "steel")
    n = pic.thing(tone=tone)
    n.drum(0.15, 2.0, "pipe", (0, SPOUT + 1.12, 0))
    n.ring(0.15, 0.035, "pipe", (0, SPOUT + 0.14, 0))
    for s, name in ((-1, "M1"), (1, "M2")):
        share = 0.5 - 0.5 * s * score.tilt(t)
        q = p * Place((s * (LONG + 0.05), 0.035, 0.0), turn(-s * 14))
        up = 0.05 * abs(math.sin(math.pi * score.beat(t)))
        fet(pic, q * Place((0, up * (1 - share), 0)), t, name, (-0.9 * s, 0.25 + 0.5 * (1 - share)), glee=share, open_=0.9 * clamp(share * 1.6 - 0.4), tone=tone,
            arms=((0.42, 0.40 + 0.35 * share, 0.10), (-0.42, 0.40 + 0.35 * share, 0.10)))
        glow_lamp(pic, tuple(q.at(0, 0.83 + up * (1 - share), 0.0)), share, tone)
    for t0, s in _split():
        u = t - t0
        if not 0 <= u < FALL + ROLL:
            continue
        if u < FALL:
            charge(pic, (0.0, SPOUT - 4.5 * u * u, 0.0), (0.0, -0.8), r=0.072, glee=0.4, tone=tone)
            continue
        v = (u - FALL) / ROLL
        x = s * (0.05 + (LONG - 0.30) * (0.35 * v + 0.65 * v * v))
        charge(pic, tuple(p.at(x, 0.035 + 0.072 + 0.10 * abs(math.sin(math.pi * min(v * 2.2, 1))) * (1 - v), 0.0)), (0.9 * s, 0.1), r=0.072, glee=0.7, lean=-s * 400 * v, tone=tone)


def mains(pic, t, tone=1.0):
    """The lead on the floor, with everything that is in it."""
    a = humming(t)
    f = lambda x: 0.07 + 0.20 * a * (1 + math.sin(math.tau * (2 * t - 0.28 * x)))
    xs = np.linspace(-7.5, 7.5, 61)
    b, c = pic.thing(tone=tone), pic.thing(tone=tone)
    for i, (x, y) in enumerate(zip(xs, xs[1:])):
        (b if i % 4 else c).limb((x, f(x), 0.95), (y, f(y), 0.95), 0.06, 0.06, "flex" if i % 4 else "flex_y")
    if a > 0.05:
        g = pic.thing(tone=tone)
        for x in (-4.5, -2.2, 2.2, 4.5):
            g.ball(0.035, "amber", (x, f(x) + 0.14, 0.95))


# ---------------------------------------------------------------- the mirror
def reflected(pic, draw, point, normal, tone=1.0):
    """What a mirror shows is the same once more, the other way round. An
    implicit shape does not mind: its place is reflected, not its surface."""
    n = unit(normal)
    m = Place(2 * n * float(np.dot(n, point)), np.eye(3) - 2 * np.outer(n, n))
    q = Picture()
    draw(q)
    for t in q.things:
        t.place, t.tone = m * t.place, t.tone * tone
    pic.things += q.things
    for l in q.lamps:
        l[:3] = m.at(l[:3])
        l[7:10] = m.r @ np.array(l[7:10])
    pic.lamps += q.lamps


def lifter(pic, t, up, flow, tone=1.0):
    """One who works: a weight above the head, and a current through the head."""
    y = 0.72 + 0.34 * up
    p = Place((-0.95, 0, 0.1), turn(6))
    fet(pic, p * Place((0, -0.03 * (1 - up), 0)), t, None, (0.3, 0.2 + 0.5 * up), glee=up, lids=0.35 * (1 - up), open_=0.5 * (1 - up), tone=tone, arms=((0.30, y, 0.06), (-0.30, y, 0.06)), brow=1 - up)
    b = pic.thing(p, tone=tone)
    b.limb((-0.62, y, 0.06), (0.62, y, 0.06), 0.022, 0.022, "steel")
    for s in (1, -1):
        b = pic.thing(p, tone=tone)
        for k, r in ((0.46, 0.20), (0.53, 0.25), (0.60, 0.17)):
            b.drum(r, 0.055, "iron", (s * k, y, 0.06), axis=(1, 0, 0), round=0.012)
    for k in range(7):                                  # the same current on both sides
        u = (flow + k / 7) % 1.0
        q = p.at(0, 2.9 - 2.0 * u, 0.0)
        if q[1] > y + 0.16 or u < 0.9:
            charge(pic, tuple(q), (0.0, -0.9), r=0.06, glee=0.5, tone=tone)


MIRROR = vec(0.0, 0.0, 0.1), unit(vec(1.0, 0.0, 0.16))


def looking_glass(pic, tone=1.0):
    """A frame, and nothing in it: what one sees there is built once more."""
    (o, n) = MIRROR
    p = Place(o + (0, 1.12, 0), turn(math.degrees(math.atan2(n[0], n[2]))))
    t = pic.thing(p, tone=tone)
    w, h = 0.95, 1.08
    for s in (1, -1):
        t.limb((s * w, -h, 0), (s * w, h, 0), 0.055, 0.055, "gold")
        t.limb((-w, s * h, 0), (w, s * h, 0), 0.055, 0.055, "gold")
        for q in (1, -1):
            t.ball(0.085, "gold", (s * w, q * h, 0), k=0.02)
    t.egg((0.20, 0.13, 0.06), "gold", (0, h + 0.08, 0), k=0.03)


def mirror(pic, t, up, flow):
    draw = lambda q, tone=1.0: lifter(q, t, up, flow, tone)
    draw(pic)
    reflected(pic, draw, *MIRROR, tone=0.86)
    looking_glass(pic)


# ------------------------------------------------------------- three clocks
@functools.lru_cache(None)
def _clock():
    im = Image.new("RGB", (480, 480), (243, 239, 226))
    d = ImageDraw.Draw(im)
    for k in range(12):
        a = math.radians(30 * k)
        r = 168 if k % 3 == 0 else 190
        d.line([240 + r * math.sin(a), 240 - r * math.cos(a), 240 + 214 * math.sin(a), 240 - 214 * math.cos(a)], fill=(30, 30, 36), width=12 if k % 3 == 0 else 6)
    f = H.maps.font("Oswald", 44)
    for a, s in ((0, "0°"), (90, "−270°"), (180, "−180°"), (270, "−90°")):
        q = math.radians(a)
        d.text((240 + 126 * math.sin(q), 240 - 126 * math.cos(q)), s, font=f, fill=(190, 30, 24) if a == 180 else (70, 70, 78), anchor="mm")
    return im


CLOCKS = ((-2.1, "Eingang"), (0.0, "Stufe 1"), (2.1, "Stufe 2"))


def clocks(pic, t, turned, tone=1.0):
    """Every stage turns the phase by up to 90 degrees more. `turned`: 0..1."""
    for k, (x, name) in enumerate(CLOCKS):
        p = Place((x, 1.25, 0))
        c = pic.thing(p, tone=tone)
        c.drum(0.92, 0.22, "epoxy", (0, 0, -0.10), axis=(0, 0, 1), round=0.03)
        c.drum(0.82, 0.10, "epoxy", (0, 0, 0.05), axis=(0, 0, 1), op=CUT)
        f = pic.thing(p, tone=tone)
        f.box((1.66, 1.66, 0.02), H.sheet("phase_clock", _clock(), (1.66, 1.66), rough=0.35), (0, 0, 0.0))
        f.drum(0.82, 0.10, "glass_face", axis=(0, 0, 1), op=COMMON)
        a = pic.thing(p * Place((0, 0, 0.07), turn(0, 0, 90 * k * turned)), tone=tone)      # against the clock: it lags
        m = ("line_mv", "line_db", "line_deg")[k]
        a.limb((0, -0.10, 0), (0, 0.42, 0), 0.030, 0.030, m)
        a.cone(0.085, 0.006, 0.19, m, (0, 0.52, 0), round=0.006)
        pic.thing(p, tone=tone).ball(0.055, "tin", (0, 0, 0.09))
        s = H.sheet(f"clock_{name}", H.label_map(name, 420, 130, 100, (235, 232, 222), (23, 23, 27), "Fredoka"), (0.84, 0.26), rough=0.4)
        b = pic.thing(p * Place((0, -1.06, 0.05)), tone=tone)
        b.box((0.92, 0.30, 0.08), "epoxy", round=0.02)
        pic.thing(p * Place((0, -1.06, 0.05)), tone=tone).box((0.84, 0.26, 0.01), s, (0, 0, 0.04))
    w = pic.thing(tone=tone)
    for a, b in ((-1.15, -0.98), (0.95, 1.12)):
        w.limb((a, 1.25, -0.1), (b, 1.25, -0.1), 0.05, 0.05, "copper")
    for p, q in (((3.05, 1.25), (3.55, 1.25)), ((3.55, 1.25), (3.55, 2.75)), ((3.55, 2.75), (-3.55, 2.75)), ((-3.55, 2.75), (-3.55, 1.25)), ((-3.55, 1.25), (-3.05, 1.25))):
        w.limb((*p, -0.1), (*q, -0.1), 0.05, 0.05, "copper")


def back_home(u):
    """Along the wire from the output to the input, `u` from 0 to 1."""
    p = [vec(3.05, 1.25), vec(3.55, 1.25), vec(3.55, 2.75), vec(-3.55, 2.75), vec(-3.55, 1.25), vec(-3.05, 1.25)]
    l = [np.linalg.norm(b - a) for a, b in zip(p, p[1:])]
    s = clamp(u) * sum(l)
    for a, b, d in zip(p, p[1:], l):
        if s <= d:
            return a + (b - a) * s / d
        s -= d
    return p[-1]


# ------------------------------------------- the capacitor and the two poles
@functools.lru_cache(None)
def _printed(text):
    im = Image.new("RGB", (420, 420), (217, 119, 43))
    ImageDraw.Draw(im).text((210, 330), text, font=H.maps.font("Oswald", 84), fill=(52, 24, 8), anchor="mm")
    return im


def capacitor(pic, p, k=1.0, text="1,3p", look=(0, 0), glee=0.5, tone=1.0, legs=True, puff=0.0):
    """A ceramic disc with a face, `k` times as large as usual."""
    k = round(k, 2)
    s = stuff(f"cap_{text}_{k}", MAP, "#d9772b", rough=0.30, f0=0.06, clay=0.0008, map=_printed(text), size=(0.84 * k, 0.84 * k))
    q = p * Place((0, 0.55 * k, 0))
    b = pic.thing(q, tone=tone)
    b.egg((0.42 * k * (1 + 0.05 * puff), 0.42 * k, 0.15 * k), s)
    b = pic.thing(q, tone=tone)
    for d in (1, -1):
        e = vec(d * 0.13, 0.10, 0.128) * k
        b.egg((0.075 * k, 0.092 * k, 0.045 * k), "white", tuple(e))
        b.ball(0.032 * k, "pupil", tuple(e + vec(0.026 * look[0], 0.03 * look[1], 0.036) * k))
    b = pic.thing(q, tone=tone)
    b.arc(0.10 * k, 0.012 * k, 30 + 25 * glee, "pupil", (0, -0.02 * k, 0.150 * k), rot=turn(0, 0, 180))
    if legs:
        b = pic.thing(p, tone=tone)
        for d in (1, -1):
            b.limb((d * 0.16 * k, 0.24 * k, 0), (d * 0.20 * k, 0.0, 0), 0.020 * k, 0.020 * k, "tin")
    return q


DECADES = (4, 8)                                        # the ladder: 10 kHz to 100 MHz
STEP = 0.72


def rung(f):
    return 0.45 + (math.log10(f) - DECADES[0]) * STEP


@functools.lru_cache(None)
def _hertz(text):
    return H.label_map(text, 360, 130, 100, (20, 22, 26), (226, 232, 226), "Oswald")


def ladder(pic, x=1.55, tone=1.0):
    t = pic.thing(tone=tone)
    top = rung(10 ** DECADES[1]) + 0.35
    for s in (1, -1):
        t.limb((x + s * 0.32, 0, -0.1), (x + s * 0.32, top, -0.1), 0.035, 0.035, "steel")
    for e in range(DECADES[0], DECADES[1] + 1):
        y = rung(10.0 ** e)
        t.limb((x - 0.32, y, -0.1), (x + 0.32, y, -0.1), 0.028, 0.028, "steel")
        for m in (2, 5):
            if y + math.log10(m) * STEP < top:
                t.limb((x - 0.32, y + math.log10(m) * STEP, -0.1), (x + 0.32, y + math.log10(m) * STEP, -0.1), 0.012, 0.012, "steel")
        n = {4: "10 kHz", 5: "100 kHz", 6: "1 MHz", 7: "10 MHz", 8: "100 MHz"}[e]
        b = pic.thing(Place((x + 0.95, y, -0.1)), tone=tone)
        b.box((0.76, 0.28, 0.04), H.sheet(f"hz_{e}", _hertz(n), (0.76, 0.28), rough=0.4), round=0.0)


def pole(pic, p, mat, look=(0, 0), glee=0.5, tone=1.0, r=0.34):
    """In the plane of Mr. Laplace a pole is a cross."""
    b = pic.thing(p, tone=tone)
    for s in (1, -1):
        b.limb((-r, -s * r, 0), (r, s * r, 0), 0.085, 0.085, mat, k=0.05)
    b = pic.thing(p, tone=tone)
    for s in (1, -1):
        e = vec(s * 0.075, 0.07, 0.085)
        b.egg((0.055, 0.068, 0.034), "white", tuple(e))
        b.ball(0.024, "pupil", tuple(e + (0.02 * look[0], 0.022 * look[1], 0.026)))
    b = pic.thing(p, tone=tone)
    b.egg((0.045, 0.012 + 0.035 * glee, 0.02), "mouth", (0, -0.06, 0.085))


def rope(pic, a, b, swing, t, tone=1.0):
    """Between the two of them something swings, as long as they are too near."""
    a, b = vec(*a), vec(*b)
    q = [a + (b - a) * u + (swing * math.sin(math.pi * u) * math.sin(math.tau * 3.0 * t), 0, 0) for u in np.linspace(0, 1, 13)]
    r = pic.thing(tone=tone)
    for u, v in zip(q, q[1:]):
        r.limb(tuple(u), tuple(v), 0.022, 0.022, "rope")
