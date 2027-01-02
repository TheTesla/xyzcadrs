"""What is on the wall in this lecture: a sign of exactly sixty bulbs, and the
blackboards. Curves come from `circuits`. Every line of chalk is a thin rod, so
it can glow, and it can move when somebody changes a capacitor."""

import functools
import math

import numpy as np
from PIL import Image, ImageDraw

import circuits
import score
import song
import hall as H
from hall import BLUE, BOARD, CHALK, NEON, RED, WHITE, YELLOW, formula, px, rod, sheet
from kit import *
from score import COLORS, word

MINT, LILAC = (140, 255, 190), (222, 180, 255)
HEX = {k: "#%02x%02x%02x" % c for k, c in COLORS.items()}
for _k, _c in HEX.items():
    stuff(f"bulb_{_k}", a=_c, glow=4.2)
    stuff(f"bulb_{_k}_hot", a=_c, glow=8.5)
    stuff(f"line_{_k}", a=_c, glow=4.5)
stuff("bulb_off", a="#3a3026", rough=0.15, f0=0.06)
stuff("gilt", a="#c79a3a", rough=0.28, metal=1.0)
stuff("sign_back", a="#15161b", rough=0.55)
stuff("chalk_g", a="#7df0b0", rough=0.95, glow=0.35)
stuff("chalk_v", a="#d9a6ff", rough=0.95, glow=0.35)
stuff("alarm", a="#ff2a18", glow=7.0)


# ------------------------------------------------------ the sign: 60 bulbs
def _along(path, n, closed=False):
    """`n` places at equal distances along a broken line."""
    p = np.asarray(path, float)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    q = np.linspace(0, s[-1], n + closed)[:n]
    return np.stack([np.interp(q, s, p[:, k]) for k in (0, 1)], 1)


def _bulbs():
    """Thirty for the six and thirty for the zero, one meter wide, 1.6 high."""
    a = np.radians(np.linspace(0, 360, 181))
    zero = np.stack([0.5 + 0.5 * np.sin(a), 0.8 + 0.8 * np.cos(a)], 1)
    q = np.linspace(0, 1, 40)[:, None]
    p = [np.array(v) for v in ((0.90, 1.56), (0.30, 1.45), (0.0, 1.0), (0.0, 0.5))]
    stem = (1 - q) ** 3 * p[0] + 3 * q * (1 - q) ** 2 * p[1] + 3 * q * q * (1 - q) * p[2] + q ** 3 * p[3]
    bowl = np.stack([0.5 - 0.5 * np.cos(a), 0.5 - 0.5 * np.sin(a)], 1)[:-8]
    return np.r_[_along(np.r_[stem, bowl[1:]], 30), _along(zero, 30, True) + (1.32, 0)]


BULBS = _bulbs()
assert len(BULBS) == 60
SIGN = Place((0.0, 3.20, 0.15))
UNITS = dict(ask="?", mv="mV/Dekade", db="dB", deg="Grad", all="mV dB °", min="Minuten", tasks="Aufgaben")
SCREEN = (1.16, 0.58)


@functools.lru_cache(None)
def _unit(k):
    """The right half of the sign is a screen."""
    w, h = round(800 * SCREEN[0]), round(800 * SCREEN[1])
    im = Image.new("RGB", (w, h), (9, 9, 12))
    if k is None:
        return im
    d, size = ImageDraw.Draw(im), dict(mv=172, tasks=190, min=210, deg=270, all=220).get(k, 330)
    if k == "all":
        for x, q in ((0.21, "mv"), (0.56, "db"), (0.85, "deg")):
            formula(d, x * w, h / 2 + size * 0.34, UNITS[k].split()[("mv", "db", "deg").index(q)], size, COLORS[q], "Fredoka", "m")
    else:
        formula(d, w / 2, h / 2 + size * 0.34, UNITS[k], size, COLORS["mv" if k in ("min", "tasks", "ask") else k], "Fredoka", "m")
    return im


