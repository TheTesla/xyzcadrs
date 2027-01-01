"""The places: two rooms with a thin wall between them, the stairs, the
house from outside. The street is towards +z."""

import math
import random

import maps
from kit import *

TOP = 2.5                                   # height of a room

# ------------------------------------------------------------- materials
stuff("paper_b", STRIPES, "#7f775c", "#a39a78", rough=0.9, scale=0.17, extra=0.9, bump=0.0006)
stuff("plaster", a="#cfc8b8", rough=0.95, clay=0.0008)
stuff("ceiling", a="#d8d2c4", rough=0.95)
stuff("boards_b", PLANKS, "#5d4430", "#3c2a1c", rough=0.5, scale=0.13, bump=0.004, extra=1)
stuff("skirting", a="#4a3626", rough=0.5)
stuff("oak", WOOD, "#8a5a30", "#5c3a1c", rough=0.45, scale=0.10, bump=0.0006, extra=0)
stuff("oak_y", WOOD, "#8a5a30", "#5c3a1c", rough=0.45, scale=0.10, bump=0.0006, extra=1)
stuff("dark_oak", WOOD, "#4c2f1a", "#2e1b0e", rough=0.4, scale=0.10, bump=0.0006, extra=0)
stuff("dark_oak_y", WOOD, "#4c2f1a", "#2e1b0e", rough=0.4, scale=0.10, bump=0.0006, extra=1)
stuff("frame", a="#e9e4d8", rough=0.5, clay=0.0006)
stuff("slat", a="#d8d2c2", rough=0.5)
stuff("cork", FELT, "#a9794a", "#7f5630", rough=0.95, scale=0.014, bump=0.002, extra=1.0)
stuff("string", a="#b3161c", rough=0.8, sheen=0.5)
stuff("pin", a="#d8322c", rough=0.2, f0=0.05)
stuff("case", a="#cfc5a6", rough=0.55, clay=0.0006)
stuff("case_dark", a="#8b8369", rough=0.6)
stuff("keys", a="#ded6bd", rough=0.5)
stuff("black", a="#121214", rough=0.4, f0=0.05)
stuff("steel", a="#b8bbc0", rough=0.28, metal=1.0)
stuff("brass", a="#c9943a", rough=0.26, metal=1.0, clay=0.0008)
stuff("shade_g", SHADE, "#2f8f63", rough=0.5, glow=0.35, extra=0.6)
stuff("bulb", a="#ffd9a0", glow=14)
stuff("rug_b", CHECK, "#6b2f2a", "#3c2230", rough=0.95, sheen=0.8, scale=0.22, extra=0.3)
stuff("china", a="#f0ece2", rough=0.2, f0=0.05)
stuff("bread", FELT, "#b67a3e", "#8f5827", rough=0.9, scale=0.01, bump=0.002)
stuff("sausage", FELT, "#a9665a", "#8d4f45", rough=0.7, scale=0.008, bump=0.0015)
stuff("loco", a="#1f5b3a", rough=0.3, f0=0.05)
stuff("loco_red", a="#b3221e", rough=0.3, f0=0.05)
stuff("night", a="#060a16", rough=1.0, glow=1.0)
stuff("radiator", a="#dedacd", rough=0.4)


def sheet(name, picture, size, glow=0.0, rough=0.85, **o):
    """Paper, cloth or screen with something on it."""
    return stuff(name, GLOWMAP if glow else MAP, "#ffffff", rough=rough, glow=glow, map=picture, size=size, **o)


def box(pic, a, b, mat, **o):
    """A box between two corners."""
    a, b = np.minimum(a, b), np.maximum(a, b)
    return pic.thing(Place((a + b) / 2)).box(tuple(b - a), mat, **o)


def window(pic, x, y, z, w, h, frame="frame", sill=True, bars=True, depth=0.10):
    """The wooden frame in an opening that is there already."""
    t = pic.thing(Place((x, y, z)))
    for s in (1, -1):
        t.box((0.05, h, depth), frame, (s * (w / 2 - 0.025), 0, 0), round=0.006)
        t.box((w, 0.05, depth), frame, (0, s * (h / 2 - 0.025), 0), round=0.006)
    if bars:
        t.box((0.045, h, depth * 0.6), frame, round=0.006)
        t.box((w, 0.035, depth * 0.6), frame, (0, h * 0.18, 0), round=0.006)
    if sill:
        box(pic, (x - w / 2 - 0.06, y - h / 2 - 0.035, z - 0.24), (x + w / 2 + 0.06, y - h / 2, z + 0.05), frame, round=0.01)


def door(pic, x, z, w=0.86, h=2.05, mat="dark_oak_y", open=0.0, hinge=1, spy=True, locks=0, face=1):
    """A door in a wall across z; `open` in degrees into the room."""
    t = pic.thing(Place((x, 0, z)))
    for s in (1, -1):
        t.box((0.08, h + 0.08, 0.14), mat, (s * (w / 2 + 0.04), (h + 0.08) / 2, 0), round=0.01)
    t.box((w + 0.16, 0.08, 0.14), mat, (0, h + 0.04, 0), round=0.01)
    d = Place((x + hinge * w / 2, 0, z), turn(hinge * open * face))
    k = -hinge
    t = pic.thing(d)
    t.box((w, h, 0.045), mat, (k * w / 2, h / 2, 0), round=0.004)
    for y, q in ((0.50, 0.62), (1.45, 0.85)):
        t.box((w * 0.66, q, 0.02), mat, (k * w / 2, y, face * 0.030), round=0.012, op=CUT, k=0.01)
    t = pic.thing(d)
    t.ball(0.030, "brass", (k * (w - 0.08), 1.02, face * 0.075))
    t.drum(0.010, 0.06, "brass", (k * (w - 0.08), 1.02, face * 0.045), axis=(0, 0, 1))
    if spy:
        t.ring(0.018, 0.007, "brass", (k * w / 2, 1.45, face * 0.026), axis=(0, 0, 1))
        t.ball(0.014, "black", (k * w / 2, 1.45, face * 0.022))
    for i in range(locks):
        y = 1.18 + 0.13 * i
        t.box((0.11, 0.07, 0.035), "steel", (k * (w - 0.09), y, face * 0.035), round=0.008)
        t.box((0.10, 0.020, 0.018), "brass", (k * (w + 0.01), y, face * 0.045), round=0.006)
    return d


# ----------------------------------------------------------- Broemmel's room
SEAT = (-2.1, -0.47)                        # where he sits at his desk


def room_b(pic, photos=(), time=(19, 42, 10), log=None, typed="", walls=("back", "left", "right", "front"), lamp=True,
           blinds=18, monitor=True, bars=True):
    """Dark, tidy, and everything has its number."""
    x0, x1, z0, z1 = -3.7, -0.1, -1.6, 1.6
    box(pic, (x0, -0.1, z0), (x1, 0, z1), "boards_b")
    box(pic, (-3.0, 0, -1.05), (-1.1, 0.014, 0.75), "rug_b", round=0.006)
    if "top" not in walls:
        box(pic, (x0, TOP, z0 - 0.1), (x1, TOP + 0.1, z1 + 0.1), "ceiling")
    if "back" in walls:
        box(pic, (x0 - 0.1, 0, z0 - 0.1), (x1, TOP, z0), "paper_b")
        box(pic, (x0, 0, z0), (x1, 0.10, z0 + 0.02), "skirting", round=0.004)
        door(pic, -0.72, z0 + 0.01, locks=3)
        board(pic, photos)
        # Clock, certificate, calendar, and a shelf with the engine.
        t = pic.thing(Place((-1.42, 2.02, z0 + 0.03)))
        t.drum(0.205, 0.07, "black", axis=(0, 0, 1), round=0.01)
        sheet("clock_b", maps.clock(*time), (0.36, 0.36), glow=0.55)
        t = pic.thing(Place((-1.42, 2.02, z0 + 0.067)))
        t.box((0.36, 0.36, 0.012), "clock_b")
        t.drum(0.18, 0.05, "black", axis=(0, 0, 1), op=COMMON)
        picture(pic, "certificate", maps.certificate(), (-1.42, 1.50, z0 + 0.012), 0.34, "dark_oak")
        picture(pic, "calendar", maps.calendar(), (-0.06 - 1.28 + 0.18, 1.02, z0 + 0.006), 0.17)
    if "left" in walls:
        box(pic, (x0 - 0.1, 0, z0), (x0, TOP, z1), "paper_b")
        shelf_b(pic, x0)
    if "right" in walls:
        box(pic, (x1, 0, z0), (0, TOP, z1), "paper_b")
        box(pic, (x1 - 0.02, 0, z0), (x1, 0.10, z1), "skirting", round=0.004)
    wx, wy, ww, wh = -2.05, 1.52, 1.30, 1.25
    if "front" in walls:
        t = pic.thing(Place(((x0 + x1) / 2, TOP / 2, z1 + 0.06)))
        t.box((x1 - x0 + 0.2, TOP, 0.12), "paper_b")
        t.box((ww, wh, 0.5), "frame", (wx - (x0 + x1) / 2, wy - TOP / 2, 0), op=CUT)
        window(pic, wx, wy, z1 + 0.06, ww, wh, bars=bars)
        t = pic.thing(Place((wx, 0.42, z1 - 0.06)))
        for i in range(9):
            t.box((0.09, 0.55, 0.07), "radiator", ((i - 4) * 0.105, 0, 0), round=0.03)
    if blinds is not None:
        t = pic.thing(Place((wx, wy, z1 - 0.01)))
        n = 17
        for i in range(n):
            t.box((ww - 0.02, 0.0035, 0.056), "slat", (0, (i - (n - 1) / 2) * wh / n, 0), rot=turn(0, blinds))
        t = pic.thing(Place((wx, wy, z1 - 0.01)))
        for s in (1, -1):
            t.limb((s * 0.42, -wh / 2, 0.03), (s * 0.42, wh / 2, 0.03), 0.0025, 0.0025, "slat")
        t.box((ww, 0.035, 0.06), "slat", (0, wh / 2 - 0.01, 0), round=0.006)
    desk(pic, log, typed, lamp, monitor)


