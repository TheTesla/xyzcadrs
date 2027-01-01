"""What every scene needs: light, small movements, neighbors."""

import math
import os
import random

from PIL import Image

import maps
import props
import stage
from kit import *
from puppets import *
from sets import *
from stage import *

NOTES = []                                  # what Mr Broemmel writes down, for the titles


# On stage, time has a grid: twelve poses a second.
def S(i, more=0.0):
    return snap(stage.S(i, more))


def E(i, more=0.0):
    return snap(stage.E(i, more))


def M(i, share, more=0.0):
    return snap(stage.M(i, share, more))


# ------------------------------------------------------------ light, looks
def noir(pic, k=1.0, fill=1.0):
    """Light from the street falls through the blinds."""
    pic.lamp((-1.2, 3.1, 5.0), (300 * k,) * 3, 0.02, shaft=1.0)
    pic.lamp((-3.3, 2.2, -1.2), (2.2 * fill,) * 3, 0.1)
    pic.look.update(ambient=(0.035,) * 3, tone=0.0, haze=0.03, mist=(0.006,) * 3, sky=(0.05, 0.06, 0.1), zenith=(0.01, 0.015, 0.03),
                    exposure=1.15, vignette=0.4, grain=0.045, bloom=0.06)


def cosy(pic):
    pic.look.update(ambient=(0.10, 0.075, 0.05), haze=0.008, mist=(0.02, 0.014, 0.008), sky=(0.02, 0.03, 0.07), zenith=(0.005, 0.008, 0.02),
                    exposure=1.0, vignette=0.3, grain=0.02, tone=1.0)


def night(pic, tone=0.0):
    """Outside."""
    pic.lamp((9, 16, 14), (170, 200, 290), 0.5)
    pic.look.update(ambient=(0.035, 0.045, 0.07), sky=(0.030, 0.042, 0.085), zenith=(0.006, 0.010, 0.028), haze=0.012, mist=(0.02, 0.028, 0.05),
                    tone=tone, exposure=1.1, vignette=0.35, bloom=0.09, grain=0.045 if tone < 0.5 else 0.022)


def photographs(friends=False):
    """What the board shows, if it has been drawn already. In the end he
    knows their names."""
    out = []
    words = ("RUTH", "TOM + EMIL", "LEUCHTER!", "MIA (ECHSE)", "REGENBOGEN!") if friends else ("BLUM, 81", "VERHEIRATET!!", "LEUCHTER?", "MIA, 6", "REGENBOGEN?")
    for i, text in enumerate(words):
        path = f"{WORK}/photos/{i}.png"
        image = Image.open(path).convert("RGB") if os.path.exists(path) else Image.new("RGB", (360, 360), (90, 90, 90))
        out.append(maps.photo(image, i + 1, text))
    return out


# --------------------------------------------------------- small movements
SIT = dict(hip=0.50, forward=0.28)
TYPE = dict(left_way=(-0.2, -0.45, 1), right_way=(0.2, -0.45, 1), left_palm=(0, 1, 0.3), right_palm=(0, 1, 0.3),
            left_point=1.0, right_point=1.0, left_fist=0.8, right_fist=0.8)


def typing(scene, who, text, t0, t1, seed=1, loud=1.0, slow=True):
    """Two fingers hunt for the keys; each stroke lands on a picture.
    Returns what has been written at a time."""
    n = len(text)
    r = random.Random(seed)
    w = [0.35 + r.random() + (0.9 if c in " .!," else 0) for c in text]
    total, at, times = sum(w), 0.0, []
    for x in w:
        at += x
        times.append(snap(t0 + (t1 - t0) * at / total))
    spots = {}
    for i, k in enumerate(times):
        side = "left" if r.random() < 0.5 else "right"
        spots.setdefault(k, (side, r.uniform(0.01, 0.15), r.uniform(-0.05, 0.04)))
        scene.sound(k, "key", loud * r.uniform(0.7, 1.0) * (1.2 if text[i] in "!." else 1.0), pan=-0.1)
    keys = sorted(spots)
    who.strokes = sorted(getattr(who, "strokes", []) + [(k, spots[k]) for k in keys])

    def hand(side, sign):
        def f(t):
            # Where the next stroke will be, and down when it comes.
            mine = [(k, s) for k, s in who.strokes if s[0] == side]
            after = [q for q in mine if q[0] >= t - 1e-6]
            k, (_, x, z) = after[0] if after else mine[-1] if mine else (t0, (side, 0.08, 0))
            down = 0.034 if abs(k - t) < 1e-3 else -0.012 if 0 < k - t < 0.10 else 0.0
            return np.array([sign * x, 0.868 - down, 0.400 + z])
        return f
    who.score(t0 - 0.3, 0.25, left=hand("left", 1), right=hand("right", -1))
    return lambda t: text[:sum(k <= t + 1e-6 for k in times)]