def sign(pic, t, tone=1.0, p=SIGN):
    """The number of this lecture, and what it is today. In "steps" it has as
    many bulbs on as there is current left."""
    k, n = score.which(t), score.bulbs(t)
    b = pic.thing(p, tone=tone)
    b.box((2.46, 0.76, 0.10), "sign_back", (0, 0, -0.03), round=0.03)
    b = pic.thing(p, tone=tone)
    for s in (1, -1):
        b.limb((-1.22, s * 0.37, 0.02), (1.22, s * 0.37, 0.02), 0.012, 0.012, "gilt")
        b.limb((s * 1.22, -0.37, 0.02), (s * 1.22, 0.37, 0.02), 0.012, 0.012, "gilt")
    on = {c: pic.thing(p, tone=tone) for c in ("mv", "db", "deg")}
    off = pic.thing(p, tone=tone)
    run = score.beat(t) * 6                             # light runs along the numbers
    for i, (x, y) in enumerate(BULBS):
        at = (-1.12 + 0.345 * x, -0.276 + 0.345 * y, 0.035)
        if i < n:
            c = ("mv", "db", "deg")[i % 3] if k == "all" else k if k in on else "mv"
            hot = (i - run) % 15 < 4 and n == 60
            on[c].ball(0.0195, f"bulb_{c}" + "_hot" * hot, at)
        else:
            off.ball(0.0185, "bulb_off", at)
    b = pic.thing(p, tone=tone)
    b.box((*SCREEN, 0.05), "gilt", (0.60, 0, 0.020), round=0.01)
    b.box((SCREEN[0] - 0.024, SCREEN[1] - 0.024, 0.06), "gilt", (0.60, 0, 0.052), op=CUT, round=0.006)
    pic.thing(p, tone=tone).box((SCREEN[0] - 0.02, SCREEN[1] - 0.02, 0.01), sheet(f"unit_{k}", _unit(k), SCREEN, glow=3.0, rough=0.55), (0.60, 0, 0.024))
    if n:
        c = np.mean([rgb(HEX[q]) for q in (on if k == "all" else [k if k in on else "mv"])], 0)
        pic.lamp(tuple(p.at(-0.4, -0.1, 0.55)), tuple(2.6 * n / 60 * c), 0.3)


# ---------------------------------------------------------- what is written
# 1. The device: current over gate voltage, seven decades high.
GX, GY, VOLT, DEC, LOW = 0.66, -0.58, 2.42, 0.150, -12


def at_gate(u, i):
    """Where a voltage and a current are in the diagram."""
    return GX + u * VOLT, GY + (math.log10(i) - LOW) * DEC


# 3. The system: gain and phase over six decades of frequency.
FX, FW, DB0, DBS, PH0, PHS = 0.16, 0.305, 0.04, 0.0075, -0.185, 0.00163


def at_db(f, x):
    return FX + (math.log10(f) - 3) * FW, DB0 + x * DBS


def at_phase(f, x):
    return FX + (math.log10(f) - 3) * FW, PH0 + x * PHS


