"""The lecture hall: blackboard, amplifier, instruments, benches.

What is drawn on the board with chalk is solid: every line is a thin rod, so
the circuit can glow, and the operating point can walk along its load line.
"""

import functools
import math
import os
import random
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import maps
import score
import song
import transistor
from kit import *

P = 0.14                                                # the podium
WIDE, DEEP, HIGH = 7.8, 8.8, 3.9                        # the room
BOARD = vec(0, 1.98, 0.075)                             # middle of its surface
BW, BH = 4.4, 1.5

# ------------------------------------------------------------- materials
stuff("lino", FELT, "#6d7075", "#5f6267", rough=0.42, scale=0.05, bump=0.0, extra=1.0)
stuff("podium", PLANKS, "#9a6f45", "#7a5433", rough=0.38, scale=0.16, bump=0.002, extra=1)
stuff("edge", a="#3a3c40", rough=0.4)
stuff("panel", PLANKS, "#b98d5d", "#a0764a", rough=0.55, scale=0.20, bump=0.003)
stuff("white_wall", a="#d9d6cd", rough=0.9, clay=0.0006)
stuff("dark_wall", a="#35383f", rough=0.9)
stuff("ceil", a="#c9c8c4", rough=0.95)
stuff("tube", a="#f4f8ff", glow=5.0)
stuff("tube_off", a="#c5c9cf", rough=0.3)
stuff("alu", a="#b6bac0", rough=0.34, metal=1.0)
ANTHRACITE = (38, 40, 45)
stuff("anthracite", a="#%02x%02x%02x" % ANTHRACITE, rough=0.5)
stuff("bench_top", WOOD, "#c79a63", "#a97b47", rough=0.35, scale=0.12, bump=0.0, extra=0)
stuff("bench_front", PLANKS, "#b58a5a", "#9a7146", rough=0.5, scale=0.15, bump=0.002)
stuff("felt_seat", FELT, "#7a2d33", "#66252b", rough=0.95, sheen=0.8, scale=0.01, bump=0.001, extra=1.0)
stuff("tolex", FELT, "#1b1c20", "#141519", rough=0.55, scale=0.008, bump=0.0016, extra=1.0)
stuff("cloth", CHECK, "#2b2a28", "#3b3833", rough=0.95, scale=0.018, extra=0.3)
stuff("piping", a="#c9a04c", rough=0.3, metal=1.0)
stuff("bakelite", a="#121114", rough=0.18, f0=0.06)
stuff("black_plastic", a="#1c1d21", rough=0.35, f0=0.05)
stuff("leg_wire", a="#c6c9ce", rough=0.22, metal=1.0)
stuff("needle", a="#d8241c", rough=0.4, glow=0.25)
stuff("jewel", a="#ff3a1a", glow=6.0)
stuff("jewel_green", a="#3cff6a", glow=5.0)
stuff("jewel_off", a="#4a1610", rough=0.2)
stuff("mug", a="#efe9da", rough=0.2, f0=0.05)
stuff("coffee", a="#24130a", rough=0.1)
stuff("book_a", a="#a8282c", rough=0.6)
stuff("book_b", a="#1f4f7c", rough=0.6)
stuff("book_c", a="#d8a021", rough=0.6)
stuff("pages", a="#ece4cf", rough=0.9)
stuff("sponge", FELT, "#e0b93a", "#c79d25", rough=1.0, scale=0.008, bump=0.003, extra=1.0)
stuff("exit_sign", a="#1fae5a", glow=1.2)
# Chalk, and what becomes of it when the song gets loud.
stuff("chalk", a="#f3f1e8", rough=0.95, glow=0.35)
stuff("chalk_y", a="#ffe06a", rough=0.95, glow=0.35)
stuff("chalk_b", a="#8fd0ff", rough=0.95, glow=0.35)
stuff("chalk_r", a="#ff8d7a", rough=0.95, glow=0.35)
stuff("neon", a="#eaf4ff", glow=3.2)
stuff("neon_y", a="#ffcf3a", glow=4.2)
stuff("neon_b", a="#3aa2ff", glow=5.0)
stuff("neon_r", a="#ff3b24", glow=5.0)
stuff("neon_g", a="#36ff7c", glow=4.5)
stuff("spark", a="#7cc8ff", glow=7.0)
stuff("point", a="#fff0b0", glow=9.0)
stuff("seg_off", a="#1a0f0d", rough=0.4)
stuff("ceramic", a="#dcc39a", rough=0.35, clay=0.0006)
stuff("band_brown", a="#5b3018", rough=0.35)
stuff("band_black", a="#111111", rough=0.35)
stuff("band_red", a="#c3201c", rough=0.35)
stuff("band_gold", a="#c79a3a", rough=0.28, metal=1.0)
stuff("trace_y", a="#ffe23a", glow=5.0)
stuff("trace_b", a="#4ab8ff", glow=5.5)
stuff("zero_line", a="#9fb6a8", glow=0.8)

CHALK = dict(white="chalk", yellow="chalk_y", blue="chalk_b", red="chalk_r")
NEON = dict(white="neon", yellow="neon_y", blue="neon_b", red="neon_r")


def box(pic, a, b, mat, **o):
    a, b = np.minimum(a, b), np.maximum(a, b)
    return pic.thing(Place((a + b) / 2)).box(tuple(b - a), mat, **o)


def sheet(name, image, size, glow=0.0, rough=0.85):
    return stuff(name, GLOWMAP if glow else MAP, "#ffffff", rough=rough, glow=glow, map=image, size=size)


# -------------------------------------------------------- writing on maps
@functools.lru_cache(None)
def _drawn_by(c, name):
    """The font for a letter: no handwriting here has every sign."""
    if c in "µΩ–":
        return "SourceSans3"
    if c.isspace():                                     # as empty as a letter that is missing
        return name
    for n in (name, "SourceSans3", "EBGaramond"):
        f = maps.font(n, 40)
        if bytes(f.getmask(c)) != bytes(f.getmask("\uffff")):
            return n
    return name


