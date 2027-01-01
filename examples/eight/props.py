"""What people hold, wear and drive."""

import math
import random

import maps
from kit import *
from sets import box, picture, sheet, stuff

stuff("tube", a="#1a1a1d", rough=0.45)
stuff("torch", a="#2a2c30", rough=0.35, f0=0.05)
stuff("torch_glass", a="#fff3d6", glow=22)
stuff("torch_off", a="#9aa0a6", rough=0.1, f0=0.08)
stuff("phone", a="#15161a", rough=0.15, f0=0.06)
stuff("phone_glow", a="#bcd6ff", glow=3.0)
stuff("bulb_off", a="#f2efe6", rough=0.08, f0=0.08)
stuff("ladder", WOOD, "#a9794a", "#7f5630", rough=0.5, scale=0.10, bump=0.0006, extra=1)
stuff("car", a="#e9c23a", rough=0.18, f0=0.06)
stuff("car_dark", a="#16181d", rough=0.12, f0=0.07)
stuff("headlight", a="#fff0c8", glow=30)
stuff("taillight", a="#ff2418", glow=2.0)
stuff("plate", a="#f3f2ec", rough=0.5)
stuff("lash", a="#101012", rough=0.5)
stuff("confetti_pink", a="#ff3f97", rough=0.8)
stuff("stone_hand", STONE, "#8d8a86", "#5f5c58", rough=0.9, scale=0.05, bump=0.004, extra=0.6)
stuff("tea", a="#a8481a", rough=0.05, f0=0.05)
stuff("glass_tea", a="#d8e4e2", rough=0.05, f0=0.08)
stuff("pen", a="#1c2236", rough=0.3, f0=0.05)
stuff("star_paint", a="#f2c53a", rough=0.6)


def new(pic, who, place=None, **o):
    """A thing that belongs to a puppet: grey when the puppet is grey."""
    return pic.thing(place, tone=getattr(who, "tone", 1.0), group=getattr(who, "group", 0), **o)


def foil_hat(pic, who, place, k=1.0):
    """A hat folded from household foil; its rim at the origin."""
    t = new(pic, who, place)
    t.cone(0.190 * k, 0.035, 0.20, "foil", (0, 0.10, 0), round=0.012, shell=0.004)
    t.ring(0.190 * k, 0.012, "foil", (0, 0.008, 0), k=0.01)
    t.cone(0.045, 0.004, 0.06, "foil", (0.006, 0.225, 0), rot=turn(0, 0, -14), round=0.003, k=0.02)


def stethoscope(pic, who, disc):
    """From both ears over the chest to a disc at the point `disc`."""
    h = who.head
    a, c = who.body.head[0], who.body.head[2]
    y = h.at(0, -0.24, 0.13)
    t = new(pic, who)
    for s in (1, -1):
        ear = h.at(s * (a + 0.012), -0.012, 0.018)
        side = h.at(s * (a + 0.020), -0.16, 0.10)
        t.wire(ear, side, y, 0.0062, "tube")
    disc = np.asarray(disc, float)
    low = (y + disc) / 2 + np.array([0, -0.16, 0.05])
    t = new(pic, who)
    t.wire(y, low, disc, 0.0062, "tube")
    t = new(pic, who, Place(h.at(a + 0.012, -0.012, 0.018)))
    t.ball(0.011, "chrome")
    t = new(pic, who, Place(h.at(-a - 0.012, -0.012, 0.018)))
    t.ball(0.011, "chrome")


def disc(pic, who, at, way=(1, 0, 0)):
    """The part that listens."""
    t = new(pic, who, Place(at))
    t.drum(0.030, 0.014, "chrome", axis=way, round=0.004)
    t.drum(0.014, 0.034, "chrome", tuple(-0.016 * np.asarray(way, float)), axis=way, round=0.004)


def torch(pic, who, palm, on=1.0, aim=None):
    """A flashlight along the fingers of a hand."""
    p = palm * Place((0, 0.045, -0.030), turn(0, 0))
    t = new(pic, who, p)
    t.drum(0.017, 0.15, "torch", (0, 0.0, 0), round=0.004)
    t.cone(0.018, 0.030, 0.045, "torch", (0, 0.095, 0), round=0.003, k=0.006)
    t = new(pic, who, p, casts=False)
    t.drum(0.026, 0.004, "torch_glass" if on > 0.02 else "torch_off", (0, 0.1205, 0))
    if on > 0.02:
        at = p.at(0, 0.135, 0)
        way = p.at(0, 1, 0) - p.at(0, 0, 0) if aim is None else np.asarray(aim, float) - at
        pic.lamp(at, tuple(16 * on * q for q in (1.0, 0.93, 0.78)), 0.015, aim=at + way, cone=(11, 17), shaft=1.6)
        pic.lamp(at, tuple(0.5 * on * q for q in (1.0, 0.93, 0.78)), 0.02, aim=at + way, cone=(25, 70))