@functools.lru_cache(None)
def written(kind):
    def text(d, x, y, s, size, fill=WHITE, **o):
        formula(d, *px(x, y), s, size, fill, **o)

    def under(d, a, b, y, fill=YELLOW):
        for k in range(3):
            d.line([px(a + 0.01 * k, y - 0.006 * k), px(b - 0.02 * k, y + 0.005 * k)], fill=fill, width=5)

    def intro(d):
        text(d, -0.62, 0.42, "Mikroelektronik II", 150, name="CabinSketch", anchor="m")
        text(d, -0.62, 0.17, "Analoge integrierte Schaltungen", 78, YELLOW, anchor="m")
        for k, s in enumerate(("1. Schwache Inversion", "2. Differenzpaar und Stromspiegel", "3. Zweistufiger Verstärker", "4. Stabilität und Kompensation")):
            text(d, -1.75, -0.10 - 0.135 * k, s, 54)
        text(d, 2.12, -0.68, "Prof. Dr.-Ing. E. Mitter", 40, anchor="r")

    def weak(d):
        text(d, -1.28, 0.55, "Schwache Inversion", 72, YELLOW, anchor="m")
        text(d, -2.06, 0.25, "I_{D} = I_{0} · e^{qU/nkT}", 88)
        text(d, -2.06, 0.06, "U = U_{GS} − U_{th} < 0", 62, BLUE)
        text(d, -2.06, -0.20, "S = n · kT/q · ln 10", 82)
        text(d, -2.06, -0.38, "n = 1 + C_{D}/C_{ox} ≥ 1", 62, BLUE)
        text(d, -1.28, -0.66, "S ≥ 60 mV/Dekade", 90, YELLOW, anchor="m")
        under(d, -2.0, -0.56, -0.705)
        for e, s in ((-12, "1 pA"), (-9, "1 nA"), (-6, "1 µA")):
            text(d, GX - 0.035, GY + (e - LOW) * DEC - 0.03, s, 42, anchor="r")
        text(d, GX - 0.05, GY + 7 * DEC - 0.01, "I_{D}", 60, anchor="r")
        text(d, GX + 1.50, GY - 0.11, "U_{GS}", 54, anchor="r")
        text(d, GX + circuits.UTH * VOLT, GY - 0.11, "U_{th}", 48, BLUE, anchor="m")
        a, b = at_gate(0.17, 1), at_gate(0.23, 1)
        text(d, (a[0] + b[0]) / 2 + 0.05, GY + 0.055, "60 mV", 46, YELLOW, anchor="m")
        text(d, b[0] + 0.03, GY + 0.22, "× 10", 46, YELLOW)

    def amp(d):
        text(d, -0.98, 0.60, "Zweistufiger Verstärker", 56, YELLOW, anchor="m")
        for x, y, s, size, c in ((-1.16, 0.34, "I_{0}", 54, WHITE), (-1.71, 0.16, "M1", 44, BLUE), (-0.90, 0.16, "M2", 44, BLUE), (-1.74, -0.31, "M3", 44, BLUE), (-0.87, -0.42, "M4", 44, BLUE),
                                 (0.01, -0.31, "M6", 44, BLUE), (-1.98, 0.075, "−", 70, WHITE), (-0.63, 0.075, "+", 70, WHITE), (0.29, 0.085, "aus", 54, WHITE), (0.04, 0.31, "I_{7}", 54, WHITE)):
            text(d, x, y, s, size, c)
        text(d, 0.66, 0.44, "1. Stufe", 52, BLUE)
        text(d, 0.66, 0.25, "A_{1} = g_{m1} · (r_{o2} ∥ r_{o4}) = 30 dB", 60)
        text(d, 0.66, 0.02, "2. Stufe", 52, BLUE)
        text(d, 0.66, -0.17, "A_{2} = g_{m6} · (r_{o6} ∥ r_{o7}) = 30 dB", 60)
        text(d, 1.40, -0.53, "A = 60 dB = 1000", 104, MINT, anchor="m")
        under(d, 0.68, 2.10, -0.60, MINT)

    def bode(d):
        text(d, -1.16, 0.53, "Stabilität", 84, YELLOW, anchor="m")
        text(d, -2.08, 0.24, "Es pfeift bei |A| = 1 und φ = −180°", 58)
        text(d, -2.08, 0.00, "C_{M} = (1 + A_{2}) · C_{C}", 74, BLUE)
        text(d, -2.08, -0.22, "f_{T} = g_{m1} / (2π · C_{C})", 74, BLUE)
        text(d, -1.16, -0.56, "φ_{R} = 180° − |φ(f_{T})| = 60°", 84, LILAC, anchor="m")
        under(d, -2.04, -0.28, -0.63, LILAC)
        text(d, FX - 0.03, at_db(1e3, 60)[1] - 0.03, "60 dB", 42, anchor="r")
        text(d, FX - 0.03, at_db(1e3, 0)[1] - 0.03, "0 dB", 42, anchor="r")
        text(d, FX - 0.03, at_phase(1e3, 0)[1] - 0.03, "0°", 42, anchor="r")
        text(d, FX - 0.03, at_phase(1e3, -180)[1] - 0.03, "−180°", 42, RED, anchor="r")
        text(d, FX + 0.06, at_db(1e3, 60)[1] + 0.05, "|A|", 52)
        for f, s in ((1e3, "1 kHz"), (1e6, "1 MHz"), (1e9, "1 GHz")):
            x = at_db(f, 0)[0]
            text(d, min(max(x, FX + 0.10), 2.08), -0.705, s, 40, anchor="m")

    def three(d, exam=False):
        for x, a, b, c in ((-1.47, "60 mV", "kT/q · ln 10", (255, 205, 96)), (0.0, "60 dB", "30 dB + 30 dB", MINT), (1.47, "60°", "180° − 120°", LILAC)):
            text(d, x, 0.20, a, 210, c, name="CabinSketch", anchor="m")
            text(d, x, -0.05, b, 78, anchor="m")
        for x, s in ((-1.47, "am Gate"), (0.0, "aus zwei Stufen"), (1.47, "bei 0 dB")):
            text(d, x, -0.22, s, 60, BLUE, anchor="m")
        if exam:
            text(d, 0, -0.57, "Klausur: 60 Minuten, 60 Aufgaben", 116, YELLOW, anchor="m")
            under(d, -1.45, 1.45, -0.645)

    return H._written(dict(intro=intro, weak=weak, amp=amp, bode=bode, three=three, exam=lambda d: three(d, True))[kind], dict(intro=3, weak=5, amp=8, bode=11, three=14, exam=14)[kind])