def formula(d, x, y, text, size, fill, name="PatrickHand", anchor="l"):
    """Text with low and high letters: "U_{CE} = 5 V", "e^{x}". Returns its
    width."""
    runs = []
    for whole, where, small in re.findall(r"([^_^]+)|([_^])\{([^}]*)\}", text):
        for c in whole or small:
            key = where, _drawn_by(c, name)
            if runs and runs[-1][1:] == key:
                runs[-1] = (runs[-1][0] + c, *key)
            else:
                runs.append((c, *key))
    face = lambda where, by: maps.font(by, round(size * (0.66 if where else 1.0) * (1.0 if by == name else 0.9)))
    wide = sum(face(where, by).getlength(s) for s, where, by in runs)
    x -= wide * {"l": 0, "m": 0.5, "r": 1}[anchor]
    for s, where, by in runs:
        f = face(where, by)
        d.text((x, y + size * {"": 0, "_": 0.20, "^": -0.42}[where]), s, font=f, fill=fill, anchor="ls")
        x += f.getlength(s)
    return wide


SCALE = 480                                             # pixels a meter


def _slate(seed=3):
    """A green board that has been wiped a thousand times."""
    w, h = round(BW * SCALE), round(BH * SCALE)
    r = np.random.default_rng(seed)
    small = r.normal(0, 1, (h // 60 + 2, w // 60 + 2)).astype(np.float32)
    cloud = np.asarray(Image.fromarray(small).resize((w, h), Image.BICUBIC))
    wipe = np.asarray(Image.fromarray(r.normal(0, 1, (h // 9 + 2, w // 90 + 2)).astype(np.float32)).resize((w, h), Image.BICUBIC))
    k = 1 + 0.10 * cloud + 0.10 * wipe
    return Image.fromarray(np.clip(np.stack([k * c for c in (26, 66, 50)], 2), 0, 255).astype(np.uint8))


def _written(draw, seed=3):
    """Chalk has holes where the board is smooth."""
    im = _slate(seed)
    ink = Image.new("RGBA", im.size)
    draw(ImageDraw.Draw(ink))
    a = np.asarray(ink, np.float32).copy()
    r = np.random.default_rng(seed + 1)
    dust = np.asarray(Image.fromarray(r.random((im.height // 2, im.width // 2)).astype(np.float32)).resize(im.size, Image.BILINEAR))
    a[..., 3] *= 0.70 + 0.30 * np.clip((dust - 0.25) * 4, 0, 1)
    soft = np.asarray(Image.fromarray(a[..., 3].astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)), np.float32)
    base = np.asarray(im, np.float32) + 0.10 * soft[..., None]
    k = a[..., 3:] / 255
    return Image.fromarray(np.clip(base * (1 - k) + a[..., :3] * k, 0, 255).astype(np.uint8))


def px(x, y):
    return (x + BW / 2) * SCALE, (BH / 2 - y) * SCALE


WHITE, YELLOW, BLUE, RED = (244, 242, 232), (255, 224, 110), (150, 210, 255), (255, 150, 130)

# The circuit, on the board; x and y from its middle.
CX, CY = -1.43, -0.02
NODE_C, NODE_E, NODE_B = vec(CX + 0.13, CY + 0.13), vec(CX + 0.13, CY - 0.30), vec(CX - 0.20, CY - 0.085)
R_AT = vec(CX + 0.13, CY + 0.385)
# The output characteristics: volts and milliamperes.
GX, GY, VOLT, AMP = 0.80, -0.56, 0.222, 0.205


def graph(u, i):
    return GX + u * VOLT, GY + i * AMP


@functools.lru_cache(None)
def board_map(kind):
    def text(d, x, y, s, size, fill=WHITE, **o):
        formula(d, *px(x, y), s, size, fill, **o)

    def intro(d):
        text(d, 0, 0.44, "Mikroelektronik", 150, name="CabinSketch", anchor="m")
        text(d, 0, 0.20, "Elektronische Bauelemente und Schaltungen", 74, YELLOW, anchor="m")
        text(d, -2.02, -0.10, "1. Halbleiter", 46)
        text(d, -2.02, -0.22, "2. Bändermodell", 46)
        text(d, -2.02, -0.34, "3. pn-Übergang", 46)
        text(d, -2.02, -0.46, "4. Diode", 46)
        text(d, -1.12, -0.10, "5. Schaltungen mit Dioden", 46)
        text(d, -1.12, -0.22, "6. Solarzelle und LED", 46)
        text(d, 1.06, -0.17, "Kapitel 7", 64, BLUE, anchor="m")
        text(d, 1.06, -0.36, "Der Bipolartransistor", 84, anchor="m")
        for k in range(3):
            a, b = px(0.36 + 0.01 * k, -0.42 - 0.006 * k), px(1.78 - 0.02 * k, -0.415 + 0.005 * k)
            d.line([a, b], fill=YELLOW, width=5)
        text(d, 2.12, -0.66, "Prof. Dr.-Ing. E. Mitter", 40, anchor="r")

    def song_(d):
        text(d, -0.12, 0.60, "Kapitel 7: Der Bipolartransistor", 52, YELLOW, anchor="m")
        text(d, CX + 0.25, CY + 0.35, "R_{C}", 62)
        text(d, CX + 0.20, CY + 0.605, "+5 V", 54, RED)
        text(d, CX + 0.165, CY + 0.06, "C", 50)
        text(d, CX - 0.23, CY - 0.19, "B", 50)
        text(d, CX + 0.165, CY - 0.315, "E", 50)
        text(d, CX + 0.45, CY - 0.13, "U_{CE}", 62)
        text(d, CX - 0.62, CY + 0.25, "U_{BC}", 88, YELLOW)
        text(d, GX - 0.045, GY + 1.13, "I_{C}", 58, anchor="r")
        text(d, GX + 1.33, GY + 0.045, "U_{CE}", 54, anchor="r")
        text(d, GX + 5 * VOLT, GY - 0.105, "5 V", 40, anchor="m")
        text(d, GX + 0.7 * VOLT, GY - 0.105, "0,7 V", 40, YELLOW, anchor="m")
        text(d, GX - 0.03, GY + 5 * AMP - 0.03, "5 mA", 40, anchor="r")
        for k in (1, 2, 3, 4):
            text(d, GX + 5.15 * VOLT, GY + k * 1.055 * AMP - 0.01, f"{k * 10} µA", 34, BLUE)
        text(d, GX + 1.05 * VOLT, GY + 5.36 * AMP, "aktiv normal", 50, WHITE)
        im = Image.new("RGBA", (330, 74))
        formula(ImageDraw.Draw(im), 8, 54, "Sättigung", 50, WHITE)
        im = im.rotate(90, expand=True)
        x, y = px(GX + 0.02, GY + 0.72)
        d._image.paste(im, (round(x), round(y)), im)
        text(d, 0, -0.66, "I_{C} = B · I_{B}", 52, anchor="m")

    def mosfet(d):
        # He stands in front of the middle.
        text(d, -1.21, 0.40, "Kapitel 8", 80, BLUE, anchor="m")
        text(d, -1.21, 0.05, "MOSFET", 165, name="CabinSketch", anchor="m")
        text(d, -1.21, -0.30, "(alles andersherum)", 80, YELLOW, anchor="m")
        text(d, 1.24, 0.40, "Sättigung:", 80, anchor="m")
        text(d, 1.24, 0.07, "U_{DS} > U_{GS} − U_{th}", 92, anchor="m")
        text(d, 1.24, -0.30, "Hier verstärkt er!", 80, YELLOW, anchor="m")
    return _written(dict(intro=intro, song=song_, mosfet=mosfet)[kind], dict(intro=3, song=5, mosfet=9)[kind])


# ------------------------------------------------------------- the board
def frame(pic, kind="song"):
    """The board and what hangs around it. `kind` is one of the names in
    `board_map`, or a name and a picture."""
    x, y, z = BOARD
    kind, image = (kind, board_map(kind)) if isinstance(kind, str) else kind
    name = sheet(f"slate_{kind}", image, (BW, BH), rough=0.7)
    pic.thing(Place((x, y, z - 0.02))).box((BW, BH, 0.04), name)
    t = pic.thing(Place((x, y, z - 0.01)))
    for s in (1, -1):
        t.box((BW + 0.10, 0.05, 0.07), "alu", (0, s * (BH / 2 + 0.025), 0), round=0.008)
        t.box((0.05, BH + 0.10, 0.07), "alu", (s * (BW / 2 + 0.025), 0, 0), round=0.008)
    t = pic.thing(Place((x, y - BH / 2 - 0.055, z + 0.06)))
    t.box((BW, 0.015, 0.13), "alu", round=0.005)
    t.box((BW, 0.04, 0.012), "alu", (0, 0.015, 0.062), round=0.005)
    t = pic.thing(Place((x, y - BH / 2 - 0.035, z + 0.06)))
    for i, (q, m) in enumerate(((-1.9, "chalk"), (-1.78, "chalk_y"), (0.5, "chalk"), (0.66, "chalk_b"), (1.9, "chalk"))):
        t.limb((q, 0, 0.01), (q + 0.06, 0, -0.01 + 0.01 * i), 0.008, 0.008, m)
    t.box((0.16, 0.055, 0.08), "sponge", (1.45, 0.015, 0.0), round=0.015)


def rod(t, p, q, mat, r=0.0075, z=0.003):
    t.limb((*p, z), (*q, z), r, r, mat)


@functools.lru_cache(None)
def curves():
    """The output characteristics as broken lines, and the load line."""
    out = []
    for ib in (10, 20, 30, 40, 50):
        u = np.array([0, 0.05, 0.09, 0.13, 0.17, 0.21, 0.26, 0.34, 0.5, 2.6, 5.05])
        i = transistor.collector(np.maximum(u, 1e-4), ib * 1e-6)[0] * 1e3
        pts = [graph(a, max(b, 0)) for a, b in zip(u, i) if b <= 5.35]
        out.append(pts)
    return out


def circuit(pic, ink=CHALK, tone=1.0):
    """The chalk lines that never move."""
    x, y, z = BOARD
    here = Place((x, y, z))
    w, yellow, blue, red = ink["white"], ink["yellow"], ink["blue"], ink["red"]
    t = pic.thing(here, tone=tone)
    c, e, b = NODE_C, NODE_E, NODE_B
    base = CX - 0.075                                   # the bar of the base
    rod(t, (CX + 0.02, CY + 0.63), (CX + 0.24 - 0.06, CY + 0.63), red)
    rod(t, (c[0], CY + 0.63), (c[0], R_AT[1] + 0.13), w)
    rod(t, (c[0], R_AT[1] - 0.13), (c[0], c[1] - 0.085), w)
    rod(t, (c[0], c[1] - 0.085), (base, CY - 0.045), w)
    rod(t, (base, CY + 0.02), (base, CY - 0.19), w, 0.014)
    rod(t, (base, CY - 0.125), (e[0], e[1] + 0.085), w)
    rod(t, (e[0], e[1] + 0.085), (e[0], CY - 0.50), w)
    rod(t, (e[0] - 0.09, CY - 0.50), (e[0] + 0.09, CY - 0.50), w, 0.011)
    rod(t, (base, b[1]), (CX - 0.64, b[1]), w)
    t.ring(0.185, 0.0065, w, (CX + 0.015, CY - 0.085, 0.003), axis=(0, 0, 1))
    t.ring(0.022, 0.0065, w, (CX - 0.665, b[1], 0.003), axis=(0, 0, 1))
    d = unit(vec(e[0], e[1] + 0.085) - vec(base, CY - 0.125))
    tip = vec(base, CY - 0.125) + d * 0.165
    t.cone(0.022, 0.002, 0.05, w, (*(tip - d * 0.02), 0.004), rot=along((*d, 0)))
    for n in (c, e):
        t.ball(0.014, w, (n[0], n[1] - (0.0 if n is c else 0.0), 0.003))
    # UCE beside it.
    x0 = CX + 0.40
    rod(t, (x0, c[1]), (x0, e[1] + 0.03), w, 0.006)
    t.cone(0.020, 0.002, 0.05, w, (x0, e[1] + 0.02, 0.004), rot=along((0, -1, 0)))
    for n in (c, e):
        rod(t, (n[0] + 0.03, n[1]), (x0 + 0.03, n[1]), w, 0.0035)
    # The diagram.
    t = pic.thing(here, tone=tone)
    rod(t, (GX, GY), (GX + 1.28, GY), w)
    rod(t, (GX, GY), (GX, GY + 1.14), w)
    t.cone(0.020, 0.002, 0.055, w, (GX + 1.29, GY, 0.004), rot=along((1, 0, 0)))
    t.cone(0.020, 0.002, 0.055, w, (GX, GY + 1.15, 0.004), rot=along((0, 1, 0)))
    for k in range(1, 6):
        rod(t, graph(k, -0.06), graph(k, 0.06), w, 0.005)
        rod(t, (GX - 0.012, GY + k * AMP), (GX + 0.012, GY + k * AMP), w, 0.005)
    for pts in curves():
        for p, q in zip(pts, pts[1:]):
            rod(t, p, q, blue, 0.0055)
    rod(t, graph(0, 5), graph(5, 0), red, 0.0065)
    t = pic.thing(here, tone=tone)
    for k in range(11):                                 # UBC = 0
        rod(t, graph(0.72, 0.1 + 0.48 * k), graph(0.72, 0.1 + 0.48 * k + 0.26), yellow, 0.0055)


def resistor(pic, at, k=1.0, bite=0.0, look=(0.0, 0.0), rot=None, tone=1.0, brow=0.0):
    """One kiloohm: brown, black, red, and gold for the tolerance. It has a
    face, and if the whole voltage is on it, teeth. Upright, 0.24 high."""
    p = Place(at, rot)
    t = pic.thing(p, tone=tone)
    r, h = 0.052 * k, 0.092 * k
    t.limb((0, -h, 0), (0, h, 0), r, r, "ceramic")
    t.ball(r * 1.16, "ceramic", (0, h, 0), k=0.012 * k)
    t.ball(r * 1.16, "ceramic", (0, -h, 0), k=0.012 * k)
    for y, m in ((0.118, "band_brown"), (-0.072, "band_black"), (-0.094, "band_red"), (-0.122, "band_gold")):
        big = abs(y) > 0.085
        pic.thing(p, tone=tone).drum((1.19 if big else 1.05) * r * (0.94 if abs(y) > 0.115 else 1.0), 0.013 * k, m, (0, y * k, 0), round=0.004 * k)
    # Eyes
    t = pic.thing(p, tone=tone)
    for s in (1, -1):
        e = vec(s * 0.021 * k, 0.068 * k, 0.043 * k)
        t.egg((0.019 * k, 0.023 * k, 0.015 * k), "white", tuple(e))
        g = vec(0.007 * look[0], 0.008 * look[1], 0.0) * k
        t.ball(0.0078 * k, "pupil", tuple(e + g + (0, 0, 0.0115 * k)))
    t = pic.thing(p, tone=tone)
    for s in (1, -1):
        t.limb((s * 0.006 * k, (0.100 - 0.012 * brow) * k, 0.055 * k), (s * 0.038 * k, (0.100 + 0.010 * brow) * k, 0.046 * k), 0.005 * k, 0.004 * k, "band_black")
    # The mouth: closed a line, open a row of teeth.
    w, o = mix(0.018, 0.034, bite) * k, mix(0.003, 0.028, bite) * k
    y, z = -0.008 * k, 0.046 * k
    t = pic.thing(p, tone=tone)
    t.egg((w * 1.12, o * 1.22, 0.014 * k), "band_black", (0, y, z))
    if bite > 0.15:
        t = pic.thing(p, tone=tone)
        n = 6
        for row in (1, -1):
            for i in range(n):
                u = (i - (n - 1) / 2) / (n / 2)
                tall = o * math.sqrt(max(1 - u * u * 0.9, 0.05))
                t.box((w * 1.72 / n, tall * 0.94, 0.007 * k), "teeth", (u * w * 0.93, y + row * tall * 0.49, z + (0.014 - 0.006 * u * u) * k), round=0.0022 * k)


def voltage(pic, t, ink, tone=1.0, lit=False):
    """The arrow of the base-collector voltage. It points from plus to minus,
    so it turns around when the sign does."""
    ubc = score.state(t)[4]
    k = clamp((min(-ubc, 2.3) / 2.3) ** 0.5 if ubc < 0 else (ubc / 0.58) ** 0.5, 0.0, 1.05)
    b, c = vec(CX - 0.13, CY - 0.05), vec(CX + 0.10, CY + 0.16)
    mid = vec(CX - 0.20, CY + 0.165)
    way = unit(c - b)
    a = math.radians(180 * score.flip(t))
    d = -way                                            # minus: from the collector down to the base
    d = vec(d[0] * math.cos(a) - d[1] * math.sin(a), d[0] * math.sin(a) + d[1] * math.cos(a))
    l = 0.05 + 0.155 * k
    m = ink["blue"] if ubc < -0.06 else ink["red"] if ubc > 0.06 else ink["white"]
    th = pic.thing(Place(BOARD + (0, 0, 0.030)), tone=tone)
    p, q = mid - d * l, mid + d * (l - 0.05)
    th.limb((*p, 0), (*q, 0), 0.019, 0.019, m)
    th.cone(0.050, 0.004, 0.085, m, (*(mid + d * (l - 0.02)), 0), rot=along((*d, 0)), round=0.004)
    return ubc


def working_point(pic, t, mat="point", tone=1.0):
    ib, uce, ic, _, _ = score.state(t)
    x, y = graph(uce, ic)
    p = Place(BOARD + (x, y, 0.022))
    pic.thing(p, tone=tone).ball(0.030, mat)
    return p.t


def sparks(pic, t, tone=1.0):
    """Charges on their way through the circuit, as many as the current wants."""
    ib, uce, ic, _, _ = score.state(t)
    path = [vec(NODE_C[0], CY + 0.63), vec(NODE_C[0], NODE_C[1] - 0.085), vec(CX - 0.06, CY - 0.045), vec(CX - 0.06, CY - 0.125), vec(NODE_E[0], NODE_E[1] + 0.085), vec(NODE_E[0], CY - 0.50)]
    legs = [np.linalg.norm(b - a) for a, b in zip(path, path[1:])]
    total = sum(legs)
    if ic < 0.05:
        return
    th = pic.thing(Place(BOARD + (0, 0, 0.012)), tone=tone)
    n = max(2, round(4 * ic))
    for i in range(n):
        s = ((i + 0.5) / n + t * 0.55) % 1.0 * total
        for a, b, l in zip(path, path[1:], legs):
            if s <= l:
                q = a + (b - a) * s / l
                if not (abs(q[1] - R_AT[1]) < 0.15):
                    th.ball(0.0125, "spark", (*q, 0))
                break
            s -= l


# ----------------------------------------------------- numbers that shine
SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g", "+": "gp", " ": ""}


def digits(pic, p, text, h, mat, off="seg_off", tone=1.0):
    """Seven segments; a comma needs no place of its own."""
    w, r = h * 0.52, h * 0.055
    line = dict(a=((0, 1), (1, 1)), b=((1, 1), (1, 0.5)), c=((1, 0.5), (1, 0)), d=((0, 0), (1, 0)), e=((0, 0.5), (0, 0)), f=((0, 1), (0, 0.5)), g=((0, 0.5), (1, 0.5)), p=((0.5, 0.80), (0.5, 0.20)))
    lit, dark = pic.thing(p, tone=tone), pic.thing(p, tone=tone)
    x = 0.0
    for c in text:
        if c in ",.":
            lit.ball(r * 1.25, mat, (x - h * 0.13, 0, 0.0))
            continue
        on = SEGMENTS[c]
        for s in on if c == "+" else "abcdefg" if c not in "-+" else "g":
            (a, b), (d, e) = line[s]
            u, v = vec(a * w, b * h), vec(d * w, e * h)
            g = unit(v - u) * r * 1.35
            (lit if s in on else dark).limb((x + u[0] + g[0], u[1] + g[1], 0), (x + v[0] - g[0], v[1] - g[1], 0), r, r, mat if s in on else off)
        x += w + h * 0.26
    return x


@functools.lru_cache(None)
def label_map(text, w, h, size, fill=(235, 232, 222), back=(18, 18, 21), name="PatrickHand"):
    im = Image.new("RGB", (w, h), back)
    formula(ImageDraw.Draw(im), w / 2, h * 0.5 + size * 0.30, text, size, fill, name, "m")
    return im


def german(x, n=1):
    return f"{x:+.{n}f}".replace(".", ",")


def inlay(pic, case, p, mat, size, at, tone=1.0):
    """A plate let into the front of a case. If it lay on top, its narrow
    sides would show a stripe of the picture."""
    (w, h), (x, y, z) = size, at
    case.box((w, h, 0.024), "anthracite", (x, y, z), op=CUT)
    pic.thing(p, tone=tone).box((w, h, 0.016), mat, (x, y, z - 0.008))


def display(pic, at, name, value, color, w=1.02, tone=1.0):
    """A box with a large number in volts."""
    p = Place(at)
    case = pic.thing(p, tone=tone)
    case.box((w, 0.34, 0.10), "anthracite", round=0.02)
    for key, text, wide, x in ((name, f"U_{{{name}}}", 0.26, -w / 2 + 0.17), ("volt", "V", 0.12, w / 2 - 0.085)):
        inlay(pic, case, p, sheet(f"label_{key}", label_map(text, round(wide * 1000), 260, 130, back=ANTHRACITE), (wide, 0.26), rough=0.5), (wide, 0.26), (x, 0, 0.05), tone)
    text = german(value)
    if abs(value) < 0.05:
        text = " " + text[1:]
    digits(pic, p.moved(-w / 2 + 0.335, -0.115, 0.052), text, 0.23, color, tone=tone)


def displays(pic, t, tone=1.0):
    ib, uce, ic, ube, ubc = score.state(t)
    display(pic, (-0.62, 3.02, 0.12), "CE", uce, "neon_y", tone=tone)
    pic_sign = "neon_b" if ubc < -0.05 else "neon_r" if ubc > 0.05 else "neon"
    display(pic, (0.62, 3.02, 0.12), "BC", ubc if uce < 4.95 else -4.5, pic_sign, tone=tone)


# --------------------------------------------------------- the amplifier
AMPLIFIER = Place((2.02, P, 0.98), turn(-12))
JACK = (-0.065, 0.705, 0.20)                            # where the cable goes in


@functools.lru_cache(None)
def front_plate():
    """What is printed on the amplifier: 1.02 x 0.32 m."""
    w, h = 1224, 384
    im = Image.new("RGB", (w, h), (206, 176, 108))
    a = np.asarray(im, np.float32) + np.random.default_rng(2).normal(0, 5, (h, 1, 1)) + np.random.default_rng(3).normal(0, 2.5, (h, w, 1))
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    ink = (34, 24, 14)
    d.rounded_rectangle((10, 10, w - 11, h - 11), 18, outline=ink, width=4)
    x, y = PLATE_KNOB
    cx, cy = w / 2 + x * 1200, h / 2 - y * 1200
    for k in range(-5, 6):
        a = math.radians(k * 13.5)
        r0, r1 = 112, 130 if k % 5 else 140
        d.line([cx + r0 * math.sin(a), cy - r0 * math.cos(a), cx + r1 * math.sin(a), cy - r1 * math.cos(a)], fill=ink, width=6 if k % 5 == 0 else 3)
    formula(d, cx - 158, cy + 8, "aktiv", 58, ink, "Oswald", "r")
    formula(d, cx - 158, cy + 70, "normal", 58, ink, "Oswald", "r")
    formula(d, cx + 158, cy + 40, "Sättigung", 58, (150, 20, 12), "Oswald", "l")
    formula(d, cx, h - 26, "AUSSTEUERUNG", 30, ink, "Oswald", "m")
    return im


@functools.lru_cache(None)
def dial():
    """The instrument with zero in the middle: 0.30 x 0.20 m."""
    w, h = 600, 400
    im = Image.new("RGB", (w, h), (250, 240, 208))
    d = ImageDraw.Draw(im)
    cx, cy, r = w / 2, h * 1.02, h * 0.74
    for k in range(-50, 51):
        a = math.radians(k * 0.94)
        big, mid = k % 50 == 0, k % 10 == 0
        l = 44 if big else 32 if mid else 16
        if big or mid or k % 2 == 0:
            d.line([cx + r * math.sin(a), cy - r * math.cos(a), cx + (r + l) * math.sin(a), cy - (r + l) * math.cos(a)], fill=(20, 20, 24), width=8 if big else 5 if mid else 2)
    d.arc((cx - r, cy - r, cx + r, cy + r), 270 - 47, 270, fill=(40, 90, 190), width=10)
    d.arc((cx - r, cy - r, cx + r, cy + r), 270, 270 + 47, fill=(206, 30, 20), width=10)
    for k, s, c in ((-1, "–", (40, 90, 190)), (0, "0", (20, 20, 24)), (1, "+", (206, 30, 20))):
        a = math.radians(k * 40)
        d.text((cx + (r + 78) * math.sin(a), cy - (r + 78) * math.cos(a)), s, font=maps.font("Oswald", 84), fill=c, anchor="mm")
    formula(d, cx, cy - r * 0.42, "U_{BC}", 76, (20, 20, 24), "Oswald", "m")
    return im


PLATE_KNOB = (0.155, 0.012)                             # on the front plate
KNOB_TURN = 67.0


def amplifier(pic, t, tone=1.0, p=AMPLIFIER, shake=0.0, plate=None, face=None, shows=None):
    """It is called "Kennlinie". Its needle shows the base-collector voltage,
    its knob leads from the forward active region to saturation. Other plates
    need other numbers: `shows` is the needle and the knob, from -1 to 1, and
    the lamp."""
    if shows is None:
        ib, uce, ic, ube, ubc = score.state(t)
        shows = ubc / 0.62, knob(t, ib), "jewel" if ubc > 0.05 else "jewel_green" if ib > 1 else "jewel_off"
    new = lambda q=None: pic.thing(p if q is None else p * q, tone=tone)
    t0 = new()
    t0.box((1.10, 0.60, 0.40), "tolex", (0, 0.32, 0), round=0.03)
    t0.box((1.00, 0.50, 0.06), "tolex", (0, 0.32, 0.20), op=CUT, round=0.01)
    t0 = new()
    t0.box((1.00, 0.50, 0.02), "cloth", (0, 0.32, 0.175))
    t0 = new()
    for s in (1, -1):
        t0.limb((s * 0.495, 0.075, 0.195), (s * 0.495, 0.565, 0.195), 0.006, 0.006, "piping")
        t0.limb((-0.495, 0.32 + s * 0.245, 0.195), (0.495, 0.32 + s * 0.245, 0.195), 0.006, 0.006, "piping")
    name = sheet("brand", label_map("Kennlinie", 400, 110, 92, (236, 196, 108), (22, 22, 24), "Fredoka"), (0.30, 0.0825))
    q = Place((-0.28, 0.485, 0.0))
    badge = new(q)
    badge.box((0.318, 0.1005, 0.016), "bakelite", (0, 0, 0.190), round=0.004)
    inlay(pic, badge, p * q, name, (0.30, 0.0825), (0, 0, 0.198), tone)
    # The head on top.
    h = Place((0, 0.83 + 0.004 * shake, 0))
    t0 = new(h)
    t0.box((1.10, 0.40, 0.36), "tolex", round=0.03)
    t0.box((1.03, 0.33, 0.06), "tolex", (0, 0, 0.18), op=CUT, round=0.01)
    new(h * Place((0, 0, 0.160))).box((1.02, 0.32, 0.02), sheet("front_plate", plate or front_plate(), (1.02, 0.32), rough=0.35))
    new(h * Place((0, 0.235, 0))).limb((-0.16, 0, 0), (0.16, 0, 0), 0.016, 0.016, "tolex")
    # Instrument
    m = h * Place((-0.285, 0.005, 0.172))
    t0 = new(m)
    t0.box((0.36, 0.26, 0.05), "bakelite", round=0.02)
    t0.box((0.30, 0.20, 0.06), "bakelite", (0, 0, 0.025), op=CUT, round=0.008)
    new(m * Place((0, 0, 0.004))).box((0.30, 0.20, 0.008), sheet("dial", face or dial(), (0.30, 0.20), glow=0.55))
    a = clamp(shows[0], -1.06, 1.06) * 47
    new(m * Place((0, -0.102, 0.013), turn(0, 0, -a))).limb((0, 0.018, 0), (0, 0.172, 0), 0.0032, 0.0014, "needle")
    new(m).box((0.30, 0.030, 0.03), "bakelite", (0, -0.098, 0.014), round=0.006)
    # Knob
    k = h * Place((PLATE_KNOB[0], PLATE_KNOB[1], 0.170), turn(0, 0, -clamp(shows[1], -1, 1) * KNOB_TURN))
    t0 = new(k)
    t0.cone(0.078, 0.068, 0.05, "bakelite", (0, 0, 0.025), axis=(0, 0, 1), round=0.008)
    for i in range(16):
        q = math.tau * (i + 0.5) / 16
        t0.limb((0.083 * math.sin(q), 0.083 * math.cos(q), 0), (0.073 * math.sin(q), 0.073 * math.cos(q), 0.06), 0.006, 0.006, "bakelite", op=CUT, k=0.002)
    new(k).box((0.011, 0.056, 0.006), "chalk", (0, 0.042, 0.051), round=0.002)
    # Lamp and tubes
    new(h).ball(0.018, shows[2], (0.455, 0.105, 0.176))
    return p * h


def knob(t, ib):
    """-1 forward active, 0 on the edge, 1 saturated."""
    if score.swing(t) is not None:                      # the signal swings, the knob does not
        return -0.55 + 1.55 * score.turned(t)
    return -1 + ib / 43.0 if ib < 43 else min((ib - 43) / 17, 1)


# ------------------------------------------------------------ on the desk
DESK = Place((-1.98, P, 0.95), turn(9))
SCOPE = DESK * Place((-0.22, 0.805, 0.0), turn(4))
MASCOT = DESK * Place((0.22, 0.803, -0.02), turn(6))


def desk(pic, tone=1.0):
    t = pic.thing(DESK, tone=tone)
    t.box((1.30, 0.045, 0.62), "bench_top", (0, 0.78, 0), round=0.01)
    t = pic.thing(DESK, tone=tone)
    t.box((1.22, 0.72, 0.03), "panel", (0, 0.40, 0.26))
    for s in (1, -1):
        t.box((0.03, 0.76, 0.54), "anthracite", (s * 0.60, 0.38, 0))
    t = pic.thing(DESK * Place((0.49, 0.803, -0.08), turn(16)), tone=tone)
    for i, (w, h, d, m) in enumerate(((0.25, 0.045, 0.18, "book_a"), (0.23, 0.035, 0.17, "book_b"), (0.21, 0.030, 0.16, "book_c"))):
        y = (0.0225, 0.0625, 0.095)[i]
        t.box((w, h, d), m, (0, y, 0), rot=turn(i * 9 - 6), round=0.004)
    t = pic.thing(DESK * Place((0.44, 0.803, 0.20)), tone=tone)
    t.drum(0.038, 0.085, "mug", (0, 0.0425, 0), round=0.005)
    t.drum(0.033, 0.085, "mug", (0, 0.052, 0), op=CUT)
    t.ring(0.026, 0.006, "mug", (0.045, 0.043, 0), axis=(0, 0, 1))
    pic.thing(DESK * Place((0.44, 0.803, 0.20)), tone=tone).drum(0.034, 0.05, "coffee", (0, 0.040, 0))


@functools.lru_cache(None)
def raster():
    """Ten by eight squares: 0.30 x 0.24 m."""
    w, h = 600, 480
    im = Image.new("RGB", (w, h), (4, 20, 16))
    d = ImageDraw.Draw(im)
    for i in range(11):
        d.line([i * 60, 0, i * 60, h], fill=(24, 74, 60), width=2)
    for i in range(9):
        d.line([0, i * 60, w, i * 60], fill=(24, 74, 60), width=2)
    formula(d, 20, 52, "U_{CE}", 44, (255, 226, 58), "Oswald")
    formula(d, 20, 462, "U_{BC}", 44, (96, 190, 255), "Oswald")
    formula(d, w - 12, 232, "0 V", 32, (150, 176, 164), "Oswald", "r")
    return im


SCREEN = Place((-0.055, 0.19, 0.165))                   # on the scope


def wave(t):
    """What the scope shows at phase 0..1 twice: (UCE, UBC) as functions of
    the phase; the guitar sets the height. Twice the voltage that saturates is
    enough: with more the base would leave the screen."""
    s = score.section(t)
    e = (t - song.START["lab"]) / song.EIGHTH
    if s == "lab" or s.startswith("verse") or s == "pre1":
        big = score.drive(t if s == "lab" else 0.0) * (0.75 + 0.25 * math.cos(math.tau * score.beat(t)))
    elif s in ("opening", "outro"):
        big = 0.0
    else:
        big = 2.0
    big = min(big, 2.0)
    return lambda x: transistor.amplify(big * (np.sin(math.tau * x) + 0.25 * np.sin(2 * math.tau * x + 0.6)))


def scope(pic, t, tone=1.0, p=SCOPE, fine=1, grid=None, traces=None):
    """An oscilloscope with two traces that come from the same transistor, or
    with others: (x from 0 to 2, y from -1 to 1, material)."""
    new = lambda q=None: pic.thing(p if q is None else p * q, tone=tone)
    t0 = new()
    t0.box((0.52, 0.36, 0.30), "case_s", (0, 0.19, 0), round=0.02)
    t0.box((0.33, 0.27, 0.04), "case_s", (-0.055, 0.19, 0.15), op=CUT, round=0.01)
    new(SCREEN * Place((0, 0, -0.022))).box((0.30, 0.24, 0.006), sheet("raster", grid or raster(), (0.30, 0.24), glow=0.9, rough=0.1))
    t0 = new()
    for i, (x, y) in enumerate(((0.165, 0.30), (0.225, 0.30), (0.165, 0.22), (0.225, 0.22), (0.165, 0.14), (0.225, 0.14))):
        t0.drum(0.020, 0.03, "bakelite", (x, y, 0.160), axis=(0, 0, 1), round=0.004)
    for x in (0.16, 0.20, 0.24):
        t0.drum(0.011, 0.025, "alu", (x, 0.065, 0.158), axis=(0, 0, 1))
    t0 = new(SCREEN * Place((0, 0, -0.016)))
    t0.limb((-0.148, 0, 0), (0.148, 0, 0), 0.0008, 0.0008, "zero_line")
    if traces is None:
        x = np.linspace(0, 2, 44 * fine + 1)
        uce, ubc = wave(t)(x)
        traces = (x, uce * 0.0195 / 0.118, "trace_y"), (x, ubc * 0.0195 / 0.118, "trace_b")
    for x, y, m in traces:
        t0 = new(SCREEN * Place((0, 0, -0.015)))
        x, y = np.asarray(x) * 0.148 - 0.148, np.clip(y, -1, 1) * 0.118
        for i in range(len(x) - 1):
            t0.limb((x[i], y[i], 0), (x[i + 1], y[i + 1], 0), 0.0021, 0.0021, m)


stuff("case_s", a="#c9cdc8", rough=0.45, clay=0.0006)


def mascot(pic, p, t, mood=1.0, tone=1.0, look=(0, 0), sleepy=0.0):
    """A transistor in its plastic case, on three legs, with a face on the
    flat side. It cannot stand still."""
    b = score.beat(t)
    hop = abs(math.sin(math.pi * b)) * 0.05 * mood
    lean = 9 * mood * math.sin(math.pi * b)
    q = p * Place((0, hop, 0), turn(0, 0, lean))
    t0 = pic.thing(q, tone=tone)
    t0.drum(0.085, 0.17, "black_plastic", (0, 0.235, -0.01), round=0.010)
    t0.box((0.30, 0.30, 0.10), "black_plastic", (0, 0.235, 0.085), op=CUT, round=0.002)
    t0 = pic.thing(q, tone=tone)
    for s in (1, 0, -1):
        k = math.sin(math.pi * b + s) * 0.012 * mood
        t0.limb((s * 0.034, 0.16, 0.0), (s * 0.036 + k, 0.08, 0.01), 0.0055, 0.0055, "leg_wire")
        t0.limb((s * 0.036 + k, 0.08, 0.01), (s * 0.050, 0.0 - hop * 0.6, 0.0), 0.0055, 0.0055, "leg_wire")
    t0 = pic.thing(q, tone=tone)
    for s in (1, -1):
        e = vec(s * 0.030, 0.268, 0.034)
        t0.egg((0.022, 0.026 * (1 - 0.75 * sleepy), 0.013), "white", tuple(e))
        t0.ball(0.0095, "pupil", tuple(e + vec(0.008 * look[0], 0.008 * look[1] - 0.012 * sleepy, 0.0095)))
    o = (0.35 + 0.65 * abs(math.sin(math.pi * b))) * mood
    t0 = pic.thing(q, tone=tone)
    t0.egg((0.026, 0.004 + 0.015 * o, 0.008), "tongue", (0, 0.205, 0.034))
    return q


# ---------------------------------------------------------------- the room
def walls(pic, back=True, sides=True, rear=False, ceiling=True, lit=True, kind="song"):
    """Front wall with the board at z = 0, rear wall behind the last row."""
    x, d = WIDE / 2, DEEP
    box(pic, (-x, -0.2, -0.1), (x, 0, d), "lino")
    box(pic, (-x, 0, 0), (x, P, 2.55), "podium", round=0.006)
    box(pic, (-x, P - 0.02, 2.55), (x, P + 0.004, 2.57), "alu")
    if back:
        box(pic, (-x, 0, -0.1), (x, HIGH, 0), "panel")
        frame(pic, kind)
        for s in (1, -1):
            t = pic.thing(Place((s * 2.86, P + 1.35, 0.13)))
            t.box((0.34, 1.50, 0.24), "anthracite", round=0.015)
            t = pic.thing(Place((s * 2.86, P + 1.35, 0.255)))
            for i in range(5):
                t.drum(0.115, 0.012, "black_plastic", (0, -0.58 + 0.29 * i, 0), axis=(0, 0, 1), round=0.005)
                t.cone(0.095, 0.040, 0.03, "anthracite", (0, -0.58 + 0.29 * i, 0.004), axis=(0, 0, -1))
                t.ball(0.036, "black_plastic", (0, -0.58 + 0.29 * i, -0.004))
    if sides:
        for s in (1, -1):
            a = s * x
            box(pic, (a, 0, -0.1), (a + s * 0.1, HIGH, d), "white_wall")
            box(pic, (a - s * 0.03, 0, 0), (a, 1.25, d), "panel", round=0.004)
            box(pic, (a - s * 0.045, 1.25, 0), (a, 1.29, d), "edge", round=0.004)
    if rear:
        box(pic, (-x, 0, d), (x, HIGH, d + 0.1), "white_wall")
        box(pic, (-x, 0, d - 0.03), (x, 2.2, d), "panel", round=0.004)
        # The booth of the projector, and the way out.
        box(pic, (-0.5, 2.55, d - 0.02), (0.5, 3.05, d), "anthracite", round=0.01)
        box(pic, (-0.42, 2.62, d - 0.03), (0.42, 2.98, d - 0.01), "bakelite")
        for s in (1, -1):
            box(pic, (s * 2.45, 1.0, d - 0.06), (s * 3.45, 3.0, d - 0.02), "anthracite", round=0.01)
            box(pic, (s * 2.60, 3.10, d - 0.07), (s * 3.30, 3.34, d - 0.03), "exit_sign", round=0.01)
    if ceiling:
        box(pic, (-x, HIGH, -0.1), (x, HIGH + 0.1, d), "ceil")
        for z in (1.6, 3.6, 5.6, 7.4):
            for s in (-2.1, 0, 2.1):
                box(pic, (s - 0.62, HIGH - 0.03, z - 0.11), (s + 0.62, HIGH - 0.002, z + 0.11), "tube" if lit else "tube_off", round=0.01)


SPOTS = ((-2.3, 2.3), (-0.8, 2.3), (0.8, 2.3), (2.3, 2.3))


def truss(pic):
    """A bar with lamps over the edge of the podium."""
    t = pic.thing(Place((0, 3.55, 2.3)))
    for y, z in ((0.06, -0.06), (0.06, 0.06), (-0.05, 0)):
        t.limb((-3.3, y, z), (3.3, y, z), 0.014, 0.014, "alu")
    for i in range(22):
        x = -3.15 + 0.30 * i
        t.limb((x, 0.06, -0.06 if i % 2 else 0.06), (x + 0.15, -0.05, 0), 0.006, 0.006, "alu")
        t.limb((x + 0.15, -0.05, 0), (x + 0.30, 0.06, 0.06 if i % 2 else -0.06), 0.006, 0.006, "alu")


def spot(pic, x, aim, color, on=1.0, mat=None):
    """One of the lamps at the truss, turned to where it shines."""
    at = vec(x, 3.38, 2.3)
    d = unit(np.asarray(aim, float) - at)
    t = pic.thing(Place(at, along(-d)))
    t.cone(0.085, 0.060, 0.20, "anthracite", round=0.01)
    if on > 0.02:
        pic.thing(Place(at, along(-d))).drum(0.072, 0.01, mat or "tube", (0, -0.102, 0))
    return at + d * 0.14


# ------------------------------------------------------------- the benches
ROWS = ((3.95, 0.16), (5.05, 0.46), (6.15, 0.76))       # where they sit, and how high
SEATS = (-1.95, -0.65, 0.65, 1.95)


def benches(pic, rows=(0, 1, 2)):
    """Three rows that rise; the class looks towards -z."""
    for k in rows:
        z, y = ROWS[k]
        box(pic, (-3.1, 0 if k == 0 else ROWS[k - 1][1] - 0.02, z - 0.62), (3.1, y, z + 0.52), "podium", round=0.01)
        t = pic.thing(Place((0, y, z)))
        t.box((5.6, 0.04, 0.38), "bench_top", (0, 0.66, -0.40), round=0.012)
        t = pic.thing(Place((0, y, z)))
        t.box((5.5, 0.60, 0.03), "bench_front", (0, 0.34, -0.555), round=0.006)
        for s in (-2.72, 0, 2.72):
            t.box((0.05, 0.64, 0.34), "anthracite", (s, 0.32, -0.40))
        for x in SEATS:
            t = pic.thing(Place((x, y, z)))
            t.box((0.46, 0.05, 0.36), "felt_seat", (0, 0.40, 0.08), round=0.02)
            t.box((0.46, 0.36, 0.05), "felt_seat", (0, 0.62, 0.30), round=0.02)
            t.limb((0, 0, 0.16), (0, 0.38, 0.12), 0.03, 0.03, "anthracite")


def clutter(pic):
    """What lies on the benches."""
    r = random.Random(11)
    for z, y in ROWS:
        for x in SEATS:
            p = Place((x + r.uniform(-0.12, 0.12), y + 0.682, z - 0.40), turn(r.uniform(-14, 14)))
            pic.thing(p).box((0.20, 0.008, 0.27), "pages", round=0.002)
            pic.thing(p * Place((0.06, 0.01, 0.02), turn(r.uniform(20, 70)))).limb((0, 0, -0.06), (0, 0, 0.06), 0.005, 0.005, r.choice(["book_a", "book_b", "book_c"]))
            if r.random() < 0.5:
                q = p * Place((r.choice([-0.30, 0.30]), 0.0, 0.0))
                pic.thing(q).cone(0.030, 0.040, 0.10, r.choice(["mug", "book_b", "book_a"]), (0, 0.05, 0), round=0.004)


def lectern(pic, tone=1.0, at=(-0.95, P, 1.72)):
    p = Place(at)
    t = pic.thing(p, tone=tone)
    t.box((0.78, 1.00, 0.04), "panel", (0, 0.50, 0.20), round=0.006)
    for s in (1, -1):
        t.box((0.04, 1.00, 0.42), "panel", (s * 0.37, 0.50, 0), round=0.006)
    t = pic.thing(p * Place((0, 1.02, 0.0), turn(0, -12)), tone=tone)
    t.box((0.84, 0.035, 0.48), "bench_top", round=0.008)
    t.box((0.84, 0.03, 0.02), "bench_top", (0, 0.02, -0.23), round=0.006)
    name = sheet("hall_sign", label_map("Hörsaal 7", 420, 120, 84, (30, 30, 34), (226, 228, 232), "Oswald"), (0.42, 0.12))
    pic.thing(p * Place((0, 0.66, 0.222)), tone=tone).box((0.42, 0.12, 0.008), name, round=0.003)
    t = pic.thing(p * Place((0.25, 1.02, 0.10)), tone=tone)
    t.wire((0, 0, 0), (0, 0.16, 0.0), (-0.03, 0.22, -0.09), 0.005, "anthracite")
    t.egg((0.020, 0.020, 0.032), "anthracite", (-0.032, 0.225, -0.11), rot=turn(18, 20))