def phone(pic, who, palm, glow=True):
    p = palm * Place((0, 0.050, -0.024))
    t = new(pic, who, p)
    t.box((0.072, 0.150, 0.010), "phone", round=0.004)
    if glow:
        t = new(pic, who, p)
        t.box((0.062, 0.134, 0.003), "phone_glow", (0, 0, -0.006))
        pic.lamp(p.at(0, 0, -0.05), (0.10, 0.13, 0.18), 0.04)


def light_bulb(pic, at, on=0.0, k=1.0, rot=None):
    """To be screwed in from below: the socket is up."""
    p = Place(at, rot)
    name = "bulb_off" if on <= 0.01 else f"bulb_{round(on * 20)}"
    if name not in STUFF.names:
        stuff(name, a="#ffd9a0", rough=0.2, glow=18 * on)
    t = pic.thing(p, casts=on <= 0.01)
    t.ball(0.036 * k, name, (0, -0.062 * k, 0))
    t.cone(0.030 * k, 0.014 * k, 0.040 * k, name, (0, -0.036 * k, 0), k=0.01)
    t = pic.thing(p)
    t.drum(0.0145 * k, 0.030 * k, "brass", round=0.003)
    for i in range(3):
        t.ring(0.0145 * k, 0.0022 * k, "brass", (0, (i - 1) * 0.009 * k, 0))
    if on > 0.01:
        pic.lamp(p.at(0, -0.07 * k, 0), tuple(3.0 * on * q for q in (1, 0.72, 0.42)), 0.04)


def ladder(pic, p, h=1.15, n=4):
    """Two rails, a few steps, and two legs behind."""
    t = pic.thing(p)
    for s in (1, -1):
        t.limb((s * 0.24, 0.02, 0.30), (s * 0.18, h, 0.0), 0.020, 0.018, "ladder")
    t = pic.thing(p)
    for s in (1, -1):
        t.limb((s * 0.24, 0.02, -0.34), (s * 0.18, h - 0.02, -0.03), 0.016, 0.016, "ladder")
    for i in range(n):
        u = (i + 1) / (n + 0.0)
        y, z, w = h * u - (0.02 if i == n - 1 else 0), 0.30 * (1 - u), 0.24 - 0.06 * u
        t = pic.thing(p)
        t.box((2 * w, 0.026, 0.11 if i < n - 1 else 0.22), "ladder", (0, y, z), round=0.006)


def car(pic, p, lights=1.0, lashes=True):
    """Belongs to somebody's mother. It looks to +x."""
    t = pic.thing(p)
    t.box((2.95, 0.52, 1.36), "car", (0, 0.52, 0), round=0.24)
    t.box((1.75, 0.66, 1.22), "car", (-0.20, 0.98, 0), round=0.28, k=0.16)
    for x in (-0.92, 0.92):
        t.drum(0.345, 1.6, "car", (x, 0.31, 0), axis=(0, 0, 1), op=CUT, k=0.03)
    t = pic.thing(p)
    # Windows: a body a little wider, cut to their shapes.
    t.box((1.62, 0.36, 1.235), "car_dark", (-0.20, 1.02, 0), round=0.10)
    t.box((0.07, 0.6, 2), "car_dark", (-0.24, 1.0, 0), op=CUT)
    t = pic.thing(p)
    t.box((1.62, 0.36, 1.0), "car_dark", (-0.145, 1.00, 0), round=0.12)
    for x in (-0.92, 0.92):
        for s in (1, -1):
            w = p * Place((x, 0.30, s * 0.60))
            t = pic.thing(w)
            t.drum(0.285, 0.17, "rubber", axis=(0, 0, 1), round=0.05)
            t.drum(0.17, 0.19, "plate", axis=(0, 0, 1), round=0.03)
    t = pic.thing(p)
    t.box((0.05, 0.10, 1.10), "car_dark", (1.455, 0.36, 0), round=0.02)
    t.box((0.02, 0.10, 0.42), "plate", (1.487, 0.36, 0), round=0.005)
    t = pic.thing(p)
    t.egg((0.78, 0.07, 0.55), "snow_soft", (-0.28, 1.30, 0))
    t.egg((0.40, 0.04, 0.50), "snow_soft", (1.02, 0.775, 0))
    name = "headlight" if lights > 0.05 else "torch_off"
    for s in (1, -1):
        h = p * Place((1.44, 0.58, s * 0.44), turn(90))
        t = pic.thing(h, casts=False)
        t.drum(0.105, 0.05, name, axis=(0, 0, 1), round=0.02)
        t = pic.thing(h)
        t.ring(0.110, 0.014, "chrome", (0, 0, 0.01), axis=(0, 0, 1))
        if lashes:
            t = pic.thing(h)
            for i in range(5):
                a = math.radians(-50 + 25 * i)
                t.limb((0.118 * math.sin(a), 0.118 * math.cos(a), 0.015), (0.18 * math.sin(a), 0.175 * math.cos(a), 0.06), 0.0075, 0.003, "lash")
        if lights > 0.05:
            at = h.at(0, 0, 0.06)
            pic.lamp(at, tuple(55 * lights * q for q in (1.0, 0.90, 0.68)), 0.08, aim=p.at(9, 0.15, s * 0.9), cone=(13, 26), shaft=1.0)