def picture(pic, name, image, at, w, frame=None, rot=None, glow=0.0):
    """Something flat on a wall."""
    h = w * image.height / image.width
    sheet(name, image, (w, h), glow=glow)
    p = Place(at, rot)
    if frame:
        pic.thing(p).box((w + 0.05, h + 0.05, 0.022), frame, round=0.005)
    pic.thing(p.moved(0, 0, 0.012 if frame else 0.0)).box((w, h, 0.004), name)


def board(pic, photos):
    """Who knows whom, and since when."""
    x, y, z = -2.62, 1.52, -1.585
    t = pic.thing(Place((x, y, z)))
    t.box((1.50, 1.02, 0.025), "cork", round=0.004)
    t = pic.thing(Place((x, y, z)))
    for s in (1, -1):
        t.box((1.56, 0.04, 0.04), "dark_oak", (0, s * 0.52, 0), round=0.006)
        t.box((0.04, 1.06, 0.04), "dark_oak_y", (s * 0.76, 0, 0), round=0.006)
    spots = [(-0.50, 0.22, -5), (-0.02, 0.27, 3), (0.48, 0.20, -3), (-0.28, -0.24, 4), (0.24, -0.24, -6)]
    pins = []
    for i, (q, (a, b, w)) in enumerate(zip(photos, spots)):
        picture(pic, f"photo{i}", q, (x + a, y + b, z + 0.016 + 0.001 * i), 0.24, rot=turn(0, 0, w))
        pins.append((x + a, y + b + 0.115, z + 0.03))
    notes = [("WARUM SO\nFRÖHLICH?", (-0.62, -0.27, 7), (246, 226, 120)), ("19:04 GELÄCHTER\n19:07 SCHON WIEDER\nGELÄCHTER", (0.60, -0.28, -4), (232, 232, 228)),
             ("LASTENRAD:\nLAST WOVON?", (-0.27, 0.34, -7), (160, 210, 226)), ("KUCHEN??", (0.23, 0.39, 6), (246, 226, 120)),
             ("WER IST\nMIA?", (-0.02, -0.40, 3), (240, 170, 170))]
    for i, (text, (a, b, w), c) in enumerate(notes):
        picture(pic, f"note{i}", maps.note(text, c, i), (x + a, y + b, z + 0.022), 0.17, rot=turn(0, 0, w))
    if pins:
        t = pic.thing()
        for p in pins:
            t.ball(0.011, "pin", p)
        t = pic.thing()
        for i, j in ((0, 1), (1, 2), (0, 3), (1, 3), (1, 4), (2, 4), (3, 4)):
            if max(i, j) < len(pins):
                t.limb(pins[i], pins[j], 0.0028, 0.0028, "string")


def shelf_b(pic, x0):
    """On the left wall: folders by year, and the engine."""
    for y in (1.05, 1.50, 1.95):
        box(pic, (x0, y, -1.2), (x0 + 0.30, y + 0.03, 0.6), "dark_oak", round=0.004)
    r = random.Random(4)
    for y in (1.08, 1.53):
        z = -1.15
        t = None
        i = 0
        while z < 0.50:
            w = r.uniform(0.06, 0.085)
            if i % 6 == 0:
                t = pic.thing()
            name = f"folder{r.randint(0, 3)}"
            t.box((0.26, 0.32, w - 0.006), name, (x0 + 0.15, y + 0.16, z + w / 2), round=0.006)
            t.ring(0.014, 0.004, "steel", (x0 + 0.281, y + 0.07, z + w / 2), axis=(1, 0, 0))
            z += w
            i += 1
    engine(pic, Place((x0 + 0.17, 1.98, -0.55), turn(90)))


for i, c in enumerate(("#3a4250", "#4d4a42", "#2f3a34", "#54413a")):
    stuff(f"folder{i}", FELT, c, rough=0.8, scale=0.02, bump=0.0006, extra=0.0)


def engine(pic, p, k=1.0):
    """A little steam engine."""
    t = pic.thing(p)
    t.drum(0.055 * k, 0.26 * k, "loco", (0.04 * k, 0.11 * k, 0), axis=(1, 0, 0), round=0.006)
    t.drum(0.058 * k, 0.014 * k, "brass", (0.10 * k, 0.11 * k, 0), axis=(1, 0, 0))
    t.cone(0.020 * k, 0.028 * k, 0.07 * k, "black", (0.13 * k, 0.19 * k, 0), round=0.003)
    t.egg((0.022 * k, 0.026 * k, 0.022 * k), "brass", (0.03 * k, 0.168 * k, 0))
    t = pic.thing(p)
    t.box((0.12 * k, 0.16 * k, 0.125 * k), "loco", (-0.13 * k, 0.135 * k, 0), round=0.006)
    t.box((0.15 * k, 0.014 * k, 0.15 * k), "black", (-0.13 * k, 0.222 * k, 0), round=0.005)
    t.box((0.06 * k, 0.06 * k, 0.2 * k), "black", (-0.13 * k, 0.165 * k, 0), op=CUT)
    t = pic.thing(p)
    t.box((0.40 * k, 0.022 * k, 0.115 * k), "loco_red", (0, 0.045 * k, 0), round=0.004)
    for s in (1, -1):
        for x in (-0.13, -0.04, 0.05, 0.14):
            t.drum(0.032 * k, 0.014 * k, "loco_red", (x * k, 0.032 * k, s * 0.056 * k), axis=(0, 0, 1), round=0.003)


SCREEN_AT = Place((-2.66, 0.755, 0.20), turn(142))      # foot of the monitor


def desk(pic, log, typed, lamp, monitor):
    top = 0.74
    box(pic, (-3.02, top - 0.04, -0.20), (-1.48, top, 0.52), "oak", round=0.008)
    for x in (-2.97, -1.53):
        box(pic, (x - 0.03, 0, -0.16), (x + 0.03, top - 0.04, 0.48), "oak_y", round=0.008)
    box(pic, (-3.0, 0.35, 0.46), (-1.5, top - 0.04, 0.49), "oak")
    if monitor:
        screen(pic, SCREEN_AT, log, typed)
    # Keyboard: he only ever needs two fingers.
    k = Place((-2.10, top + 0.012, -0.05), turn(0, 5))
    t = pic.thing(k)
    t.box((0.44, 0.022, 0.155), "case", round=0.008)
    t = pic.thing(k)
    for j in range(4):
        for i in range(3):
            # Three blocks a row; gaps are cut below.
            t.box((0.128, 0.016, 0.026), "keys", ((i - 1) * 0.134, 0.016, (j - 1.5) * 0.033), round=0.004)
    for i in range(-7, 8):
        t.box((0.0035, 0.05, 0.14), "case_dark", (i * 0.0268, 0.030, 0), op=CUT)
    # Bread with liver sausage, and a mug.
    p = Place((-1.70, top, 0.02))
    t = pic.thing(p)
    t.cone(0.060, 0.105, 0.018, "china", (0, 0.010, 0), round=0.004)
    t = pic.thing(p.turned(25))
    t.box((0.115, 0.016, 0.085), "bread", (0, 0.030, 0), round=0.008)
    t.box((0.100, 0.014, 0.070), "sausage", (0, 0.041, 0), round=0.007)
    t.egg((0.022, 0.030, 0.022), "bread", (0.062, 0.044, 0.038), op=CUT, k=0.004)
    t = pic.thing(Place((-1.60, top, 0.24)))
    t.drum(0.040, 0.092, "china", (0, 0.046, 0), round=0.005, shell=0.0025)
    t.ring(0.024, 0.006, "china", (0.055, 0.048, 0), axis=(0, 0, 1))
    if lamp:
        desk_lamp(pic, Place((-1.66, top, 0.36)))
    # The chair.
    x, z = SEAT
    t = pic.thing(Place((x, 0, z)))
    t.drum(0.215, 0.05, "dark_oak", (0, 0.44, 0), round=0.02)
    t.drum(0.028, 0.40, "black", (0, 0.22, 0))
    for i in range(4):
        a = math.radians(45 + 90 * i)
        t.limb((0, 0.09, 0), (0.25 * math.sin(a), 0.03, 0.25 * math.cos(a)), 0.022, 0.018, "black")
    t = pic.thing(Place((x, 0, z)))
    t.arc(0.235, 0.016, 86, "dark_oak", (0, 0.72, -0.02), rot=turn(180, 90))
    for a in (-60, -30, 0, 30, 60):
        b = math.radians(a)
        t.limb((0.20 * math.sin(b), 0.45, -0.20 * math.cos(b)), (0.235 * math.sin(b), 0.72, -0.02 - 0.235 * math.cos(b)), 0.010, 0.010, "dark_oak")


def desk_lamp(pic, p):
    t = pic.thing(p)
    t.drum(0.075, 0.022, "brass", (0, 0.011, 0), round=0.006)
    t.limb((0, 0.02, 0), (0, 0.30, 0), 0.009, 0.007, "brass")
    t = pic.thing(p.moved(0, 0.315, -0.02))
    t.egg((0.155, 0.062, 0.070), "shade_g", shell=0.003)
    t.half("shade_g", (0, -0.004, 0))
    pic.thing(p.moved(0, 0.318, -0.02), casts=False).egg((0.10, 0.016, 0.016), "bulb")
    pic.lamp(p.at(0, 0.300, -0.02), (1.5, 1.15, 0.72), 0.03, aim=p.at(0, 0, -0.02), cone=(52, 72), shaft=0.5)


def screen(pic, p, log, typed, glow=1.25):
    """A monitor as deep as it is wide. p: middle of its foot, screen to +z."""
    t = pic.thing(p)
    t.box((0.44, 0.38, 0.09), "case", (0, 0.245, 0.12), round=0.022)
    t.box((0.345, 0.265, 0.06), "case_dark", (0, 0.262, 0.172), round=0.012, op=CUT, k=0.006)
    t = pic.thing(p)
    t.box((0.38, 0.32, 0.20), "case", (0, 0.245, 0.0), round=0.03)
    t.cone(0.20, 0.13, 0.16, "case", (0, 0.24, -0.15), axis=(0, 0, -1), round=0.02, k=0.05)
    t = pic.thing(p)
    t.drum(0.13, 0.025, "case", (0, 0.014, 0), round=0.008)
    t.drum(0.07, 0.05, "case", (0, 0.045, 0), round=0.01)
    t = pic.thing(p)
    t.drum(0.008, 0.008, "case_dark", (0.17, 0.085, 0.165), axis=(0, 0, 1))
    sheet("screen", maps.screen(tuple(log or ()), typed), (0.345, 0.265), glow=glow, rough=0.12, shift=(0, 0))
    t = pic.thing(p)
    t.ball(0.9, "screen", (0, 0, 0))
    t.rows.pop()
    # Slightly domed glass: a thick slice of a large ball.
    q = p.moved(0, 0.262, 0.146)
    t = pic.thing(q, casts=True)
    t.box((0.345, 0.265, 0.012), "screen", round=0.004)
    pic.lamp(q.at(0, 0, 0.05), (0.50, 0.66, 0.55), 0.12, aim=q.at(0, 0, 1), cone=(60, 88), shaft=0.3)