def kind(name):
    """What `hall.walls` takes for a board."""
    return f"60_{name}", written(name)


# ------------------------------------------------------- the lines of chalk
def dashes(t, p, q, mat, n, r=0.0055):
    p, q = vec(*p), vec(*q)
    for k in range(n):
        rod(t, p + (q - p) * (k + 0.15) / n, p + (q - p) * (k + 0.70) / n, mat, r)


def arrow(t, p, q, mat, r=0.0075):
    d = unit(vec(*q) - vec(*p))
    rod(t, p, tuple(vec(*q) - d * 0.03), mat, r)
    t.cone(0.020, 0.002, 0.055, mat, (*(vec(*q) - d * 0.01), 0.004), rot=along((*d, 0)))


def lines(pic, kind, ink=CHALK, tone=1.0):
    """What never moves."""
    w, yellow, blue, red = ink["white"], ink["yellow"], ink["blue"], ink["red"]
    t = pic.thing(Place(BOARD), tone=tone)
    if kind == "weak":
        arrow(t, (GX, GY), (GX + 1.53, GY), w)
        arrow(t, (GX, GY), (GX, GY + 7 * DEC + 0.10), w)
        for k in range(1, 10):                          # every 60 millivolts
            rod(t, (GX + k * 0.06 * VOLT, GY - 0.014), (GX + k * 0.06 * VOLT, GY + 0.014), w, 0.005)
        for k in range(1, 8):                           # every factor of ten
            rod(t, (GX - 0.014, GY + k * DEC), (GX + 0.014, GY + k * DEC), w, 0.005)
        p = [at_gate(u, circuits.drain(u)) for u in (0.07, 0.34, 0.37, 0.40, 0.43, 0.46, 0.49, 0.52, 0.555)]
        for a, b in zip(p, p[1:]):
            rod(t, a, b, blue, 0.009)
        x = GX + circuits.UTH * VOLT
        dashes(t, (x, GY), (x, GY + 7 * DEC), blue, 14, 0.004)
        a, b = at_gate(0.17, circuits.drain(0.17)), at_gate(0.23, circuits.drain(0.23))
        rod(t, a, (b[0], a[1]), yellow, 0.007)
        rod(t, (b[0], a[1]), b, yellow, 0.007)
    elif kind == "amp":
        circuit(t, ink)
    elif kind == "bode":
        for y0, y1 in ((at_db(1e3, -18)[1], at_db(1e3, 66)[1]), (at_phase(1e3, -262)[1], at_phase(1e3, 8)[1])):
            rod(t, (FX, y0), (FX, y1), w)
        arrow(t, (FX, at_db(1e3, 0)[1]), (FX + 6.25 * FW, at_db(1e3, 0)[1]), w, 0.006)
        dashes(t, at_phase(1e3, -180), (FX + 6.1 * FW, at_phase(1e3, -180)[1]), red, 26, 0.005)
        for k in range(1, 7):
            x = FX + k * FW
            for y in (at_db(1e3, 0)[1], at_phase(1e3, -262)[1]):
                rod(t, (x, y - 0.012), (x, y + 0.012), w, 0.004)
        rod(t, (FX, at_phase(1e3, -262)[1]), (FX + 6.1 * FW, at_phase(1e3, -262)[1]), w, 0.005)


# The circuit: two p-channel twins with the current from above, a mirror of
# n-channel transistors below them, and the second stage.
TAIL, LEFT, RIGHT, GROUND, SUPPLY = (-1.25, 0.24), -1.50, -1.00, -0.52, 0.50
STAGE2, NODE, OUT, FIRST_OUT = -0.14, -0.50, 0.10, -0.13
DRAIN2 = STAGE2 + 0.09