def glass_of_tea(pic, who, palm):
    """With a waist, as it should be."""
    p = Place(palm.at(0, 0.055, -0.035))
    t = new(pic, who, p)
    t.egg((0.026, 0.030, 0.026), "glass_tea", (0, 0.010, 0), shell=0.0015)
    t.cone(0.018, 0.026, 0.035, "glass_tea", (0, 0.045, 0), k=0.01, shell=0.0015)
    t = new(pic, who, p)
    t.egg((0.023, 0.027, 0.023), "tea", (0, 0.010, 0))
    t.cone(0.016, 0.021, 0.025, "tea", (0, 0.038, 0), k=0.01)
    t.half("tea", (0, 0.046, 0), up=(0, -1, 0))


def chip(pic, who, palm, bitten=0.0):
    p = palm * Place((0.012, 0.115, -0.022), turn(0, 60, 20))
    t = new(pic, who, p)
    t.egg((0.040, 0.006, 0.032), "chip")
    if bitten > 0:
        t.ball(0.030 * bitten, "chip", (0.030, 0, 0.018), op=CUT)


def stone(pic, who, palm):
    t = new(pic, who, palm * Place((0, 0.050, -0.040)))
    t.egg((0.050, 0.042, 0.038), "stone_hand")
    t.egg((0.034, 0.040, 0.034), "stone_hand", (0.022, 0.016, 0.006), k=0.02)


def confetti(pic, t, at, n=90, seed=5, spread=1.5, floor=0.02):
    """Thrown up at time 0, then it sails down."""
    r = random.Random(seed)
    names = ["c_" + c for c in ("pink", "red", "orange", "yellow", "green", "teal", "indigo", "violet")]
    for i in range(n):
        vx, vz, vy = r.gauss(0, 0.55) * spread, r.gauss(0, 0.5) * spread, r.uniform(1.6, 3.4)
        # Paper is slow: it soon falls at constant speed.
        k = 1 - math.exp(-2.2 * t)
        x, z = at[0] + vx * k / 2.2 * 2, at[2] + vz * k / 2.2 * 2
        fall = r.uniform(0.45, 0.75)
        y = at[1] + (vy + fall) * k / 2.2 - fall * t
        x += 0.05 * math.sin(3.1 * t + i) * (y > floor)
        spin = r.uniform(200, 700) * t if y > floor else i * 40
        y = max(y, floor + 0.002 * (i % 3))
        tilt = (spin, spin * 0.7) if y > floor + 0.01 else (i * 40, 90)
        pic.thing(Place((x, y, z), turn(tilt[0], tilt[1], i * 50)), casts=False).box((0.026, 0.016, 0.0016), names[i % 8])


stuff("lit_far_b", a="#ff9a3c", glow=0.55)
stuff("cloth_far", a="#b5563a", rough=1.0, glow=0.25)
stuff("bars_far", a="#1a1512", rough=1.0)