# --------------------------------------------------------------- Ruth's room
stuff("paper_r", STRIPES, "#e5b04a", "#efc368", rough=0.9, scale=0.24, extra=0.95, bump=0.0006)
stuff("boards_r", PLANKS, "#b67a45", "#8f5a2e", rough=0.42, scale=0.14, bump=0.003, extra=1)
stuff("mint", a="#8fc9b4", rough=0.35, f0=0.05, clay=0.0006)
stuff("mint_dark", a="#5f9d88", rough=0.4, clay=0.0006)
stuff("worktop", STONE, "#e9dfc8", "#b9a98a", rough=0.3, scale=0.02, extra=0.6)
stuff("enamel", a="#f3efe4", rough=0.22, f0=0.05)
stuff("oven_glow", SHADE, "#ff9a3c", glow=2.2, extra=0.5)
stuff("bench", WOOD, "#e0832c", "#b75f16", rough=0.35, scale=0.09, bump=0.0004, extra=0)
stuff("bench_leg", a="#3f7d4a", rough=0.4)
stuff("tank", a="#c01722", rough=0.14, f0=0.06)
stuff("chrome", a="#dfe2e6", rough=0.10, metal=1.0)
stuff("rubber", a="#17171a", rough=0.7)
stuff("seat", a="#2a1a12", rough=0.45, clay=0.0012)
stuff("iron", a="#4b4e54", rough=0.5, metal=0.7)
stuff("rug_r", DOTS, "#2f7f86", "#f0c33a", rough=0.95, sheen=1.0, scale=0.20)
stuff("leaf", FELT, "#3f8a45", "#2c6a35", rough=0.7, scale=0.02, bump=0.001)
stuff("pot", a="#c4643a", rough=0.8, clay=0.001)
stuff("dough", FELT, "#b9762f", "#7f4716", rough=0.8, scale=0.02, bump=0.0012, extra=1.0)
stuff("sugar", FELT, "#fbf6ec", "#efe5d2", rough=0.9, scale=0.012, bump=0.001)
stuff("chip", a="#f0b23c", rough=0.6)
stuff("bowl", a="#2a78b8", rough=0.2, f0=0.05)
stuff("candle_w", a="#f5efe0", rough=0.5)
stuff("candle_b", a="#3b6fc0", rough=0.5)
stuff("flame", FLAME, "#ffdf8c", "#ff8a2a", glow=16)
stuff("fairy", a="#ffcf7a", glow=7)
for n, c in dict(pink="#ff3f97", red="#e3121d", orange="#ff7a12", yellow="#ffcf1a", green="#1f9a3c", teal="#12b3ac", indigo="#3a35b8",
                 violet="#9327ab", blue="#1f63d8", white="#f6f2ea").items():
    stuff("c_" + n, a=c, rough=0.55, sheen=0.5, clay=0.0006)
    stuff("g_" + n, a=c, rough=0.5, glow=3.0)
    stuff("balloon_" + n, a=c, rough=0.16, f0=0.06)
BRIGHT = ["pink", "red", "orange", "yellow", "green", "teal", "indigo", "violet"]

WINDOW_R = (2.05, 1.52, 1.66)               # middle of Ruth's window
TABLE = (2.15, 0.10)
GARLAND = ((0.35, 2.34, -1.1), (3.5, 2.34, -1.1))


def candlestick(pic, at, lit=9, yaw=0.0, k=1.0, t=0.0, lamp=True, tone=1.0, group=0, candles=9):
    """The Hanukkah menorah: eight lights, and one that lights the others.
    `lit`: how many burn, counted from the one in the middle; `candles`: how
    many there are (one more every evening)."""
    p = Place(at, turn(yaw))
    new = lambda q=p, **o: pic.thing(q, tone=tone, group=group, **o)
    s = new()
    s.cone(0.075 * k, 0.030 * k, 0.035 * k, "brass", (0, 0.018 * k, 0), round=0.006)
    s.limb((0, 0.03 * k, 0), (0, 0.304 * k, 0), 0.0085 * k, 0.0075 * k, "brass", k=0.01)
    for y in (0.075, 0.115, 0.235):
        s.egg((0.017 * k, 0.011 * k, 0.017 * k), "brass", (0, y * k, 0), k=0.006)
    s = new()
    for i in range(4):
        r = (0.052 + 0.047 * i) * k
        s.arc(r, 0.0062 * k, 90, "brass", (0, 0.262 * k, 0), rot=turn(0, 0, 180))
    tips = [(0, 0.310 * k)]
    for i in range(4):
        r = (0.052 + 0.047 * i) * k
        tips += [(-r, 0.268 * k), (r, 0.268 * k)]
    # Lights are lit one evening after the other, from the left.
    order = sorted(tips[1:], key=lambda q: q[0])
    tips = [tips[0]] + order
    s = new()
    for x, y in tips:
        s.cone(0.008 * k, 0.017 * k, 0.020 * k, "brass", (x, y, 0), round=0.002)
    c = new() if candles else None
    for i, (x, y) in enumerate(tips[:candles]):
        c.drum(0.0068 * k, 0.085 * k, "candle_w" if i % 2 == 0 else "candle_b", (x, y + 0.045 * k, 0), round=0.002)
    for i, (x, y) in enumerate(tips[:lit]):
        a = 7 * math.sin(t * 9.1 + i * 2.4) + 5 * math.sin(t * 5.3 + i)
        f = new(Place(p.at(x, y + 0.090 * k, 0), turn(yaw, 0, a)), casts=False)
        f.limb((0, 0.006 * k, 0), (0, 0.034 * k, 0), 0.0072 * k, 0.0012 * k, "flame")
        if lamp:
            w = 1 + 0.10 * math.sin(t * 7.7 + 3 * i) + 0.06 * math.sin(t * 13 + i)
            pic.lamp(p.at(x, y + 0.108 * k, 0.0), tuple(q * w * lamp * 0.16 for q in (1.0, 0.56, 0.22)), 0.012, shaft=0.2)


def motorcycle(pic, p):
    """Her own, since 1968. Front to -x."""
    for x in (-0.68, 0.62):
        t = pic.thing(p)
        t.ring(0.262, 0.046, "rubber", (x, 0.31, 0), axis=(0, 0, 1))
        t = pic.thing(p)
        t.ring(0.222, 0.012, "chrome", (x, 0.31, 0), axis=(0, 0, 1))
        t.drum(0.055, 0.09, "chrome", (x, 0.31, 0), axis=(0, 0, 1), round=0.01)
        for i in range(8):
            a = math.pi * i / 8
            t.limb((x - 0.22 * math.cos(a), 0.31 - 0.22 * math.sin(a), 0), (x + 0.22 * math.cos(a), 0.31 + 0.22 * math.sin(a), 0), 0.0028, 0.0028, "chrome")
    for x, q in ((-0.68, 62), (0.62, 62)):
        t = pic.thing(p)
        t.arc(0.33, 0.055, q, "tank", (x, 0.31, 0), rot=turn(0, 0, 12 if x < 0 else -8))
        t.box((0.9, 0.9, 0.10), "tank", (x, 0.31, 0), op=COMMON, round=0.02, k=0.01)
        t.ring(0.300, 0.050, "tank", (x, 0.31, 0), axis=(0, 0, 1), op=CUT)
    t = pic.thing(p)
    # Tank, seat.
    t.egg((0.235, 0.125, 0.115), "tank", (-0.19, 0.76, 0), rot=turn(0, 0, 8))
    t.box((0.5, 0.2, 0.4), "tank", (-0.17, 0.60, 0), op=CUT, k=0.02)
    t = pic.thing(p)
    t.drum(0.030, 0.018, "chrome", (-0.25, 0.885, 0))
    for s in (1, -1):
        t.egg((0.10, 0.045, 0.010), "chrome", (-0.20, 0.755, s * 0.111), rot=turn(0, 0, 8))
    t = pic.thing(p)
    t.egg((0.27, 0.060, 0.125), "seat", (0.27, 0.735, 0), rot=turn(0, 0, 4))
    t.egg((0.10, 0.06, 0.11), "seat", (0.47, 0.775, 0), k=0.06)
    # Frame.
    t = pic.thing(p)
    for a, b in (((-0.45, 0.80, 0), (0.55, 0.66, 0)), ((-0.45, 0.80, 0), (-0.28, 0.20, 0)), ((-0.28, 0.20, 0), (0.25, 0.18, 0)), ((0.25, 0.18, 0), (0.18, 0.68, 0)),
                 ((0.25, 0.22, 0.07), (0.62, 0.31, 0.07)), ((0.25, 0.22, -0.07), (0.62, 0.31, -0.07))):
        t.limb(a, b, 0.018, 0.018, "black")
    # Engine with cooling fins.
    t = pic.thing(p)
    t.box((0.24, 0.20, 0.19), "iron", (0.02, 0.30, 0), round=0.05)
    t.drum(0.085, 0.24, "chrome", (0.10, 0.30, 0), axis=(0, 0, 1), round=0.02)
    t = pic.thing(p)
    c = Place((-0.07, 0.48, 0), turn(0, 0, 14))
    for i in range(7):
        t.box((0.17, 0.010, 0.17), "iron", c.at(0, (i - 3) * 0.028, 0), rot=c.r, round=0.004)
    t.drum(0.062, 0.24, "iron", c.t, axis=c.r @ np.array([0, 1, 0.0]))
    # Exhaust.
    t = pic.thing(p)
    t.wire((-0.12, 0.53, 0.07), (-0.40, 0.46, 0.14), (-0.18, 0.17, 0.14), 0.022, "chrome")
    t.limb((-0.18, 0.17, 0.14), (0.30, 0.17, 0.14), 0.022, 0.030, "chrome", k=0.01)
    t.limb((0.30, 0.17, 0.14), (0.86, 0.23, 0.14), 0.042, 0.036, "chrome", k=0.02)
    # Fork, handlebar, lamp.
    t = pic.thing(p)
    for s in (1, -1):
        t.limb((-0.68, 0.31, s * 0.075), (-0.46, 0.90, s * 0.075), 0.019, 0.016, "chrome")
    t.wire((-0.34, 1.02, 0.36), (-0.52, 0.94, 0.10), (-0.46, 0.93, 0), 0.0125, "chrome")
    t.wire((-0.34, 1.02, -0.36), (-0.52, 0.94, -0.10), (-0.46, 0.93, 0), 0.0125, "chrome")
    t = pic.thing(p)
    for s in (1, -1):
        t.limb((-0.34, 1.02, s * 0.36), (-0.27, 1.03, s * 0.43), 0.020, 0.020, "rubber")
    t = pic.thing(p)
    t.egg((0.085, 0.090, 0.090), "black", (-0.56, 0.83, 0))
    t.half("chrome", (-0.60, 0.83, 0), up=(1, 0.1, 0))
    t.drum(0.090, 0.012, "chrome", (-0.60, 0.832, 0), axis=(1, 0.1, 0))
    # It stands on its main stand.
    t = pic.thing(p)
    for s in (1, -1):
        t.limb((0.12, 0.20, s * 0.08), (0.18, 0.012, s * 0.15), 0.014, 0.012, "iron")