def fet(t, x, y, side, p, ink):
    """A transistor with its channel at x; `side` is where the gate is, and
    source and drain are on the other one, 9 cm away."""
    w, g = ink["white"], x + side * 0.048
    rod(t, (x, y - 0.075), (x, y + 0.075), w, 0.013)
    rod(t, (g, y - 0.060), (g, y + 0.060), w, 0.009)
    a = y + 0.060 * (1 if p else -1)                    # where the source is, there is the arrow
    t.cone(0.020, 0.002, 0.045, w, (x - side * 0.045, a, 0.004), rot=along((side if p else -side, 0, 0)))
    for b in (y - 0.060, y + 0.060):
        rod(t, (x, b), (x - side * 0.09, b), w, 0.006)


def source(t, x, y, ink):
    t.ring(0.055, 0.007, ink["white"], (x, y, 0.003), axis=(0, 0, 1))
    rod(t, (x - 0.055, y), (x + 0.055, y), ink["white"])


def circuit(t, ink):
    w = ink["white"]
    x0, l, r = TAIL[0], LEFT + 0.09, RIGHT - 0.09       # the current from above, and both drains
    rod(t, (-1.72, SUPPLY), (0.14, SUPPLY), ink["red"], 0.010)
    rod(t, (-1.72, GROUND), (0.30, GROUND), w, 0.010)
    source(t, x0, 0.37, ink), source(t, DRAIN2, 0.33, ink)
    # The twins have their gates outside; the gates of the mirror meet inside
    # and hang on the left drain.
    for x, s in ((LEFT, -1), (RIGHT, 1)):
        fet(t, x, 0.10, s, True, ink), fet(t, x, -0.28, -s, False, ink)
        t.ring(0.020, 0.006, w, (x + s * 0.32, 0.10, 0.003), axis=(0, 0, 1))
        rod(t, (x + s * 0.048, 0.10), (x + s * 0.30, 0.10), w)
    fet(t, STAGE2, -0.28, -1, False, ink)
    t.ring(0.020, 0.006, w, (0.24, OUT, 0.003), axis=(0, 0, 1))
    ways = [[(x0, SUPPLY), (x0, 0.425)], [(x0, 0.315), TAIL], [(l, 0.16), (l, TAIL[1]), (r, TAIL[1]), (r, 0.16)],
            [(l, 0.04), (l, FIRST_OUT), (l - 0.18, FIRST_OUT), (l - 0.18, -0.22)], [(r, 0.04), (r, FIRST_OUT), (r + 0.18, FIRST_OUT), (r + 0.18, -0.22)],
            [(l - 0.18, -0.34), (l - 0.18, GROUND)], [(r + 0.18, -0.34), (r + 0.18, GROUND)], [(l - 0.042, -0.28), (r + 0.042, -0.28)], [(x0, -0.28), (x0, FIRST_OUT), (l, FIRST_OUT)],
            [(r + 0.18, FIRST_OUT), (NODE, FIRST_OUT), (NODE, -0.28), (STAGE2 - 0.048, -0.28)], [(DRAIN2, SUPPLY), (DRAIN2, 0.385)], [(DRAIN2, 0.275), (DRAIN2, -0.22)],
            [(DRAIN2, -0.34), (DRAIN2, GROUND)], [(DRAIN2, OUT), (0.22, OUT)]]
    for way in ways:
        for p, q in zip(way, way[1:]):
            rod(t, p, q, w)
    for q in ((DRAIN2, OUT), (l, FIRST_OUT), (r, FIRST_OUT), TAIL, (x0, -0.28), (r + 0.18, FIRST_OUT)):
        t.ball(0.015, w, (*q, 0.003))


PATHS = dict(
    tail=[(TAIL[0], SUPPLY), TAIL],
    left=[TAIL, (LEFT + 0.09, TAIL[1]), (LEFT + 0.09, FIRST_OUT), (LEFT - 0.09, FIRST_OUT), (LEFT - 0.09, GROUND)],
    right=[TAIL, (RIGHT - 0.09, TAIL[1]), (RIGHT - 0.09, FIRST_OUT), (RIGHT + 0.09, FIRST_OUT), (RIGHT + 0.09, GROUND)],
    second=[(DRAIN2, SUPPLY), (DRAIN2, GROUND)])