def opposite(pic):
    """The other side of the street, when the camera turns round."""
    r, q = random.Random(12), random.Random(3)
    x = -17.0
    while x < 17:
        w, h = r.uniform(4.2, 6.0), r.uniform(7.0, 11.0)
        box(pic, (x, 0, 14.0), (x + w - 0.06, h, 14.6), "bricks_far")
        box(pic, (x - 0.1, h, 13.9), (x + w, h + 0.25, 14.8), "snow_soft", round=0.10)
        t, bars, snow = (pic.thing(casts=False) for _ in range(3))
        snow.box((w, 0.10, 0.22), "snow_soft", (x + w / 2, 3.42, 13.95), round=0.04)
        bars.box((0.10, h, 0.10), "bars_far", (x + w - 0.12, h / 2, 13.95))
        for i in range(3):
            for j in range(int(h // 2.9)):
                lit = r.random() < 0.22
                u, v = x + w * (i + 0.5) / 3, 1.9 + 2.85 * j
                dim = q.random() < 0.4
                t.box((0.85, 1.15, 0.04), ("lit_far_b" if dim else "lit_far") if lit else "night", (u, v, 13.99))
                snow.box((1.02, 0.07, 0.20), "snow_soft", (u, v - 0.60, 13.93), round=0.03)
                if lit:
                    bars.box((0.05, 1.15, 0.05), "bars_far", (u, v, 13.95))
                    bars.box((0.85, 0.05, 0.05), "bars_far", (u, v + 0.18, 13.95))
                    if dim:
                        t.box((0.24, 1.15, 0.03), "cloth_far", (u - 0.30, v, 13.96))
                        t.box((0.24, 1.15, 0.03), "cloth_far", (u + 0.30, v, 13.96))
        x += w
    g = pic.thing(Place((0, 0.05, 12.9)))
    g.box((60, 0.24, 2.0), "snow", round=0.08)


def pen_hand(pic, who, palm):
    p = palm * Place((0.018, 0.070, -0.030), turn(0, -38, 12))
    t = new(pic, who, p)
    t.limb((0, -0.06, 0), (0, 0.085, 0), 0.0065, 0.0060, "pen")
    t.cone(0.006, 0.0012, 0.020, "brass", (0, 0.094, 0))


# ------------------------------------------------------------ for the party
stuff("cap_red", a="#c4161c", rough=0.75, sheen=0.7, clay=0.0008)
stuff("cap_black", a="#15151a", rough=0.22, f0=0.055)
stuff("paddle_w", a="#f4f4ee", rough=0.35)
stuff("paddle_g", a="#1f8f45", rough=0.35)
stuff("hat_stripes", STRIPES, "#f2c53a", "#e0457c", rough=0.6, scale=0.05)
stuff("socket", a="#efece2", rough=0.35, f0=0.045)
stuff("cable_o", a="#e8742a", rough=0.5)
stuff("bottle", a="#d84b36", rough=0.12, f0=0.06)


def red_cap(pic, who):
    """Worn by the man who lets the trains go."""
    h = who.head.moved(0.0, 0.128, -0.012).turned(0, -8, 4)
    t = new(pic, who, h)
    t.cone(0.176, 0.205, 0.070, "cap_red", (0, 0.075, 0), round=0.012)
    t.egg((0.198, 0.030, 0.198), "cap_red", (0, 0.110, 0), k=0.02)
    t = new(pic, who, h)
    t.drum(0.180, 0.052, "cap_black", (0, 0.022, 0), round=0.006)
    t = new(pic, who, h)
    t.ring(0.181, 0.0055, "gold", (0, 0.046, 0))
    t.ring(0.181, 0.0055, "gold", (0, 0.000, 0))
    t.drum(0.024, 0.012, "gold", (0, 0.078, 0.192), axis=(0, 0.1, 1), round=0.004)
    t = new(pic, who, h)
    t.egg((0.150, 0.020, 0.120), "cap_black", (0, -0.016, 0.150), rot=turn(0, 16))
    t.egg((0.150, 0.020, 0.120), "cap_black", (0, -0.029, 0.146), rot=turn(0, 16), op=CUT)
    t.half("cap_black", (0, 0, 0.10), up=(0, 0, 1))


def paddle(pic, who, palm):
    """The train may leave: a white disc with a green ring on a stick."""
    p = palm * Place((0, 0.045, -0.030))
    t = new(pic, who, p)
    t.limb((0, -0.08, 0), (0, 0.17, 0), 0.011, 0.010, "cap_black")
    d = p * Place((0, 0.255, 0))
    t = new(pic, who, d)
    t.drum(0.100, 0.014, "paddle_g", axis=(0, 0, 1), round=0.004)
    t = new(pic, who, d)
    t.drum(0.072, 0.020, "paddle_w", axis=(0, 0, 1), round=0.004)


def party_hat(pic, place, k=1.0):
    t = pic.thing(place)
    t.cone(0.075 * k, 0.004, 0.17 * k, "hat_stripes", (0, 0.085 * k, 0), round=0.003)
    t = pic.thing(place)
    t.ball(0.022 * k, "c_teal", (0, 0.178 * k, 0))


def socket(pic, p, holes=True):
    """In the wall; it faces +z of its place."""
    t = pic.thing(p)
    t.box((0.084, 0.084, 0.010), "socket", (0, 0, 0.005), round=0.006)
    t.drum(0.0225, 0.05, "socket", (0, 0, 0.0), axis=(0, 0, 1), op=CUT)
    t = pic.thing(p)
    t.drum(0.0235, 0.004, "socket", (0, 0, -0.008), axis=(0, 0, 1))
    if holes:
        for s in (1, -1):
            t.drum(0.0030, 0.03, "black", (s * 0.0095, 0, -0.008), axis=(0, 0, 1), op=CUT)


def plug(pic, p, far, mat="black"):
    """A plug whose pins look to -z of its place, and its cable."""
    t = pic.thing(p)
    t.drum(0.0205, 0.030, mat, (0, 0, 0.012), axis=(0, 0, 1), round=0.004)
    t.cone(0.016, 0.007, 0.030, mat, (0, 0, 0.040), axis=(0, 0, 1), round=0.003, k=0.006)
    t = pic.thing(p)
    for s in (1, -1):
        t.limb((s * 0.0095, 0, 0), (s * 0.0095, 0, -0.020), 0.0022, 0.0022, "brass")
    a = p.at(0, 0, 0.052)
    far = np.asarray(far, float)
    b = a + (p.at(0, 0, 1) - p.at(0, 0, 0)) * 0.07 + np.array([0, -0.05, 0])
    t = pic.thing()
    t.wire(a, b, (b + far) / 2 + np.array([0, -0.03, 0]), 0.0036, mat)
    t = pic.thing()
    t.wire((b + far) / 2 + np.array([0, -0.03, 0]), (b + 2 * far) / 3 + np.array([0, -0.02, 0]), far, 0.0036, mat)


def his_lamp(pic, p, on=0.0, k=1.0):
    """From the cellar, with an orange shade. It is his light."""
    t = pic.thing(p)
    t.cone(0.085 * k, 0.060 * k, 0.030 * k, "brass", (0, 0.015 * k, 0), round=0.006)
    t.limb((0, 0.03 * k, 0), (0, 0.20 * k, 0), 0.010 * k, 0.010 * k, "brass")
    t.ball(0.040 * k, "brass", (0, 0.095 * k, 0), k=0.02)
    name = f"shade_o_{round(on * 24)}"
    if name not in STUFF.names:
        stuff(name, a="#f0761e", rough=0.8, glow=0.02 + 3.2 * on)
    t = pic.thing(p, casts=False)
    t.cone(0.150 * k, 0.085 * k, 0.165 * k, name, (0, 0.265 * k, 0), shell=0.004)
    if on > 0.01:
        pic.lamp(p.at(0, 0.25 * k, 0), tuple(3.4 * on * q for q in (1.0, 0.40, 0.08)), 0.07, shaft=0.6)


def smoke(pic, at, t, seed=0):
    """Of a candle that has just gone out: a thread of wool that curls."""
    low, high = 0.16 * max(0.0, t - 0.55), 0.03 + 0.15 * t
    thin = 1 - clamp((t - 0.5) / 0.8, 0, 1)
    if t <= 0 or thin <= 0:
        return
    p = []
    for i in range(6):
        h = mix(low, high, i / 5)
        w = min(0.016, 0.10 * (h - low) + 0.05 * h)
        p.append(np.array([w * math.sin(34 * h - 5 * t + seed), h, w * math.cos(27 * h - 4 * t + 2 * seed)]))
    s = pic.thing(Place(np.asarray(at, float)), casts=False)
    for i in range(1, 5):
        a = p[0] if i == 1 else (p[i - 1] + p[i]) / 2
        b = p[5] if i == 4 else (p[i] + p[i + 1]) / 2
        s.wire(a, p[i], b, 0.0011 + 0.0021 * thin * (1 - 0.15 * i), "smoke", k=0.003)


stuff("smoke", a="#c9c6c0", rough=1.0)