def bench(pic, p, legs=True):
    """One of the famous benches."""
    t = pic.thing(p)
    t.box((1.30, 0.028, 0.245), "bench", (0, 0.455, 0), round=0.006)
    if legs:
        t = pic.thing(p)
        for x in (-0.46, 0.46):
            for s in (1, -1):
                t.limb((x, 0.44, s * 0.095), (x + 0.02, 0.012, s * 0.115), 0.011, 0.011, "bench_leg")
            t.limb((x + 0.015, 0.12, -0.11), (x + 0.015, 0.12, 0.11), 0.009, 0.009, "bench_leg")
            t.limb((x, 0.28, 0), (x - math.copysign(0.26, x), 0.435, 0), 0.008, 0.008, "bench_leg")


def cake(pic, at, candles=0, lit=True, t=0.0, lamp=1.0, yaw=0.0):
    """A ring cake with a hole in the middle, turned out of its mould.
    `lit`: how many of its candles burn."""
    lit = candles if lit is True else int(lit)
    p = Place(at, turn(yaw))
    c = pic.thing(p)
    c.cone(0.150, 0.105, 0.125, "dough", (0, 0.0725, 0), round=0.035)
    for i in range(10):
        a = math.tau * i / 10
        x, z = math.sin(a), math.cos(a)
        c.limb((0.158 * x, 0.014, 0.158 * z), (0.116 * x, 0.132, 0.116 * z), 0.012, 0.010, "dough", op=CUT, k=0.022)
    c.cone(0.030, 0.042, 0.30, "dough", (0, 0.08, 0), op=CUT, k=0.02)
    c = pic.thing(p)
    c.ring(0.074, 0.030, "sugar", (0, 0.120, 0))
    for i in range(9):
        a = math.tau * i / 9 + 0.2
        c.egg((0.016, 0.026 + 0.010 * (i % 3), 0.014), "sugar", (0.110 * math.sin(a), 0.110 - 0.008 * (i % 2), 0.110 * math.cos(a)), k=0.022)
    c = pic.thing(p)
    c.drum(0.20, 0.012, "china", (0, 0.004, 0), round=0.005)
    w = pic.thing(p)
    for i in range(candles):
        a = math.tau * i / candles
        x, z = 0.076 * math.sin(a), 0.076 * math.cos(a)
        w.drum(0.0062, 0.075, "c_" + BRIGHT[i % 8], (x, 0.180, z), round=0.002)
        if i < lit:
            f = pic.thing(Place(p.at(x, 0.221, z), turn(0, 0, 8 * math.sin(t * 8.3 + 2 * i))), casts=False)
            f.limb((0, 0.005, 0), (0, 0.027, 0), 0.0062, 0.001, "flame")
    if lit:
        for s in (1, -1):
            pic.lamp(p.at(s * 0.05, 0.245, 0.03), tuple(q * 0.30 * lamp * lit / candles * (1 + 0.08 * math.sin(t * 9 + s)) for q in (1, 0.58, 0.24)), 0.03)