def sparks(pic, t, much, tone=1.0, mat="spark"):
    """Charges on their way through the circuit. `much`: {path: 0..1}, and as
    there are never more than one source gives, left and right share it."""
    th = pic.thing(Place(BOARD + (0, 0, 0.012)), tone=tone)
    for name, k in much.items():
        p = [vec(*q) for q in PATHS[name]]
        legs = [np.linalg.norm(b - a) for a, b in zip(p, p[1:])]
        total, n = sum(legs), round(k * 8 * sum(legs))
        for i in range(n):
            s = ((i + 0.5) / n + 0.5 * t / total) % 1.0 * total
            for a, b, l in zip(p, p[1:], legs):
                if s <= l:
                    th.ball(0.0135, mat, (*(a + (b - a) * s / l), 0))
                    break
                s -= l


def miller(pic, t, tone=1.0, ink=CHALK):
    """The capacitor across the second stage: it drops in, and then it looks as
    big as Mr. Miller says."""
    f = ease_out((t - score.FIRST + 0.30) / 0.30)
    if f <= 0:
        return
    k = 1 + 2.3 * score.ease((t - score.HUGE) / 0.5)
    p = Place(BOARD + ((NODE + DRAIN2) / 2, OUT + 0.02 + 0.55 * (1 - f), 0.02))
    b = pic.thing(p, tone=tone)
    for s in (1, -1):
        b.box((0.016 * (0.7 + 0.3 * k), 0.13 * k, 0.03 * k), "line_deg", (s * 0.022 * k, 0, 0), round=0.005)
    if f >= 1:
        x = (DRAIN2 - NODE) / 2
        for s in (1, -1):
            b.limb((s * 0.022 * k, 0, 0), (s * x, 0, 0), 0.008, 0.008, "line_deg")
        b.limb((-x, 0, 0), (-x, -0.13 - OUT - 0.02, 0), 0.008, 0.008, "line_deg")
        b.limb((x, 0, 0), (x, -0.02, 0), 0.008, 0.008, "line_deg")


def ease_out(x):
    x = clamp(x)
    return 1 - (1 - x) ** 2


# --------------------------------------------------- what moves on the boards
def working_point(pic, t, tone=1.0):
    """60 mV less, a tenth of the current."""
    u = score.gate(t)
    x, y = at_gate(u, circuits.drain(u))
    b = pic.thing(Place(BOARD), tone=tone)
    dashes(b, (GX, y), (x, y), "line_mv", max(2, round((x - GX) / 0.06)), 0.004)
    dashes(b, (x, GY), (x, y), "line_mv", max(1, round((y - GY) / 0.06)), 0.004)
    pic.thing(Place(BOARD + (x, y, 0.02)), tone=tone).ball(0.034, "point")
    return BOARD + (x, y, 0.02)


def steeper(pic, t, t0, tone=1.0):
    """The line that everybody wants: 30 mV per decade. It does not hold."""
    u = t - t0
    if u < 0 or u > 2.0:
        return
    grow, fall = clamp(u / 0.45), max(u - 1.0, 0.0)
    x0, y0 = at_gate(0.20, circuits.drain(0.20))
    l = 0.72 * grow
    a = math.atan2(2 * DEC, circuits.DECADE * VOLT)
    p = Place(BOARD + (x0 + 0.25 * fall, y0 - 4.9 * fall * fall, 0.03 + 0.5 * fall), turn(0, 40 * fall, -190 * fall))
    b = pic.thing(p, tone=tone)
    for k in range(6):
        r, q = (k + 0.1) / 6 * l, (k + 0.75) / 6 * l
        b.limb((r * math.cos(a), r * math.sin(a), 0), (q * math.cos(a), q * math.sin(a), 0), 0.011, 0.011, "neon_r")


@functools.lru_cache(4096)
def _curves(cc):
    f = np.logspace(3, 9, 37)
    g = circuits.gain(f, cc)
    full = circuits.gain(np.logspace(1, 9, 1601), cc)
    phase = np.interp(np.log10(f), np.linspace(1, 9, 1601), np.degrees(np.unwrap(np.angle(full))))
    return f, circuits.db(g), phase


@functools.lru_cache(None)
def _degrees(n):
    return H.label_map(f"{n}°".replace("-", "−"), 300, 150, 140, (255, 90, 70) if n < 20 else LILAC, H.ANTHRACITE, "Fredoka")