def note(line, lag=0.35):
    """A line of his protocol, typed over the picture."""
    text = [x for x in CLOCK.lines if x["id"] == line][0]["note"]
    NOTES.append((E(line, 0.05), E(line, 0.05) + 0.045 * len(text), E(line, 0.05) + 0.045 * len(text) + 1.5, text))


def sway(amount=1.0, rate=1.0, phase=0.0):
    """Somebody who cannot stand still."""
    def f(p, t):
        p.side += amount * 4 * math.sin(math.tau * rate * t + phase)
        p.twist += amount * 5 * math.sin(math.tau * rate * 0.5 * t + phase)
        p.head = (p.head[0], p.head[1] + amount * 4 * abs(math.sin(math.tau * rate * t + phase)), p.head[2] - amount * 3 * math.sin(math.tau * rate * t + phase))
    return f


def hop(t0, height=0.10, dur=0.42, n=1):
    """Jump for joy."""
    def f(p, t):
        u = (t - t0) / dur
        if 0 <= u < n:
            u %= 1.0
            h = height * 4 * u * (1 - u)
            p.at = (p.at[0], p.at[1] + h, p.at[2])
            p.hip -= 0.05 * max(0, 1 - 6 * min(u, 1 - u))
    return f


def tremble(t0, t1, k=1.0):
    def f(p, t):
        if t0 <= t <= t1:
            q = random.Random(f"{t:.2f}")
            p.head = (p.head[0] + k * q.uniform(-1.6, 1.6), p.head[1] + k * q.uniform(-1, 1), p.head[2] + k * q.uniform(-1.6, 1.6))
    return f


NEIGHBOURS = dict(
    paula=lambda: Neighbour("knit_red", "hair_red", "skin_s", "phones", iris="iris_green"),
    mr_yildiz=lambda: Neighbour("knit_green", "hair_black", "skin_y", "short", moustache=True),
    mrs_yildiz=lambda: Neighbour("knit_green", "hair_long", "skin_y", "long"),
    tran=lambda: Neighbour("knit_teal", "hair_grey", "skin_v", "short", iris="iris_dark"),
    schulze=lambda: Neighbour("robe", "hair_grey", "skin_s", "curlers", iris="iris_blue"),
    amara=lambda: Neighbour("scrubs", "hair_black", "skin_x", "bun", iris="iris_dark"))


LOG = (("Wahrheitsritter", "Heute wieder Nebel. Wem nützt das?"), ("Adlerblick", "DENEN."))


def monitor(s, log_at):
    """The screen with what has been written by then."""
    def f(pic, t, place):
        if place in ("noir", "room"):
            log, typed = log_at(t)
            screen(pic, SCREEN_AT, log, typed + ("█" if int(t * 2.2) % 2 == 0 else " "))
    s.things.append(f)


def grey():
    """Mr Broemmel, who has not got his colors back yet."""
    b = Broemmel()
    b.tone, b.group = 0.0, 1
    return b


def party_room(pic, light=1.0, door=84, **o):
    """Ruth's room. `light`: 0 only candles and the street, 1 all lamps."""
    room_r(pic, bulbs=light, candles=None, door_open=door, **o)
    cosy(pic)
    k = 0.28 + 0.72 * light
    pic.look.update(ambient=tuple(k * q for q in (0.10, 0.075, 0.05)) if light > 0.5 else (0.022, 0.024, 0.036), haze=0.008 if light > 0.5 else 0.02)
    if light <= 0.5:
        # The street lamp, and what the candles throw back.
        pic.lamp((3.9, 3.4, 5.0), (30, 36, 52), 0.10, shaft=0.8)
        pic.lamp((2.05, 1.30, 1.15), (1.5, 0.86, 0.36), 0.16)


def candles(s, places, n=9, k=1.0, x=0.0):
    """The candlestick in the window burns in these places, `x` to the side."""
    def f(pic, t, place):
        if place in places:
            m = n(t) if callable(n) else n
            candlestick(pic, (WINDOW_R[0] + x, WINDOW_R[1] - 0.625, 1.54), m, t=t, lamp=k)
    s.things.append(f)


def warm(s, who, t0, dur, parts, places=None, group=1, share=1.0):
    """Color comes back to some parts of a grey puppet: `parts` gives
    places and sizes once it has been built."""
    def f(pic, t, place):
        k = smooth(t, t0, t0 + dur)
        if k > 0 and (places is None or place in places) and who.visible(t) and hasattr(who.puppet, "head"):
            for at, r, soft in parts(who.puppet):
                pic.color(tuple(at), r * (0.35 + 0.65 * k), soft, k * share, group=group)
    s.things.append(f)


def his_hands(p, sides=(0, 1)):
    return [(p.arms[i][4].at(0, 0.03, 0), 0.125, 0.07) for i in sides]


def his_cheeks(p):
    return [(p.head.at(q * 0.095, -0.055, 0.14), 0.085, 0.07) for q in (-1, 1)] + [(p.head.at(0, -0.03, 0.20), 0.075, 0.05)]


def his_chest(p):
    return [(p.waist.at(0, 0.12, 0.10), 0.26, 0.14)]