def chips(pic, at, seed=1, n=26):
    """A bowl, well filled."""
    t = pic.thing(Place(at))
    t.egg((0.135, 0.085, 0.135), "bowl", (0, 0.085, 0), shell=0.004)
    t.half("bowl", (0, 0.085, 0), up=(0, -1, 0))
    t.drum(0.055, 0.02, "bowl", (0, 0.008, 0), round=0.004, k=0.01)
    r = random.Random(seed)
    for g in range(2):
        t = pic.thing(Place(at))
        for _ in range(n // 2):
            a, q = r.uniform(0, math.tau), 0.100 * math.sqrt(r.random())
            t.egg((0.032, 0.005, 0.026), "chip", (q * math.cos(a), 0.088 + 0.030 * (1 - q / 0.1) + r.uniform(-0.01, 0.014), q * math.sin(a)),
                  rot=turn(r.uniform(0, 360), r.uniform(-50, 50), r.uniform(-50, 50)))


def rainbow_lamp(pic, p, on=1.0, k=1.0):
    """Mia's lamp: six bows, made by Tom in the workshop."""
    t = pic.thing(p)
    t.box((0.36 * k, 0.022 * k, 0.09 * k), "oak", (0, 0.011 * k, 0), round=0.004)
    for i, c in enumerate(("red", "orange", "yellow", "green", "blue", "violet")):
        name = f"bow_{c}_{round(on * 20)}"
        if name not in STUFF.names:
            a = STUFF.rows[STUFF.names["g_" + c]][1:4]
            stuff(name, a=tuple(a), rough=0.4, glow=0.05 + 2.6 * on)
        t = pic.thing(p, casts=False)
        t.arc((0.165 - 0.021 * i) * k, 0.0095 * k, 90, name, (0, 0.024 * k, 0))
        t.half(name, (0, 0.022 * k, 0))
    if on > 0.01:
        for x, c in ((-0.10, (1.0, 0.35, 0.18)), (0.0, (0.9, 0.95, 0.5)), (0.10, (0.35, 0.4, 1.0))):
            pic.lamp(p.at(x * k, 0.12 * k, 0.05), tuple(q * 0.42 * on for q in c), 0.06, shaft=0.3)


def plant(pic, at, k=1.0, seed=1):
    t = pic.thing(Place(at))
    t.cone(0.060 * k, 0.085 * k, 0.13 * k, "pot", (0, 0.065 * k, 0), round=0.008)
    r = random.Random(seed)
    for g in range(2):
        t = pic.thing(Place(at))
        for i in range(7):
            a = math.tau * (i + g * 0.5) / 7
            h, q = r.uniform(0.16, 0.30) * k, r.uniform(0.08, 0.17) * k
            m = (0.4 * q * math.cos(a), 0.13 * k + h * 0.7, 0.4 * q * math.sin(a))
            e = (q * math.cos(a), 0.13 * k + h, q * math.sin(a))
            t.limb((0, 0.12 * k, 0), m, 0.006, 0.004, "leaf")
            t.egg((0.032 * k, 0.065 * k, 0.008 * k), "leaf", e, rot=along((e[0] - m[0], e[1] - m[1], e[2] - m[2]), (0, 1, 0.3)), k=0.01)


def door_r(pic, open=0.0):
    """The door that is always open."""
    return door(pic, 0.72, -1.59, mat="mint", open=open, hinge=-1, spy=False)


def room_r(pic, walls=("back", "left", "right", "front"), party=True, table=True, candles=9, t=0.0, bulbs=1.0, door_open=55.0, oven=True,
           moon=True, stand=True, benches=True, crisps=True, flowers=True):
    """Warm, crowded, and it smells of cake and engine oil."""
    x0, x1, z0, z1 = 0.1, 3.7, -1.6, 1.6
    box(pic, (x0, -0.1, z0), (x1, 0, z1), "boards_r")
    box(pic, (1.15, 0, -0.55), (3.10, 0.016, 0.95), "rug_r", round=0.007)
    if "top" not in walls:
        box(pic, (x0, TOP, z0 - 0.1), (x1, TOP + 0.1, z1 + 0.1), "ceiling")
    dx, dw = 0.72, 0.86
    if "back" in walls:
        w = pic.thing(Place(((x0 + x1) / 2, TOP / 2, z0 - 0.05)))
        w.box((x1 - x0 + 0.2, TOP, 0.10), "paper_r")
        w.box((dw, 2.05 * 2, 0.5), "paper_r", (dx - (x0 + x1) / 2, -TOP / 2, 0), op=CUT)
        if door_open is not None:
            door_r(pic, door_open)
        box(pic, (dx + dw / 2 + 0.06, 0, z0), (x1, 0.10, z0 + 0.02), "frame", round=0.004)
        # The stairs behind the door.
        box(pic, (x0 - 0.5, 0, z0 - 1.3), (x1, TOP, z0 - 1.2), "stair_wall")
        box(pic, (x0 - 0.5, -0.1, z0 - 1.3), (x1, 0, z0 - 0.1), "stair_floor")
        if stand:
            motorcycle(pic, Place((1.98, 0, -1.06), turn(-4)))
        picture(pic, "poster_r", maps.poster("RUTH", "SCHRAUBT SEIT 1961", (30, 74, 92)), (1.53, 1.36, z0 + 0.012), 0.34, "black")
        picture(pic, "drawing", maps.drawing(), (2.30, 1.47, z0 + 0.008), 0.34)
        tools(pic, (2.86, 1.45, z0 + 0.01))
        if party:
            banner(pic, (2.12, 2.16, z0 + 0.10), 2.70)
            red_sign(pic, "sign_party", "PARTY", ">", (1.41, 1.72, z0 + 0.012), 0.30)
            red_sign(pic, "sign_cake", "KUCHEN", ">", (1.90, 1.72, z0 + 0.012), 0.30)
    if "left" in walls:
        box(pic, (0, 0, z0), (x0, TOP, z1), "paper_r")
        box(pic, (x0, 0, z0), (x0 + 0.02, 0.10, z1), "frame", round=0.004)
        shelf_r(pic, x0)
    if "right" in walls:
        box(pic, (x1, 0, z0), (x1 + 0.1, TOP, z1), "paper_r")
        kitchen(pic, x1, oven)
    if "front" in walls:
        wx, wy, wz = WINDOW_R
        ww, wh = 1.45, 1.25
        w = pic.thing(Place(((x0 + x1) / 2, TOP / 2, z1 + 0.06)))
        w.box((x1 - x0 + 0.2, TOP, 0.12), "paper_r")
        w.box((ww, wh, 0.5), "frame", (wx - (x0 + x1) / 2, wy - TOP / 2, 0), op=CUT)
        window(pic, wx, wy, wz, ww, wh, bars=False)
        for s in (1, -1):
            curtain(pic, wx + s * 0.86, wy + 0.05, z1 - 0.05, 0.34, 1.50)
        pic.thing().limb((wx - 1.1, wy + 0.82, z1 - 0.06), (wx + 1.1, wy + 0.82, z1 - 0.06), 0.012, 0.012, "brass")
        if candles is not None:
            candlestick(pic, (wx, wy - wh / 2, z1 - 0.06), candles, t=t)
        if flowers:
            plant(pic, (wx + 0.52, wy - wh / 2, z1 - 0.05), 0.75, 3)
    if party:
        pennants(pic, (x0 + 0.05, 2.36, 0.4), (x1 - 0.05, 2.36, 0.1))
        pennants(pic, (x0 + 0.05, 2.34, -0.95), (x1 - 0.05, 2.36, -0.7), 3)
        for i, (x, y, z, c) in enumerate(((3.40, 1.98, 0.72, "red"), (3.22, 2.10, 0.92, "yellow"), (3.50, 2.14, 1.02, "teal"), (0.36, 2.02, -0.25, "pink"), (0.34, 2.12, 0.05, "orange"))):
            balloon(pic, (x, y + 0.012 * math.sin(t * 1.3 + i), z), c)
    if benches:
        bench(pic, Place((TABLE[0], 0, TABLE[1] + 0.50)))
        bench(pic, Place((TABLE[0], 0, TABLE[1] - 0.50)))
        # The others lean at the wall.
        for i in range(3):
            bench(pic, Place((0.20 + 0.05 * i, 0.67, 0.62 - 0.02 * i), turn(0, 0, 0) @ turn(90) @ turn(0, 0, 90)), legs=False)
    if table:
        x, z = TABLE
        h = 0.72
        s = sheet("cloth", maps.flowers(), (0.5, 0.5))
        tc = pic.thing(Place((x, h - 0.012, z)))
        tc.box((1.34, 0.026, 0.62), "tablecloth", round=0.01)
        tc.box((1.36, 0.20, 0.64), "tablecloth", (0, -0.09, 0), round=0.012, shell=0.003, k=0.01)
        tc.half("tablecloth", (0, -0.17, 0))
        t2 = pic.thing(Place((x, 0, z)))
        for a in (-0.50, 0.50):
            for s in (1, -1):
                t2.limb((a, h - 0.03, s * 0.22), (a * 1.08, 0.012, s * 0.25), 0.014, 0.014, "bench_leg")
        chips(pic, (x - 0.38, h, z + 0.06))
        if crisps:
            bag(pic, Place((x - 0.54, h + 0.005, z - 0.14), turn(24)))
        for i, (a, b) in enumerate(((0.16, 0.19), (0.30, 0.21), (0.50, 0.14), (0.54, -0.10), (-0.56, -0.16))):
            cup = pic.thing(Place((x + a, h, z + b)))
            cup.cone(0.026, 0.036, 0.095, "c_" + BRIGHT[(i * 3) % 8], (0, 0.048, 0), round=0.004)
            cup.cone(0.022, 0.032, 0.09, "c_white", (0, 0.056, 0), op=CUT)
    # Lamps.
    if bulbs > 0:
        pendant(pic, (TABLE[0], 1.86, TABLE[1]), bulbs)
        fairy(pic, (x0 + 0.1, 2.30, 1.50), (x1 - 0.1, 2.30, 1.50), 13, bulbs)
        pic.lamp((0.9, 2.30, 1.0), tuple(3.2 * bulbs * q for q in (1.0, 0.72, 0.42)), 0.20)
        pic.lamp((3.35, 2.05, -0.75), tuple(2.4 * bulbs * q for q in (1.0, 0.80, 0.55)), 0.12)
    if moon:
        pic.lamp((3.6, 3.6, 5.4), (16, 20, 30), 0.12, shaft=0.6)


stuff("tablecloth", CHECK, "#f4efe2", "#d23b3b", rough=0.9, sheen=0.5, scale=0.09, extra=0.05)
stuff("stair_wall", TILES, "#dfe5d2", "#d3dbc4", rough=0.3, f0=0.05, scale=0.16, bump=0.002)
stuff("stair_floor", TILES, "#c9c2ae", "#5d6b66", rough=0.35, scale=0.22, bump=0.002)
stuff("curtain", STRIPES, "#c8433c", "#f0dcae", rough=0.95, sheen=0.9, scale=0.09)
stuff("lampshade", SHADE, "#ffb45a", rough=0.7, glow=1.6, extra=0.55)


def red_sign(pic, name, text, way, at, w, rot=None):
    sheet(name, maps.sign(text, way), (w, w * 300 / 640), rough=0.4)
    pic.thing(Place(at, rot)).box((w, w * 300 / 640, 0.012), name, round=0.003)


def banner(pic, at, w):
    """A bed sheet, painted by Mia; it sags."""
    m = maps.banner()
    h = w * m.height / m.width
    sheet("banner", m, (w, h), rough=0.95)
    n = 9
    for i in range(n):
        x = (i + 0.5) / n - 0.5
        sag = -0.07 * (1 - 4 * x * x)
        tilt = math.degrees(math.atan(0.56 * x * w / (w * w) * w))
        name = f"banner{i}"
        sheet(name, m, (w, h), rough=0.95, shift=(-x * w, 0))
        pic.thing(Place((at[0] + x * w, at[1] + sag, at[2] + 0.012 * math.sin(i * 1.9)), turn(0, 3 * math.sin(i * 1.3), tilt))).box(
            (w / n + 0.006, h, 0.006), name, round=0.002)
    t = pic.thing()
    for s in (1, -1):
        t.limb((at[0] + s * w / 2, at[1] + h / 2 - 0.02, at[2]), (at[0] + s * (w / 2 + 0.14), at[1] + h / 2 + 0.10, at[2] - 0.07), 0.004, 0.004, "cord_w")


stuff("cord_w", a="#efe8d8", rough=0.8)


def pennants(pic, a, b, seed=0):
    """Small flags on a line that hangs through."""
    a, b = np.array(a, float), np.array(b, float)
    n = 15
    line = lambda t: a + (b - a) * t - np.array([0, 0.22 * 4 * t * (1 - t), 0])
    t = pic.thing()
    for i in range(6):
        t.limb(line(i / 6), line((i + 1) / 6), 0.0026, 0.0026, "cord_w")
    yaw = -math.degrees(math.atan2(b[2] - a[2], b[0] - a[0]))
    for g in range(3):
        t = pic.thing()
        for i in range(g, n, 3):
            u = (i + 0.5) / n
            p = line(u)
            slope = math.degrees(math.atan2((line(u + 0.01) - line(u - 0.01))[1], 0.02 * (b[0] - a[0])))
            t.prism(3, 0.078, 0.005, "c_" + BRIGHT[(i * 3 + seed) % 8], p + np.array([0, -0.040, 0]), rot=turn(yaw, 6 * math.sin(i * 2.1), slope))


def balloon(pic, at, color, string=0.5):
    t = pic.thing(Place(at))
    t.egg((0.125, 0.150, 0.125), "balloon_" + color)
    t.cone(0.020, 0.005, 0.022, "balloon_" + color, (0, -0.158, 0), k=0.02)
    pic.thing(Place(at)).wire((0, -0.165, 0), (0.05, -0.3, 0.02), (0.0, -0.165 - string, 0), 0.0016, "cord_w")


def pendant(pic, at, on=1.0):
    x, y, z = at
    t = pic.thing(Place(at))
    t.cone(0.215, 0.075, 0.17, "lampshade", (0, 0.085, 0), shell=0.004)
    pic.thing(Place(at)).limb((0, 0.16, 0), (0, TOP - y, 0), 0.005, 0.005, "black")
    pic.thing(Place(at), casts=False).ball(0.042, "bulb", (0, 0.045, 0))
    pic.lamp((x, y + 0.02, z), tuple(7.5 * on * q for q in (1.0, 0.74, 0.44)), 0.07, aim=(x, 0, z), cone=(58, 78), shaft=0.5)
    pic.lamp((x, y + 0.20, z), tuple(1.6 * on * q for q in (1.0, 0.74, 0.44)), 0.05, aim=(x, 9, z), cone=(50, 80))


def fairy(pic, a, b, n, on=1.0):
    a, b = np.array(a, float), np.array(b, float)
    line = lambda t: a + (b - a) * t - np.array([0, 0.05 * (1 - math.cos(t * math.tau * 4)), 0])
    for g in range(2):
        t = pic.thing(casts=False)
        for i in range(g, n, 2):
            t.ball(0.012, "fairy", line((i + 0.5) / n))
    t = pic.thing()
    for i in range(24):
        t.limb(line(i / 24), line((i + 1) / 24), 0.002, 0.002, "leaf")


def curtain(pic, x, y, z, w, h):
    t = pic.thing(Place((x, y, z)))
    n = 6
    for i in range(n):
        t.limb(((i - (n - 1) / 2) * w / n, h / 2, 0.012 * (i % 2)), ((i - (n - 1) / 2) * w / n * 1.05, -h / 2, 0.016 * ((i + 1) % 2)), 0.032, 0.038, "curtain", k=0.02)


def bag(pic, p):
    sheet("bag", maps.chips(), (0.19, 0.25), rough=0.3)
    t = pic.thing(p)
    t.egg((0.10, 0.145, 0.045), "bag", (0, 0.125, 0))
    t.box((0.19, 0.25, 0.10), "bag", (0, 0.125, 0), op=COMMON, k=0.01)


def tools(pic, at):
    """Everything has a nail of its own."""
    p = Place(at)
    pic.thing(p).box((0.74, 0.60, 0.015), "mint_dark", round=0.004)
    t = pic.thing(p)
    for i in range(6):
        x, l = -0.31 + 0.068 * i, 0.20 - 0.018 * i
        t.limb((x, 0.20, 0.018), (x, 0.20 - l, 0.018), 0.0075, 0.0075, "chrome")
        t.ring(0.016, 0.007, "chrome", (x, 0.215, 0.018), axis=(0, 0, 1))
        t.ring(0.015, 0.006, "chrome", (x, 0.19 - l, 0.018), axis=(0, 0, 1))
    t = pic.thing(p)
    for i, c in enumerate(("c_red", "c_yellow", "c_blue")):
        x = 0.14 + 0.065 * i
        t.limb((x, 0.22, 0.022), (x, 0.13, 0.022), 0.014, 0.012, c)
        t.limb((x, 0.13, 0.022), (x, 0.02, 0.022), 0.004, 0.004, "steel")
    t = pic.thing(p)
    t.limb((-0.22, -0.22, 0.025), (-0.10, -0.10, 0.025), 0.013, 0.011, "oak")
    t.box((0.11, 0.035, 0.035), "iron", (-0.09, -0.09, 0.025), rot=turn(0, 0, -45), round=0.006)
    t.ring(0.085, 0.010, "rubber", (0.19, -0.14, 0.018), axis=(0, 0, 1))


def shelf_r(pic, x0):
    """Books, helmets, and a photograph."""
    for y in (1.12, 1.58):
        box(pic, (x0, y, -0.66), (x0 + 0.26, y + 0.028, 0.42), "oak", round=0.004)
    r = random.Random(9)
    z, i, t = -0.63, 0, None
    while z < 0.02:
        w, h = r.uniform(0.028, 0.055), r.uniform(0.20, 0.30)
        if i % 6 == 0:
            t = pic.thing()
        t.box((0.18, h, w - 0.003), "c_" + r.choice(BRIGHT + ["white", "blue"]), (x0 + 0.12, 1.148 + h / 2, z + w / 2), round=0.004)
        z, i = z + w, i + 1
    for z, c in ((-0.44, "tank"), (-0.08, "enamel"), (0.26, "c_blue")):
        t = pic.thing(Place((x0 + 0.14, 1.735, z), turn(90)))
        t.egg((0.125, 0.130, 0.140), c)
        t.box((0.20, 0.10, 0.2), "rubber", (0, 0.0, 0.14), round=0.03, op=CUT, k=0.01)
        t.half(c, (0, -0.10, 0))
        t.ball(0.115, "rubber", op=CUT)


def kitchen(pic, x1, oven=True):
    """Along the right wall, mint green, from the fifties."""
    z0, z1 = -1.6, 0.75
    c = pic.thing(Place((x1 - 0.30, 0.43, (z0 + z1) / 2)))
    c.box((0.58, 0.86, z1 - z0), "mint", round=0.015)
    box(pic, (x1 - 0.62, 0.86, z0), (x1, 0.90, z1 + 0.02), "worktop", round=0.008)
    for i, z in enumerate((-1.30, 0.10, 0.50)):
        d = pic.thing(Place((x1 - 0.595, 0.46, z)))
        d.box((0.02, 0.70, 0.36), "enamel", round=0.01)
        d.limb((-0.03, 0.22, -0.06), (-0.03, 0.22, 0.06), 0.008, 0.008, "chrome")
    o = Place((x1 - 0.60, 0.45, -0.62), turn(-90))
    d = pic.thing(o)
    d.box((0.60, 0.80, 0.05), "enamel", round=0.02)
    d.box((0.44, 0.34, 0.2), "black", (0, -0.02, 0.05), round=0.02, op=CUT)
    d = pic.thing(o)
    d.limb((-0.20, 0.215, 0.055), (0.20, 0.215, 0.055), 0.010, 0.010, "chrome")
    for i in range(4):
        d.drum(0.022, 0.03, "c_red", (-0.18 + 0.12 * i, 0.32, 0.035), axis=(0, 0, 1), round=0.006)
    if oven:
        pic.thing(o, casts=False).box((0.44, 0.34, 0.004), "oven_glow", (0, -0.02, 0.0))
        pic.lamp(o.at(0, -0.02, 0.12), (0.9, 0.45, 0.14), 0.12, aim=o.at(0, -0.02, 1), cone=(50, 85))
    # A tiled wall, hooks, plates.
    box(pic, (x1 - 0.012, 0.90, z0), (x1, 1.45, z1), "tiles_r")
    box(pic, (x1 - 0.24, 1.55, z0 + 0.1), (x1, 1.58, z1 - 0.2), "oak", round=0.004)
    t = pic.thing()
    for i in range(7):
        t.drum(0.10, 0.012, "china" if i % 2 else "c_teal", (x1 - 0.06, 1.685, -1.35 + 0.085 * i), axis=(1, 0, 0.25), round=0.004)
    for i, c in enumerate(("c_yellow", "c_red", "c_green", "c_blue")):
        t = pic.thing(Place((x1 - 0.12, 1.58, -0.60 + 0.16 * i)))
        t.drum(0.050, 0.13, c, (0, 0.065, 0), round=0.012)
        t.drum(0.052, 0.018, "c_white", (0, 0.135, 0), round=0.006)
    t = pic.thing(Place((x1 - 0.32, 0.90, -0.62)))
    for s in (1, -1):
        t.drum(0.085, 0.012, "iron", (0, 0.006, s * 0.13), round=0.004)
    k = pic.thing(Place((x1 - 0.32, 0.912, -0.49)))
    k.egg((0.085, 0.080, 0.085), "c_red", (0, 0.075, 0))
    k.limb((0.0, 0.08, 0.06), (0.0, 0.14, 0.13), 0.018, 0.010, "c_red", k=0.02)
    k.arc(0.075, 0.008, 80, "black", (0, 0.11, 0), rot=turn(90))


stuff("tiles_r", TILES, "#f2ecd8", "#e8f0ea", rough=0.15, f0=0.05, scale=0.11, bump=0.0015)


# ------------------------------------------------------- the house outside
stuff("bricks", BRICK, "#a4492f", "#b9a58e", rough=0.9, scale=0.30, bump=0.008)
stuff("bricks_far", BRICK, "#4b3a3a", "#5b4f4d", rough=0.9, scale=0.30, bump=0.006)
stuff("stone", STONE, "#b9ad98", "#8d8270", rough=0.85, scale=0.20, bump=0.003, extra=0.7)
stuff("snow", SNOW, "#e9f0fa", rough=0.75, f0=0.04, sheen=0.5, scale=0.9, bump=0.06)
stuff("snow_soft", SNOW, "#eef4fc", rough=0.8, sheen=0.7, scale=0.16, bump=0.010)
stuff("tiles_roof", BRICK, "#6d2f24", "#4a221b", rough=0.8, scale=0.34, bump=0.02)
stuff("door_w", WOOD, "#2f6a52", "#245240", rough=0.4, scale=0.10, bump=0.0006, extra=1)
stuff("lantern", a="#1d2420", rough=0.4, f0=0.05)
stuff("glass_w", a="#ffe2b0", glow=5.0)
stuff("flake", a="#f4f8ff", rough=0.9, glow=0.28)
stuff("carrot", a="#ee7a1e", rough=0.6)
stuff("coal", a="#15151a", rough=0.6)
stuff("bike", a="#e84f9a", rough=0.25, f0=0.05)
stuff("fir", FELT, "#234a33", "#183626", rough=0.95, scale=0.05, bump=0.02)
stuff("bark", HAIR, "#4a3526", "#2e2016", rough=0.95, scale=0.05, bump=0.01)
stuff("lit_far", a="#ffb45a", glow=1.2)

COLORS = {"pink": (1.0, 0.10, 0.42), "red": (1.0, 0.045, 0.04), "orange": (1.0, 0.25, 0.02), "yellow": (1.0, 0.68, 0.05),
          "green": (0.05, 0.75, 0.10), "teal": (0.02, 0.62, 0.66), "indigo": (0.10, 0.12, 1.0), "violet": (0.52, 0.06, 1.0)}
# Name of a window: where it is, and its color. From the top: Tom, Emil and
# Mia; Paula; Broemmel; Ruth; the Yildiz family; Mr Tran; Mrs Schulze; Amara.
FLOOR, BASE = 2.85, 2.02
WINDOWS = {n: ((-1.95 if i % 2 == 0 else 1.95), BASE + FLOOR * (3 - i // 2), c)
           for i, (n, c) in enumerate(zip(("mia", "paula", "broemmel", "ruth", "yildiz", "tran", "schulze", "amara"), COLORS))}
W_W, W_H = 1.36, 1.42
SILL = W_H / 2
ROOM_FLOOR = -SILL - 0.80                   # floor inside, from the middle of a window


def inside(name, x=0.0, z=-0.42, tall=1.68, over=1.06):
    """A place behind a window for somebody that `tall`, so that the head
    ends `over` the sill."""
    wx, wy, _ = WINDOWS[name]
    return (wx + x, wy - SILL + over - tall, z)


def facade(pic, on=None, lamp=0.0, door_open=0.0, near=True):
    """House number eight. `on`: how bright each window is, 0..1."""
    on = on or {}
    half, top = 3.75, BASE + 3 * FLOOR + 1.55
    w = pic.thing(Place((0, top / 2, -0.15)))
    w.box((2 * half, top, 0.30), "bricks")
    for x, y, _ in WINDOWS.values():
        w.box((W_W, W_H, 1.0), "frame", (x, y - top / 2, 0), op=CUT)
    w.box((1.16, 2.50, 1.0), "stone", (0, 0.42 + 1.25 - top / 2, 0), op=CUT)
    # Bands of stone, corners, a base.
    for y in (0.62, BASE + 1.16, BASE + FLOOR + 1.16, BASE + 2 * FLOOR + 1.16):
        box(pic, (-half - 0.05, y - 0.07, -0.1), (half + 0.05, y + 0.07, 0.07), "stone", round=0.02)
    for a, b in ((-half - 0.03, -0.72), (0.72, half + 0.03)):
        box(pic, (a, 0, -0.1), (b, 0.56, 0.06), "stone", round=0.01)
    box(pic, (-half - 0.16, top - 0.02, -0.2), (half + 0.16, top + 0.20, 0.24), "stone", round=0.03)
    # Roof with snow, dormer, chimney.
    r = Place((0, top + 0.16, 0.20), turn(0, 43 - 90))
    pic.thing(r).box((2 * half + 0.3, 2.6, 0.10), "tiles_roof", (0, 1.25, 0), round=0.02)
    s = pic.thing(r)
    s.box((2 * half + 0.34, 2.45, 0.16), "snow_soft", (0, 1.30, 0.10), round=0.07)
    for i, x in enumerate((-2.9, -1.4, 0.2, 1.7, 3.1)):
        s.egg((0.55, 0.22 + 0.05 * (i % 2), 0.10), "snow_soft", (x, 0.06, 0.08), k=0.12)
    c = pic.thing(Place((2.2, top + 1.9, -1.2)))
    c.box((0.62, 1.7, 0.5), "bricks", round=0.01)
    c.box((0.74, 0.12, 0.62), "snow_soft", (0, 0.88, 0), round=0.05)
    for name, (x, y, color) in WINDOWS.items():
        flat(pic, name, x, y, color, on.get(name, 0.0))
    entrance(pic, lamp, door_open)
    street(pic, near)


def flat(pic, name, x, y, color, on):
    """A window and the room behind it."""
    c = COLORS[color]
    window(pic, x, y, -0.16, W_W, W_H, bars=False, sill=False, depth=0.08)
    box(pic, (x - W_W / 2 - 0.10, y - SILL - 0.10, -0.30), (x + W_W / 2 + 0.10, y - SILL, 0.16), "stone", round=0.02)
    box(pic, (x - W_W / 2 - 0.10, y + SILL, -0.05), (x + W_W / 2 + 0.10, y + SILL + 0.15, 0.06), "stone", round=0.02)
    s = pic.thing(Place((x, y - SILL + 0.012, 0.07)))
    s.box((W_W + 0.14, 0.05, 0.16), "snow_soft", round=0.025)
    s.egg((0.24, 0.045, 0.085), "snow_soft", (-0.34, 0.015, 0), k=0.04)
    s.egg((0.20, 0.050, 0.085), "snow_soft", (0.38, 0.012, 0), k=0.04)
    t = pic.thing(Place((x, y + SILL + 0.155, 0.01)))
    t.box((W_W + 0.16, 0.045, 0.12), "snow_soft", round=0.02)
    # The room: a wall in its color that shines by itself a little.
    k = f"room_{color}_{round(on * 24)}"
    if k not in STUFF.names:
        stuff(k, a=tuple(0.05 + 0.70 * q for q in c), rough=0.9, glow=0.34 * on)
    floor = y + ROOM_FLOOR
    box(pic, (x - 1.5, floor, -2.0), (x + 1.5, y + 1.15, -1.9), k)
    for s in (1, -1):
        box(pic, (x + s * 1.40, floor, -2.0), (x + s * 1.5, y + 1.15, -0.30), k)
    box(pic, (x - 1.5, floor - 0.1, -2.0), (x + 1.5, floor, -0.30), "boards_r")
    box(pic, (x - 1.5, y + 1.05, -2.0), (x + 1.5, y + 1.15, -0.30), "ceiling")
    if on > 0.004:
        warm = tuple(0.28 * a + 0.72 * b for a, b in zip((1.0, 0.62, 0.34), c))
        pic.lamp((x + 0.25, y + 0.80, -0.95), tuple(8.5 * on * q for q in warm), 0.10, shaft=1.0)
        # Something for the faces.
        face = tuple(0.55 * a + 0.45 * b for a, b in zip((1.0, 0.72, 0.48), c))
        pic.lamp((x - 0.50, y + 0.45, 0.10), tuple(1.3 * on * q for q in face), 0.12)


def entrance(pic, lamp, door_open=0.0, bulb=True):
    for i in range(3):
        box(pic, (-0.95 + 0.0 * i, 0, 0.0), (0.95, 0.14 * (i + 1), 1.05 - 0.32 * i), "stone", round=0.015)
    s = pic.thing(Place((0, 0.145, 0.95)))
    s.box((1.5, 0.03, 0.18), "snow_soft", (0.1, 0, 0), round=0.014)
    f = 0.42
    t = pic.thing(Place((0, f, -0.02)))
    for q in (1, -1):
        t.box((0.15, 2.62, 0.22), "stone", (q * 0.655, 1.31, 0), round=0.02)
    t.box((1.62, 0.20, 0.30), "stone", (0, 2.62, 0.03), round=0.03)
    d = Place((-0.58, f, -0.16), turn(door_open))
    t = pic.thing(d)
    t.box((1.16, 2.50, 0.06), "door_w", (0.58, 1.25, 0), round=0.006)
    for y, h in ((0.55, 0.62), (1.62, 1.05)):
        for x in (0.31, 0.85):
            t.box((0.40, h, 0.03), "door_w", (x, y, 0.035), round=0.012, op=CUT, k=0.01)
    t = pic.thing(d)
    t.ball(0.036, "brass", (1.04, 1.06, 0.085))
    t.box((0.26, 0.045, 0.02), "brass", (0.58, 1.02, 0.035), round=0.006)
    # Lamp above the door, number, bells.
    l = Place((0, f + 2.95, 0.0))
    t = pic.thing(l)
    t.wire((0, 0.02, 0.05), (0, 0.24, 0.22), (0, 0.06, 0.36), 0.016, "lantern")
    t.drum(0.05, 0.03, "lantern", (0, 0.02, 0.05), axis=(0, 0, 1), round=0.006)
    t = pic.thing(l)
    t.cone(0.20, 0.035, 0.11, "lantern", (0, 0.045, 0.36), shell=0.005)
    k = f"porch_{round(lamp * 20)}"
    if k not in STUFF.names:
        stuff(k, a="#ffdca8", rough=0.2, glow=0.02 + 15 * lamp)
    if bulb:
        pic.thing(l, casts=False).egg((0.050, 0.062, 0.050), k, (0, -0.035, 0.36))
    if lamp > 0.01:
        pic.lamp(l.at(0, -0.05, 0.36), tuple(13 * lamp * q for q in (1.0, 0.72, 0.42)), 0.05, aim=l.at(0, -3, 0.62), cone=(66, 84), shaft=1.0)
    picture(pic, "number8", maps.number(), (1.02, f + 2.10, 0.035), 0.30)
    picture(pic, "bells", maps.bells(), (1.02, f + 1.22, 0.035), 0.24)


def street(pic, near=True):
    """Snow on everything."""
    g = pic.thing(Place((0, -0.5, 6.0)))
    g.box((60, 1.0, 20), "snow")
    for i, (x, z, a, b) in enumerate(((-3.1, 1.3, 1.2, 0.30), (3.0, 0.9, 1.3, 0.24), (-5.5, 2.6, 1.6, 0.26), (5.6, 2.4, 1.5, 0.30), (0.5, 7.5, 3.5, 0.22))):
        g.egg((a, b, a * 0.7), "snow", (x, 0.49, z - 6.0), k=0.25)
    for s, h in ((-1, 9.6), (1, 11.0)):
        x = s * 7.85
        box(pic, (x - 4.0, 0, -0.9), (x + 4.0, h, -0.5), "bricks_far")
        box(pic, (x - 4.1, h, -1.0), (x + 4.1, h + 0.22, -0.3), "snow_soft", round=0.08)
    t = pic.thing(casts=False)
    for i, (x, y) in enumerate(((-6.2, 6.9), (-9.1, 4.2), (6.3, 9.0), (8.8, 6.2), (-5.9, 4.1))):
        t.box((0.8, 1.0, 0.04), "lit_far" if i in (1, 3) else "night", (x, y, -0.49))
    # Street lamp.
    l = Place((-4.75, 0, 2.7))
    t = pic.thing(l)
    t.cone(0.11, 0.055, 0.5, "lantern", (0, 0.25, 0))
    t.limb((0, 0.3, 0), (0, 3.9, 0), 0.050, 0.036, "lantern")
    t.wire((0, 3.85, 0), (0, 4.45, 0.0), (0.42, 4.28, 0.12), 0.032, "lantern")
    t = pic.thing(l)
    t.cone(0.20, 0.07, 0.14, "lantern", (0.44, 4.24, 0.12), shell=0.006)
    t.egg((0.19, 0.06, 0.19), "snow_soft", (0.44, 4.33, 0.12))
    pic.thing(l, casts=False).egg((0.085, 0.07, 0.085), "glass_w", (0.44, 4.17, 0.12))
    pic.lamp(l.at(0.44, 4.12, 0.12), (62, 48, 33), 0.06, aim=l.at(0.6, 0, 0.3), cone=(56, 84), shaft=1.0)
    if near:
        snowman(pic, Place((-2.55, 0.10, 1.95), turn(18)))
        cargo_bike(pic, Place((3.0, 0.14, 1.25), turn(-8)))
        fir(pic, (5.3, 0.1, 1.2))


def snowman(pic, p):
    """Built by Mia. It looks like somebody."""
    t = pic.thing(p)
    t.ball(0.42, "snow_soft", (0, 0.34, 0))
    t.ball(0.31, "snow_soft", (0, 0.90, 0), k=0.06)
    t.ball(0.235, "snow_soft", (0, 1.32, 0), k=0.05)
    t = pic.thing(p)
    for s in (1, -1):
        t.ball(0.026, "coal", (s * 0.085, 1.375, 0.208))
        t.ring(0.060, 0.007, "coal", (s * 0.085, 1.375, 0.214), axis=(s * 0.25, 0.15, 1))
        t.limb((s * 0.02, 1.245, 0.232), (s * 0.115, 1.225, 0.205), 0.024, 0.010, "bark")
    for y in (0.78, 0.92, 1.05):
        t.ball(0.027, "coal", (0, y, 0.30 - abs(y - 0.9) * 0.25))
    pic.thing(p).cone(0.032, 0.006, 0.20, "carrot", (0, 1.315, 0.31), axis=(0, -0.05, 1), round=0.005)
    t = pic.thing(p)
    t.cone(0.215, 0.02, 0.30, "foil", (0, 1.64, -0.01), rot=turn(0, -6, 7), round=0.008)
    t = pic.thing(p)
    for s in (1, -1):
        t.limb((s * 0.28, 0.95, 0), (s * 0.62, 1.20, 0.10), 0.014, 0.009, "bark")
        t.limb((s * 0.50, 1.11, 0.07), (s * 0.60, 1.05, 0.14), 0.009, 0.005, "bark")


def cargo_bike(pic, p):
    """What is it carrying? Groceries, and a child."""
    for x, r in ((-0.95, 0.24), (0.62, 0.31)):
        t = pic.thing(p)
        t.ring(r, 0.024, "rubber", (x, r + 0.02, 0), axis=(0, 0, 1))
        for i in range(6):
            a = math.pi * i / 6
            t.limb((x - r * math.cos(a), r + 0.02 - r * math.sin(a), 0), (x + r * math.cos(a), r + 0.02 + r * math.sin(a), 0), 0.003, 0.003, "chrome")
    t = pic.thing(p)
    for a, b in (((-0.95, 0.26, 0), (-0.72, 0.62, 0)), ((-0.72, 0.30, 0), (0.18, 0.28, 0)), ((0.18, 0.28, 0), (0.62, 0.33, 0)), ((0.18, 0.28, 0), (0.10, 0.86, 0)),
                 ((0.10, 0.80, 0), (0.62, 0.33, 0)), ((-0.12, 0.42, 0), (0.12, 0.76, 0)), ((-0.15, 0.30, 0), (-0.22, 1.02, 0))):
        t.limb(a, b, 0.020, 0.020, "bike")
    t = pic.thing(p)
    t.box((0.74, 0.36, 0.50), "oak", (-0.52, 0.50, 0), round=0.02)
    t.box((0.69, 0.40, 0.45), "oak", (-0.52, 0.55, 0), op=CUT)
    t = pic.thing(p)
    t.egg((0.34, 0.10, 0.22), "snow_soft", (-0.52, 0.60, 0))
    t = pic.thing(p)
    t.limb((-0.22, 1.02, -0.26), (-0.22, 1.02, 0.26), 0.014, 0.014, "rubber")
    t.egg((0.13, 0.035, 0.075), "rubber", (0.09, 0.90, 0))
    t.egg((0.12, 0.030, 0.07), "snow_soft", (0.09, 0.935, 0))


def fir(pic, at):
    t = pic.thing(Place(at))
    t.cone(0.10, 0.07, 0.5, "bark", (0, 0.25, 0))
    for i in range(4):
        r, y = 0.95 - 0.20 * i, 0.75 + 0.62 * i
        t = pic.thing(Place(at))
        t.cone(r, 0.05, 0.85, "fir", (0, y, 0), round=0.03)
        t = pic.thing(Place(at))
        t.cone(r * 0.88, 0.04, 0.80, "snow_soft", (0.02, y + 0.10, 0.02), round=0.03)
        t.cone(r * 1.1, 0.04, 0.80, "snow_soft", (0, y - 0.10, 0), op=CUT, k=0.05)


def snowfall(pic, t, box_, n=420, size=(0.010, 0.020), speed=0.75, seed=3):
    """Flakes in a box; each falls through it again and again."""
    (x0, y0, z0), (x1, y1, z1) = box_
    r = random.Random(seed)
    for _ in range(n):
        x, y, z, v, s, p, q = (r.random() for _ in range(7))
        h = y1 - y0
        fall = (y * h - t * speed * (0.75 + 0.5 * v)) % h
        sway = 0.10 * math.sin(t * (0.7 + q) + p * 6.3)
        f = pic.thing(Place((x0 + (x1 - x0) * x + sway, y0 + fall, z0 + (z1 - z0) * z + 0.6 * sway)), casts=False)
        f.ball(mix(size[0], size[1], s * s), "flake")
        pic.flakes.append(f)


# ---------------------------------------------------------- the stairwell
stuff("oil", a="#7f9a7a", rough=0.28, f0=0.05, clay=0.0005)
stuff("lime", a="#dcd8c6", rough=0.95, clay=0.0010)
stuff("terrazzo", STONE, "#b7b0a0", "#4f4a44", rough=0.25, f0=0.05, scale=0.05, extra=1.2)


def stairs(pic, light=1.0, doors=(0.0, 0.0), signs=True):
    """The landing of the second floor, seen from Mr Broemmel's door. His
    door is at the origin in the plane z = 0; the stairs are opposite."""
    box(pic, (-2.6, -0.12, -0.05), (2.6, 0, 1.75), "terrazzo")
    for y0, y1, m in ((0, 1.30, "oil"), (1.34, 2.7, "lime")):
        for x in (-2.7, 2.6):
            box(pic, (x, y0, -0.05), (x + 0.1, y1, 4.2), m)
        box(pic, (-2.6, y0 - 1.6, 4.1), (2.6, y1, 4.2), m)
    for x in (-2.605, 2.595):
        box(pic, (x, 1.30, -0.05), (x + 0.01, 1.34, 4.1), "black")
    box(pic, (-2.7, 2.6, -0.1), (2.7, 2.7, 4.2), "lime")
    # Down on the left, up on the right.
    for i in range(9):
        box(pic, (-2.3, -0.17 * (i + 1) - 0.14, 1.75 + 0.27 * i), (-0.35, -0.17 * (i + 1), 1.75 + 0.27 * (i + 1) + 0.03), "terrazzo", round=0.01)
        box(pic, (0.35, 0.17 * i, 1.75 + 0.27 * i), (2.3, 0.17 * (i + 1), 1.75 + 0.27 * (i + 1) + 0.03), "terrazzo", round=0.01)
    for s, d in ((-1, -1), (1, 1)):
        t = pic.thing()
        for i in range(8):
            y = d * 0.17 * (i + (1 if d > 0 else 0))
            t.limb((s * 0.40, y, 1.88 + 0.27 * i), (s * 0.40, y + 0.88, 1.88 + 0.27 * i), 0.010, 0.010, "lantern")
        t = pic.thing()
        t.limb((s * 0.40, 0.90 + (0.17 if d > 0 else 0), 1.80), (s * 0.40, 0.90 + d * 0.17 * 8.3, 1.80 + 0.27 * 8.3), 0.030, 0.030, "dark_oak")
    t = pic.thing()
    t.limb((-0.40, 0.92, 1.74), (0.40, 0.92, 1.74), 0.030, 0.030, "dark_oak")
    for i in range(5):
        t.limb((-0.30 + 0.15 * i, 0, 1.74), (-0.30 + 0.15 * i, 0.92, 1.74), 0.010, 0.010, "lantern")
    if signs:
        red_sign(pic, "sign_up", "PARTY", ">", (1.15, 1.72, 4.09), 0.46, turn(180))
    pic.thing(casts=False).egg((0.17, 0.07, 0.17), "glass_w", (0, 2.58, 1.1))
    pic.lamp((0, 2.42, 1.1), tuple(9.0 * light * q for q in (1.0, 0.86, 0.62)), 0.10)


# ------------------------------------------------------------- another year
stuff("old_paper", a="#d9cbaa", rough=0.9)


def old_window(pic, light=1.0):
    """A window in 1938, seen from the street. Its middle is at the origin."""
    w = pic.thing(Place((0, 0, -0.15)))
    w.box((8, 7, 0.30), "bricks_far")
    w.box((1.10, 1.50, 1.0), "frame", op=CUT)
    window(pic, 0, 0, -0.14, 1.10, 1.50, depth=0.08, sill=False)
    box(pic, (-0.72, -0.86, -0.25), (0.72, -0.75, 0.14), "stone", round=0.02)
    box(pic, (-0.68, 0.75, -0.05), (0.68, 0.92, 0.06), "stone", round=0.02)
    for s in (1, -1):
        curtain(pic, s * 0.42, 0.0, -0.26, 0.20, 1.50)
    box(pic, (-1.3, -2.0, -2.2), (1.3, 1.6, -2.1), "paper_b")
    for s in (1, -1):
        box(pic, (s * 1.2, -2.0, -2.2), (s * 1.3, 1.6, -0.3), "paper_b")
    box(pic, (-1.3, 1.5, -2.2), (1.3, 1.6, -0.3), "ceiling")
    if light > 0.01:
        pic.lamp((0.5, 1.0, -1.1), (16.0 * light,) * 3, 0.10, shaft=1.0)
        pic.lamp((-0.3, 0.3, 0.0), (1.2 * light,) * 3, 0.10)
    pic.lamp((-2.5, 2.5, 4.0), (26.0,) * 3, 0.1)


def old_door(pic, open=0.0):
    """Somebody else's door, in the same year."""
    w = pic.thing(Place((0, 1.5, -0.05)))
    w.box((7, 3.4, 0.10), "oil")
    w.box((0.96, 4.2, 1.0), "oil", (0, -1.5, 0), op=CUT)
    box(pic, (-3.5, -0.1, -0.1), (3.5, 0, 4), "terrazzo")
    box(pic, (-3.5, -0.1, -3), (3.5, 0, -0.1), "boards_b")
    door(pic, 0, -0.02, w=0.90, mat="dark_oak_y", open=open, hinge=1, spy=False, face=-1)
    for a, b in (((-1.4, 0, -2.1), (1.4, 2.7, -2.0)), ((-1.5, 0, -2.1), (-1.4, 2.7, -0.1)), ((1.4, 0, -2.1), (1.5, 2.7, -0.1)), ((-1.5, 2.6, -2.1), (1.5, 2.7, -0.1))):
        box(pic, a, b, "paper_r")
    if open > 1:
        pic.lamp((0.1, 1.9, -1.1), (16, 9.2, 4.6), 0.10, shaft=1.0)