def bode(pic, t, cc=None, tone=1.0, ink=CHALK, mark=True):
    """Gain and phase as the capacitor wants them, and what is left of 180
    degrees where the gain is one."""
    cc = round((score.cap(t) if cc is None else cc) * 1e15, 1) / 1e15
    f, mag, phase = _curves(cc)
    b = pic.thing(Place(BOARD + (0, 0, 0.004)), tone=tone)
    p = [at_db(q, m) for q, m in zip(f, mag) if m > -17]
    for u, w in zip(p, p[1:]):
        rod(b, u, w, "line_db", 0.010)
    p = [at_phase(q, m) for q, m in zip(f, phase) if m > -258]
    for u, w in zip(p, p[1:]):
        rod(b, u, w, "line_mv", 0.010)
    (p1, p2), _ = circuits.poles(cc)
    b = pic.thing(Place(BOARD + (0, 0, 0.010)), tone=tone)
    for q in (p1, p2):                                  # a cross for every pole
        x, y = at_db(q, float(np.interp(math.log10(q), np.log10(f), mag)))
        for s in (1, -1):
            b.limb((x - 0.028, y - s * 0.028, 0), (x + 0.028, y + s * 0.028, 0), 0.008, 0.008, "neon")
    if not mark:
        return
    fx, left = circuits.crossing(cc)
    m = "line_deg" if left > 20 else "alarm"
    a, c, d = at_db(fx, 0), at_phase(fx, -180), at_phase(fx, max(left, -75) - 180)
    b = pic.thing(Place(BOARD + (0, 0, 0.016)), tone=tone)
    dashes(b, a, d, "neon", 7, 0.0045)
    b.ball(0.022, "point", (*a, 0))
    if abs(d[1] - c[1]) > 0.004:
        b.limb((*c, 0), (*d, 0), 0.016, 0.016, m)
    b.ball(0.020, m, (*d, 0))
    n = round(left)
    p = Place(BOARD + (min(d[0] + 0.19, 2.02), d[1] + 0.095, 0.03))       # above the curve, which goes down here
    case = pic.thing(p, tone=tone)
    case.box((0.25, 0.135, 0.03), "anthracite", round=0.012)
    H.inlay(pic, case, p, sheet(f"deg_{n}", _degrees(n), (0.22, 0.11), rough=0.5), (0.22, 0.11), (0, 0, 0.015), tone)


# ------------------------------------------- the amplifier and the instrument
@functools.lru_cache(None)
def plate():
    """On this one you turn the capacitor of Mr. Miller: 1.02 x 0.32 m."""
    w, h = 1224, 384
    a = np.zeros((h, w, 3), np.float32) + (206, 176, 108) + np.random.default_rng(2).normal(0, 5, (h, 1, 1)) + np.random.default_rng(3).normal(0, 2.5, (h, w, 1))
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d, ink = ImageDraw.Draw(im), (34, 24, 14)
    d.rounded_rectangle((10, 10, w - 11, h - 11), 18, outline=ink, width=4)
    x, y = H.PLATE_KNOB
    cx, cy = w / 2 + x * 1200, h / 2 - y * 1200
    for k in range(-5, 6):
        q = math.radians(k * 13.5)
        r0, r1 = 112, 130 if k % 5 else 140
        d.line([cx + r0 * math.sin(q), cy - r0 * math.cos(q), cx + r1 * math.sin(q), cy - r1 * math.cos(q)], fill=ink, width=6 if k % 5 == 0 else 3)
    formula(d, cx - 158, cy + 40, "pfeift", 62, (150, 20, 12), "Oswald", "r")
    formula(d, cx + 158, cy + 40, "stabil", 62, (16, 96, 44), "Oswald", "l")
    formula(d, cx, h - 26, "MILLER", 30, ink, "Oswald", "m")
    return im


LEAST, MOST = -10.0, 100.0                              # degrees at both ends of the scale


def _needle(m):
    return -1 + 2 * (m - LEAST) / (MOST - LEAST)


@functools.lru_cache(None)
def dial():
    """Phase margin: 0.30 x 0.20 m."""
    w, h = 600, 400
    im = Image.new("RGB", (w, h), (250, 240, 208))
    d = ImageDraw.Draw(im)
    cx, cy, r = w / 2, h * 1.02, h * 0.74
    for m in range(0, 91, 5):
        q = math.radians(47 * _needle(m))
        l = 44 if m % 30 == 0 else 26 if m % 10 == 0 else 14
        d.line([cx + r * math.sin(q), cy - r * math.cos(q), cx + (r + l) * math.sin(q), cy - (r + l) * math.cos(q)], fill=(20, 20, 24), width=7 if m % 30 == 0 else 3)
    for a, b, c in ((LEAST, 20, (206, 30, 20)), (55, 65, (30, 150, 70))):
        d.arc((cx - r, cy - r, cx + r, cy + r), 270 + 47 * _needle(a), 270 + 47 * _needle(b), fill=c, width=12)
    for m in (0, 30, 60, 90):
        q = math.radians(46 * _needle(m))
        d.text((cx + (r + 74) * math.sin(q), cy - (r + 74) * math.cos(q)), f"{m}°", font=H.maps.font("Oswald", 62), fill=(20, 110, 50) if m == 60 else (20, 20, 24), anchor="mm")
    formula(d, cx, cy - r * 0.36, "Reserve", 56, (20, 20, 24), "Oswald", "m")
    return im


def amplifier(pic, t, tone=1.0, shake=0.0):
    m, c = score.margin(t), score.cap(t)
    return H.amplifier(pic, t, tone, shake=shake, plate=plate(), face=dial(), shows=(_needle(m), mix(-1, 1, clamp(c / circuits.CC) ** 0.5), "jewel" if m < 20 else "jewel_green"))


@functools.lru_cache(None)
def grid():
    im = H.raster().copy()
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, im.width, im.height), fill=(4, 20, 16))
    for i in range(11):
        d.line([i * 60, 0, i * 60, 480], fill=(24, 74, 60), width=2)
    for i in range(9):
        d.line([0, i * 60, 600, i * 60], fill=(24, 74, 60), width=2)
    return im


@functools.lru_cache(4096)
def _answer(cc):
    """What the follower makes of a step, with this capacitor."""
    t, y = circuits.step(cc, 260e-9, 13000)
    return t[::130] / t[-1] * 2, y[::130] / 0.01


@functools.lru_cache(None)
def _swelling():
    """The loop of `band.howl`, 24 times a second: (times, how loud)."""
    import band
    x, n = band.howl(), band.SR // 24
    e = np.abs(x[:len(x) // n * n]).reshape(-1, n).max(1)
    return np.arange(len(e)) / 24, e / e.max()


def howls(t):
    """How loud it howls, from 0 to 1."""
    return float(np.interp(t, *_swelling()))


def traces(t):
    """What the instrument shows: the guitar through the differential pair, a
    tenth of it, the twins, the howl, and at last a step that settles."""
    s = score.section(t)
    x = np.linspace(0, 2, 90)
    hum = howls(t)
    if hum > 0.02:
        y = hum * np.tanh(1.6 * np.sin(math.tau * (6 * x + 3.7 * t))) / np.tanh(1.6)
        return ((x, 0.8 * y, "alarm"),)
    if s in ("chorus3", "bridge", "solo", "chorus4", "tag", "end") and t > score.OFF:
        q, y = _answer(round(score.cap(t) * 1e14) / 1e14)
        return (np.array([0, 0.2, 0.2, 2.0]), np.array([-0.55, -0.55, 0.35, 0.35]), "trace_b"), (np.r_[0, 0.2 + q * 0.9], np.r_[-0.55, -0.55 + 0.9 * y], "trace_y")
    if s == "verse2":
        # What both gates get, and what is left of it: nothing but the difference.
        both = 0.24 * np.sin(math.tau * (2 * x - 1.5 * t)) * (t < score.HUM[1])
        return (x, 0.45 + both, "trace_b"), (x, 0.40 * score.tilt(t) * np.sin(math.tau * 2 * x) - 0.45, "trace_y")
    if s in ("opening", "outro"):
        return (x, 0 * x, "trace_y"),
    k = dict(steps=score.share(t), verse1=0.35, pre1=0.6, pre2=0.6, asides=0.3).get(s, 1.0) * (0.75 + 0.25 * math.cos(math.tau * score.beat(t)))
    wave = np.sin(math.tau * 2 * x) + 0.3 * np.sin(math.tau * 4 * x + 0.6)
    return (x, 0.26 * k * wave, "trace_b"), (x, 0.85 * circuits.pair(0.11 * k * wave) / circuits.pair(0.11), "trace_y")


def scope(pic, t, tone=1.0):
    H.scope(pic, t, tone, grid=grid(), traces=traces(t))
