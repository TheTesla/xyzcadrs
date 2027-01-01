"""The director: who stands where, what they do, and what the camera sees.

    film.py list                          the shots and their times
    film.py photos                        the photographs on Broemmel's board
    film.py stills OUT SCENE [SHOT ...]   one picture of every shot
    film.py part OUT SCENE FIRST LAST     film frames for the renderer
"""

import math
import os
import random
import sys

from PIL import Image

import maps
import props
from kit import *
from puppets import *
from sets import *
from stage import *

NOTES = []                                  # what Mr Broemmel writes down, for the titles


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


def photographs():
    """What the board shows, if it has been drawn already."""
    out = []
    for i, text in enumerate(("BLUM, 81", "VERHEIRATET!!", "LEUCHTER?", "MIA, 6", "REGENBOGEN?")):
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


# ------------------------------------------------------------- 1. outside
def street_():
    s = Scene("street")
    seven = {n: (0.0 if n == "broemmel" else 0.8) for n in WINDOWS}

    def house(pic):
        facade(pic, seven)
        night(pic)
    s.sets["house"] = house
    s.sets["slats"] = lambda pic: (room_b(pic, walls=("back", "left", "right", "front"), lamp=False, blinds=None, monitor=False, bars=False),
                                   pic.lamp((-3.9, 3.0, 5.4), (95,) * 3, 0.05, shaft=0.6), pic.lamp((-2.05, 0.9, 1.2), (0.25,) * 3, 0.05),
                                   pic.look.update(ambient=(0.02,) * 3, tone=0.0, haze=0.01, mist=(0.004,) * 3, exposure=1.2, vignette=0.5, grain=0.05, sky=(0.02, 0.03, 0.05)))
    std = dict(smile=0.35, lids=0.25)
    # Somebody is always busy at Ruth's.
    a = s.actor("ruth2", Ruth(), inside("ruth", 0.36, -0.55, 1.42, 0.98), -30, **std)
    a.also.append(sway(0.5, 0.4))
    b = s.actor("tom2", Tom(), inside("ruth", -0.15, -1.1, 1.80, 1.22), 50, left=(0.35, 1.72, 0.15), right=(-0.10, 1.74, 0.20), **std)
    b.also.append(sway(0.3, 0.3, 1))
    c = s.actor("paula", NEIGHBOURS["paula"](), inside("paula"), 12, head=(0, 6, 0), lids=0.8, smile=0.7)
    c.also.append(sway(1.3, 1.1))
    s.actor("mr_yildiz", NEIGHBOURS["mr_yildiz"](), inside("yildiz", -0.30), 35, **std).also.append(sway(0.3, 0.25))
    s.actor("mrs_yildiz", NEIGHBOURS["mrs_yildiz"](), inside("yildiz", 0.30), -35, **std).also.append(sway(0.3, 0.3, 2))
    s.actor("tran", NEIGHBOURS["tran"](), inside("tran", 0.1), -20, **std).also.append(sway(0.3, 0.2, 1))
    s.actor("schulze", NEIGHBOURS["schulze"](), inside("schulze", -0.2), 20, **std).also.append(sway(0.3, 0.22, 3))
    s.actor("amara", NEIGHBOURS["amara"](), inside("amara", 0.15), -25, **std).also.append(sway(0.3, 0.28, 4))
    people = [q.name for q in s.actors]
    h = Broemmel()
    me = s.actor("spy", h, (-2.03, 0, 1.285), 0, lids=0.12, brows=(0.1, 0.75), smile=-0.35, hip=0.598, see=(-2.0, 1.25, 6))
    n4 = S("n4")
    me.score(n4 - 0.1, 0.25, see=(-4.2, 1.1, 5)).score(n4 + 0.75, 0.3, see=(1.2, 1.0, 5.5)).score(E("n4", -0.15), 0.2, see=(-1.9, 1.5, 4.2), lids=0.38)
    gap = Track(0.0)
    gap.to(n4 - 0.55, 0.050, 0.25, 0.3)
    gap.to(E("n4", 0.22), 0.0, 0.10)
    s.sound(n4 - 0.5, "slat", 0.8).sound(E("n4", 0.26), "slat", 1.0)

    def more(pic, t, place):
        if place == "house":
            wx, wy, _ = WINDOWS["ruth"]
            candlestick(pic, (wx - 0.28, wy - SILL, -0.20), 9, t=t)
            wx, wy, _ = WINDOWS["mia"]
            rainbow_lamp(pic, Place((wx, wy - SILL, -0.20)), 1.0)
            snowfall(pic, t, ((-10, 0, 0.3), (10, 15, 10)), 620)
        else:
            slats(pic, gap.at(t))
            snowfall(pic, t, ((-3.4, 0.5, 1.95), (-0.4, 2.6, 3.0)), 46, (0.006, 0.011), 0.6)
    s.things.append(more)
    s.shot(0, Camera((0.4, 12.6, 27), (0.2, 14.6, 0), 40).to(0.4, S("n3", -0.6) - 0.4, eye=(-0.8, 8.4, 19), aim=(-0.5, 7.9, 0)), "house")
    c = s.shot(S("n3", -0.25), Camera((3.0, 8.2, 8.0), (1.95, 7.72, 0), 46), "house", without=("spy",))
    c.to(S("n3", 0.5), S("n4") - S("n3") - 0.9, eye=(-2.5, 7.9, 5.6), aim=(-1.95, 7.66, 0))
    s.shot(n4 - 0.75, Camera((-1.82, 1.30, 3.05), (-2.03, 1.338, 1.5), 78, focus=(-2.03, 1.34, 1.52), lens=0.006), "slats", only=("spy",))
    s.shot(S("title"), Camera((-4.6, 6.1, 34), (-4.6, 7.1, 0), 46), "house", name="title")
    return s


def slats(pic, gap, x=-2.05, y=1.52, z=1.60, w=1.28, h=1.25, tilt=68, at=0.02, eye=1.338):
    """Blinds, and two fingers that push them apart."""
    n = 17
    t = [pic.thing() for _ in range(3)]
    for i in range(n):
        yy = y + (i - (n - 1) / 2) * h / n
        d = yy - eye
        k = math.copysign(gap * math.exp(-max(abs(d) - 0.037, 0) / 0.035), d)
        for j, (a, b, ya, yb) in enumerate(((-w / 2, at - 0.10, 0, k), (at - 0.10, at + 0.10, k, k), (at + 0.10, w / 2, k, 0))):
            l = math.hypot(b - a, yb - ya)
            t[j].box((l + 0.002, 0.0035, 0.056), "slat", (x + (a + b) / 2, yy + (ya + yb) / 2, z),
                     rot=turn(0, 0, math.degrees(math.atan2(yb - ya, b - a))) @ turn(0, tilt - 46 * abs(k) / 0.05), round=0.001)
    if gap > 0.008:
        q = pic.thing()
        for s in (1, -1):
            yy = eye + s * (0.030 + gap)
            q.limb((x + at + 0.006, yy - s * 0.016, z - 0.07), (x + at + 0.002, yy - s * 0.012, z + 0.030), 0.0135, 0.0115, "skin_b")


# --------------------------------------------------------------- 2. his room
LOG = (("Wahrheitsritter", "Heute wieder Nebel. Wem nützt das?"), ("Adlerblick", "DENEN."))


def monitor(s, log_at):
    """The screen with what has been written by then."""
    def f(pic, t, place):
        if place in ("noir", "room"):
            log, typed = log_at(t)
            screen(pic, SCREEN_AT, log, typed + ("█" if int(t * 2.2) % 2 == 0 else " "))
    s.things.append(f)


def room_():
    s = Scene("room")
    photos = photographs()
    wide = Track(25.0)
    shut = M("n9", 0.90)
    s.sets["noir"] = lambda pic: (room_b(pic, photos, blinds=25, monitor=False), noir(pic))
    s.sets["dim"] = lambda pic: (room_b(pic, photos, blinds=8, monitor=False, lamp=False), noir(pic, 0.8, 1.6))

    def house(pic):
        facade(pic, {n: (0.0 if n == "broemmel" else 0.8) for n in WINDOWS})
        night(pic)
    s.sets["house"] = house
    x, z = SEAT
    b = s.actor("broemmel", Broemmel(), (x, 0, z), 0, lean=10, brows=(0.1, 0.5), smile=-0.3, lids=0.34, see=(-2.45, 0.95, 0.15), **TYPE)
    b.sit(-1e9, **SIT)
    top = tuple(SCREEN_AT.at(0, 0.425, 0.0))
    cat = s.cat(top, 50, lids=0.5, head=(0, 8, 0))
    done = S("b1") + 0.865 * (E("b1") - S("b1"))
    text = typing(s, b, "Die Lage ist ernst!!", S("b1", 0.1), done - 0.35, 3)
    b.score(S("b1", 0.2), 0.3, see=(-2.1, 0.78, 0.0))
    b.score(done - 0.1, 0.3, see=(-2.5, 1.02, 0.1), head=(0, -4, 0), brows=(0.5, 0.3))
    b.strokes.append((snap(done + 0.15), ("right", 0.17, 0.0)))
    s.sound(snap(done + 0.15), "enter", 1.3).sound(S("c1", -0.28), "ping")
    b.score(S("c1", 0.4), 0.4, smile=0.1, head=(0, 4, 0), lids=0.45)
    log2 = LOG + (("Brömmel", "Die Lage ist ernst!!"),)
    log3 = log2 + (("Adlerblick", "Bleib wachsam, Brömmel."),)
    monitor(s, lambda t: (LOG, text(t)) if t < done + 0.15 else (log2, "") if t < S("c1", -0.28) else (log3, ""))
    # He thinks.
    b.score(S("n8", -0.3), 0.3, see=(-1.3, 1.9, 2.5), lids=0.3, brows=(0.25, 1.0), smile=-0.7, lean=4)
    b.score(M("n8", 0.5), 0.4, head=(0, 0, 9))
    # Then he stands in front of his board.
    k = S("n10", -0.15)
    b.sit(k, None).put(k, (-2.28, 0, -0.72), 196)
    b.score(k, 0, see=(-2.62, 1.55, -1.6), lean=-2, head=(0, 0, 0), smile=-0.4, left=(0.07, 0.72, -0.19), right=(-0.05, 0.70, -0.20), left_way=(-1, -0.4, 0),
            right_way=(1, -0.4, 0), left_palm=(0, 0, -1), right_palm=(0, 0, -1), left_fist=0.4, right_fist=0.4, left_point=0, right_point=0,
            left_elbow=(1, 0, -0.5), right_elbow=(-1, 0, -0.5))
    b.score(S("b2", -0.1), 0.45, see=cat, twist=-26, brows=(0.3, 0.8))
    b.score(E("b2", 0.3), 0.5, see=(-2.62, 1.55, -1.6), twist=0)
    cat.score(k, 0, yaw=52, head=(0, 4, 0), lids=0.55)
    cat.score(S("b2", 0.2), 0.3, gaze=(-16, -6)).score(E("b2"), 0.25, gaze=(0, 0))
    cat.yawn(S("yawn", 0.25), 1.35)
    s.sound(S("yawn", 0.3), "yawn", 0.8)

    def more(pic, t, place):
        if place == "house":
            wx, wy, _ = WINDOWS["ruth"]
            candlestick(pic, (wx, wy - SILL, -0.14), 9, t=t, k=1.25)
            wx, wy, _ = WINDOWS["mia"]
            rainbow_lamp(pic, Place((wx, wy - SILL, -0.14)), 1.0, 1.5)
            snowfall(pic, t, ((-4.5, 5, 0.3), (4.5, 13, 5)), 260)
    s.things.append(more)
    n9 = S("n9")
    # Typing, the screen, then the camera takes his thoughts one by one.
    s.shot(s.start, Camera((-1.02, 1.50, 1.50), (-2.20, 1.14, -0.5), 30, focus=(x, 1.2, z), lens=0.010).to(s.start + 0.1, done - s.start - 1.4, eye=(-1.20, 1.40, 1.36), zoom=36), "noir")
    bang = S("b1") + 0.52 * (E("b1") - S("b1"))
    s.shot(bang, Camera((-1.80, 1.02, 0.40), (-2.10, 0.80, -0.06), 52, lens=0.008), "noir")
    q = SCREEN_AT
    eye, aim = q.at(-0.12, 0.34, 1.02), q.at(0, 0.262, 0.15)
    s.shot(done - 0.05, Camera(eye, aim, 46, lens=0.004).to(done, 4, eye=q.at(-0.02, 0.30, 0.86)), "noir", without=("broemmel", "cat"))
    c = s.shot(S("n5", -0.25), Camera((-1.20, 1.78, 0.30), (-1.42, 1.78, -1.6), 38, lens=0.008), "noir", without=("broemmel", "cat"))
    c.to(S("n5", -0.2), 3.0, eye=(-1.40, 1.74, 0.10))
    v = S("n5") + 0.74 * (E("n5") - S("n5"))
    c.to(v, 0.75, eye=(-2.25, 1.58, 0.30), aim=(-2.62, 1.52, -1.6), zoom=40)
    bx, by, bz = -2.62, 1.52, -1.58
    c = s.shot(S("n6", -0.2), Camera((-2.98, 1.66, -0.84), (bx - 0.44, by + 0.20, bz), 50, lens=0.006), "dim", without=("broemmel", "cat"))
    c.to(S("n6"), E("n6") - S("n6"), eye=(-3.02, 1.70, -0.92))
    c.to(S("n7", -0.25), 0.55, eye=(-2.66, 1.74, -0.92), aim=(bx + 0.02, by + 0.24, bz))
    c.to(M("n7", 0.42), 0.45, eye=(-2.86, 1.36, -0.94), aim=(bx - 0.28, by - 0.22, bz))
    c.to(M("n7", 0.60), 0.40, eye=(-2.84, 1.80, -1.00), aim=(bx - 0.24, by + 0.32, bz))
    c.to(M("n7", 0.76), 0.45, eye=(-3.10, 1.34, -1.00), aim=(bx - 0.60, by - 0.26, bz))
    s.shot(S("n8", -0.1), Camera((-1.62, 1.30, 0.72), (-2.08, 1.24, -0.42), 62, focus=(x, 1.3, z + 0.2), lens=0.010), "noir", without=("cat",))
    wx, wy, _ = WINDOWS["ruth"]
    s.shot(n9 - 0.1, Camera((wx - 0.9, wy - 0.35, 4.3), (wx, wy - 0.25, 0), 62, lens=0.01).to(n9, 3, eye=(wx - 0.6, wy - 0.30, 3.9)), "house")
    wx, wy, _ = WINDOWS["mia"]
    s.shot(M("n9", 0.43), Camera((wx + 0.9, wy - 0.5, 4.3), (wx, wy - 0.25, 0), 62, lens=0.01).to(M("n9", 0.43), 3, eye=(wx + 0.6, wy - 0.45, 3.9)), "house")
    s.shot(M("n9", 0.72), Camera((-1.50, 1.20, 0.60), (-2.08, 1.24, -0.42), 72, focus=(x, 1.3, z + 0.2), lens=0.010), "noir", without=("cat",))
    c = s.shot(k, Camera((-1.25, 1.52, 1.42), (-2.42, 1.42, -0.3), 46, focus=(-2.28, 1.3, -0.7), lens=0.014), "noir")
    c.to(S("yawn", -0.05), 0.35, focus=tuple(SCREEN_AT.at(0, 0.8, 0.05)))
    c.to(S("yawn", 0.1), 1.4, aim=(-2.56, 1.50, 0.0), zoom=58)
    return s


# --------------------------------------------------------------- 3. the wall
stuff("cut", BRICK, "#a4492f", "#b9a58e", rough=0.9, scale=0.17, bump=0.003)


def halves(pic, photos, time=(19, 46, 0)):
    """Both rooms, as if somebody had sawn the house open."""
    room_b(pic, photos, time=time, walls=("back", "left", "right"), blinds=None, monitor=False)
    room_r(pic, walls=("back", "left", "right"), moon=False)
    box(pic, (-0.10, 0, 1.54), (0.10, TOP, 1.62), "cut")
    for y0, y1 in ((-1.2, 0.0), (TOP, TOP + 1.2)):
        box(pic, (-4, y0, -1.7), (4, y1, 1.60), "cut")
    pic.lamp((-1.3, 2.3, 2.3), (9, 9, 9), 0.05, shaft=0.5)
    pic.lamp((-2.9, 1.9, -0.6), (1.6, 1.6, 1.6), 0.1)
    pic.color((-1, 0, 0), 0.0, 0.01, plane=True)
    pic.look.update(ambient=(0.055, 0.045, 0.035), tone=0.0, exposure=1.0, vignette=0.3, haze=0.01, mist=(0.005,) * 3, grain=0.03, sky=(0.02, 0.03, 0.07),
                    zenith=(0.005, 0.008, 0.02))


def wall_():
    s = Scene("wall")
    photos = photographs()
    s.sets["cut"] = lambda pic: halves(pic, photos)

    def oven(pic):
        room_r(pic, walls=("back", "left"), moon=False, oven=False, benches=False, table=False, stand=False)
        o = (3.10, 0.45, -0.62)
        for a, b in (((3.10, 0.24, -0.86), (3.68, 0.26, -0.38)), ((3.10, 0.62, -0.86), (3.68, 0.64, -0.38)), ((3.10, 0.24, -0.88), (3.68, 0.64, -0.86)),
                     ((3.10, 0.24, -0.38), (3.68, 0.64, -0.36)), ((3.66, 0.24, -0.88), (3.70, 0.64, -0.36))):
            box(pic, a, b, "iron")
        for i in range(9):
            pic.thing().limb((3.12, 0.300, -0.84 + 0.055 * i), (3.64, 0.300, -0.84 + 0.055 * i), 0.0035, 0.0035, "chrome")
        cake(pic, (3.36, 0.305, -0.62), 0)
        pic.lamp((3.50, 0.60, -0.45), (0.34, 0.17, 0.055), 0.05)
        pic.lamp((3.50, 0.60, -0.79), (0.28, 0.13, 0.04), 0.05)
        cosy(pic)
    s.sets["oven"] = oven
    b = s.actor("broemmel", Broemmel(), (-0.64, 0, 0.55), 62, lean=12, head=(-8, 0, -8), gaze=(-20, 0), lids=0.10, brows=(0.8, 0.2), smile=-0.3, hat=0,
                left=("world", -0.115, 1.16, 0.62), left_way=(0.1, 0.5, 1), left_palm=(0.3, 0.2, -1), left_fist=0.45, right=(-0.22, 0.90, 0.30), right_way=(0.3, 0.6, 1), right_fist=0.5)
    b.hold(lambda pic, a, t: (props.stethoscope(pic, a.puppet, (-0.125, 1.165, 0.63)), props.disc(pic, a.puppet, (-0.118, 1.165, 0.63))))
    cat = s.cat((-1.35, 0, 0.72), 55, lids=0.35)
    ru = s.actor("ruth", Ruth(), (0.66, 0, 0.66), 50, smile=0.3, lids=0.35)
    to = s.actor("tom", Tom(), (1.42, 0, 0.42), -32, smile=0.6, lids=0.25)
    em = s.actor("emil", Emil(), (2.10, 0, 0.78), -48, smile=0.5, lids=0.25)
    mi = s.actor("mia", Mia(), (1.12, 0, 1.08), -28, smile=0.9, lids=0.1)
    for a, l in ((to, 0.4), (em, 0.5), (mi, 1.0), (ru, 0.25)):
        a.also.append(sway(0.35 * l + 0.1, 0.32, len(a.name)))
    # Who listens to whom.
    def listen(t, who):
        for a in (ru, to, em, mi):
            if a is not who:
                a.score(t, 0.35, see=who)
        who.score(t, 0.3, see=ru if who is not ru else to)
    for line in ("t1", "r1", "e1", "r2", "m1", "t2", "r3", "m2", "t3"):
        listen(S(line, -0.1), dict(t=to, r=ru, e=em, m=mi)[line[0]])
    b.score(s.start + 0.5, 0.5, see=(-0.1, 1.2, 0.5)).score(s.start + 1.6, 0.3, brows=(1.0, 0.1), lids=0.05)
    to.score(S("t1"), 0.25, left=(0.26, 1.18, 0.30), right=(-0.26, 1.18, 0.30), left_way=(0.5, 0.5, 1), right_way=(-0.5, 0.5, 1), left_palm=(0, -1, 0.2), right_palm=(0, -1, 0.2))
    to.score(E("t1", 0.1), 0.4, left=None, right=None)
    ru.score(S("r1"), 0.25, left=(0.20, 0.98, 0.26), left_way=(0.1, 1, 0.4), left_palm=(0, 0, 1), left_fist=0.9, left_point=1)
    ru.score(E("r1", 0.1), 0.4, left=None)
    # What he makes of it.
    def writes(line):
        t0 = S(line, -0.15)
        b.score(t0, 0.25, see=(-1.0, 1.2, 2.2), lids=0.0, brows=(1.0, -0.3), head=(0, 0, 0))
        b.score(E(line, 0.1), 0.35, see=(-0.1, 1.2, 0.5), lids=0.1, brows=(0.8, 0.2), head=(-8, 0, -8))
        note(line)
    for line in ("b3", "b4", "b5", "b6"):
        writes(line)
    em.score(S("e1"), 0.3, left=(0.16, 1.16, 0.28), left_way=(0.2, 1, 0.6), left_palm=(0, 0, -1)).score(E("e1", 0.1), 0.4, left=None)
    ru.score(S("r2"), 0.3, right=(-0.42, 1.06, 0.10), right_way=(-1, 0.3, 0.1), right_fist=0.8, right_point=1).score(E("r2"), 0.4, right=None)
    mi.also.append(hop(S("m1", 0.05), 0.06, 0.36, 1))
    mi.score(S("m1"), 0.2, left=(0.15, 0.80, 0.12), right=(-0.15, 0.80, 0.12)).score(E("m1", 0.3), 0.3, left=None, right=None)
    # Foil helps.
    h = S("hat")
    b.score(h + 0.1, 0.4, right=(-0.20, 1.28, 0.20), right_way=(0.6, 0.8, 0.2), right_fist=0.5, see=(-1.0, 1.25, 2.2))
    b.score(h + 0.5, 0.35, right=(-0.16, 1.56, 0.02), lids=0.5).score(h + 0.95, 0, hat=1).score(h + 1.0, 0.35, right=(-0.22, 0.90, 0.30), lids=0.1)
    b.hold(lambda pic, a, t: props.foil_hat(pic, a.puppet, Place(a.palm("right").at(0.0, 0.10, -0.02) + (0.16, 0, 0), turn(0, 0, 10))), h + 0.02, h + 0.95)
    b.score(h + 1.2, 0.3, see=(-0.1, 1.2, 0.5))
    s.sound(h + 0.15, "foil", 1.0).sound(h + 0.9, "foil", 0.8)
    # The cake, as the cake sees it.
    oc = S("e2", -0.15)
    em.put(oc, (2.16, 0, -0.62), 90).score(oc, 0, hip=0.27, lean=52, see=(3.36, 0.40, -0.62), head=(0, -14, 0), left=(0.24, 0.30, 0.66), right=(-0.24, 0.30, 0.66), smile=0.6,
                                         brows=(0.4, 0), lids=0.2)
    em.score(M("e2", 0.62), 0.3, left=(0.22, 0.46, 0.74), left_way=(0.3, 0.3, 1), left_palm=(0, 1, 0)).score(M("e2", 0.8), 0.3, left_palm=(0, -1, 0))
    em.put(S("b6", -0.1), (2.10, 0, 0.78), -48).score(S("b6", -0.1), 0, hip=0.76, lean=0, left=None, right=None, head=(0, 0, 0))
    b.score(S("b6", 0.0), 0, hat=2).score(S("b6", 0.1), 0.2, lids=0.0, smile=-0.8)
    b.score(S("b7", -0.35), 0.3, see=cat, brows=(0.2, 0.9), lids=0.3, twist=-30)
    b.score(E("b7", 0.3), 0.4, see=(-0.1, 1.2, 0.5), twist=0, brows=(0.9, 0), lids=0.1)
    cat.score(S("b6", 0.3), 0.4, head=(18, -12, 6), gaze=(8, -8), lids=0.25)
    cat.score(E("b7", 0.1), 0.3, lids=0.75, head=(-30, 4, 0), gaze=(0, 0))
    ru.score(S("r3"), 0.3, left=(0.02, 1.16, 0.26), left_way=(-0.1, 1, 0.1), left_palm=(0.4, 0, 1), left_fist=0.9, left_point=1, lean=6)
    ru.score(E("r3", 0.3), 0.4, left=None, lean=0)
    mi.also.append(hop(S("m2", 0.1), 0.10, 0.40, 3))
    mi.score(S("m2"), 0.2, left=(0.20, 0.96, 0.05), right=(-0.20, 0.96, 0.05), left_way=(0.2, 1, 0), right_way=(-0.2, 1, 0), left_fist=0, right_fist=0)
    mi.score(E("m2", 0.3), 0.4, left=None, right=None)
    to.score(S("t3"), 0.3, left=(0.24, 1.05, 0.26), left_palm=(0, -1, 0.2), left_way=(0.4, 0.3, 1)).score(E("t3", 0.2), 0.4, left=None)
    g = S("gulp")
    b.score(g - 0.15, 0.2, see=(-0.9, 1.15, 2.4), lids=0.0, brows=(1.0, -0.8), smile=-0.9, head=(0, 0, 0)).score(g + 0.05, 0, hat=3)
    b.score(g + 0.45, 0.18, head=(0, -9, 0)).score(g + 0.65, 0.18, head=(0, 7, 0)).score(g + 0.9, 0.3, head=(0, 0, 0))
    b.also.append(tremble(g + 0.8, g + 1.9, 0.8))
    s.sound(g + 0.55, "gulp", 1.0).sound(g + 0.02, "foil", 0.9).sound(S("b6", -0.05), "foil", 0.7)
    whole = lambda: Camera((0.18, 1.25, 7.2), (0.18, 1.21, 0), 58)
    near = lambda: Camera((-1.25, 1.30, 2.55), (-0.56, 1.20, 0.55), 52, focus=(-0.62, 1.25, 0.6), lens=0.008)
    right = lambda: Camera((1.05, 1.35, 4.9), (1.30, 1.10, 0.4), 52, lens=0.006)
    c = s.shot(s.start, Camera((-0.9, 1.25, 4.4), (-0.72, 1.18, 0.4), 52), "cut")
    c.to(s.start + 1.0, 1.5, eye=(0.18, 1.25, 7.2), aim=(0.18, 1.21, 0), zoom=58)
    s.shot(S("b3", -0.1), near(), "cut")
    s.shot(S("e1", -0.15), whole(), "cut")
    s.shot(S("b4", -0.1), near(), "cut")
    s.shot(S("m1", -0.15), right(), "cut")
    s.shot(S("b5", -0.15), Camera((-1.05, 1.28, 2.1), (-0.60, 1.26, 0.55), 52, focus=(-0.62, 1.25, 0.6), lens=0.008), "cut")
    s.shot(oc, Camera((3.62, 0.47, -0.61), (2.9, 0.50, -0.62), 24, focus=(2.78, 0.5, -0.62), lens=0.004), "oven", only=("emil",))
    s.shot(S("b6", -0.1), Camera((-1.00, 1.22, 1.95), (-0.62, 1.30, 0.55), 56, focus=(-0.62, 1.25, 0.6), lens=0.008), "cut")
    s.shot(S("b7", -0.4), Camera((-0.30, 1.00, 2.75), (-0.94, 0.86, 0.5), 38, focus=(-0.9, 1.1, 0.6), lens=0.008), "cut")
    s.shot(S("r3", -0.15), whole(), "cut")
    s.shot(S("m2", -0.1), right(), "cut")
    s.shot(g - 0.2, Camera((-0.90, 1.30, 2.25), (-0.60, 1.36, 0.55), 56, focus=(-0.62, 1.25, 0.6), lens=0.008), "cut")
    return s


# ------------------------------------------------------------ 4. the spyhole
def spyhole_():
    s = Scene("spyhole")
    photos = photographs()
    s.sets["noir"] = lambda pic: (room_b(pic, photos, time=(19, 48, 5), blinds=14, monitor=False, lamp=False), noir(pic, 0.8, 2.0),
                                  pic.lamp((-3.2, 2.35, 1.3), (26, 26, 26), 0.03, aim=(-0.95, 0.9, -1.0), cone=(20, 27), shaft=0.5))
    s.sets["stairs"] = lambda pic: (stairs(pic, signs=False), pic.lamp((0.0, 1.5, 0.05), (0.8, 0.8, 0.8), 0.05),
                                    pic.look.update(ambient=(0.06,) * 3, tone=0.0, exposure=1.15, vignette=0.6, grain=0.045))
    roar, fall = S("m3"), S("fall")
    b = s.actor("broemmel", Broemmel(), (-1.35, 0, 0.45), 150, lean=8, hat=3, lids=0.1, brows=(0.8, -0.2), smile=-0.4, see=(-0.72, 1.45, -1.6),
                left=(0.24, 1.02, 0.28), right=(-0.20, 1.04, 0.28), left_way=(0, 0.6, 1), right_way=(0, 0.6, 1), left_fist=0.6, right_fist=0.6)
    b.walk(s.start + 0.15, s.start + 1.9, (-0.76, -1.16), step=0.24, yaw=178, sneak=True, lift=0.09)
    b.score(s.start + 1.8, 0.35, lean=15, left=("world", -0.50, 1.25, -1.53), right=("world", -1.02, 1.25, -1.53), left_palm=(0, 0, -1), right_palm=(0, 0, -1),
            left_way=(0.2, 1, 0.1), right_way=(-0.2, 1, 0.1), left_fist=0.1, right_fist=0.1)
    # He sits down, not quite of his own will.
    b.put(fall, (-0.95, 0, -0.62), 205)
    b.score(fall, 0, lean=-4, left=(0.52, 1.05, 0.15), right=(-0.52, 1.05, 0.15), lids=0.0, open=0.85, wide=0.3, smile=-0.4, see=(-0.72, 1.45, -1.6), brows=(1.0, -1))
    b.score(fall + 0.02, 0.30, hip=0.10, lean=-24, over=0.1, left=(0.40, 0.06, -0.30), right=(-0.40, 0.06, -0.30), left_palm=(0, 1, 0), right_palm=(0, 1, 0))
    b.seat += [(fall + 0.08, (0.12, 0.50, 0.15))]
    b.also.append(lambda p, t: self_kick(p, t, fall))
    b.score(fall + 0.55, 0.3, open=0.1).score(fall + 0.7, 0.4, lean=-8, see=(-1.3, 0.7, 0.6))
    b.also.append(tremble(fall + 0.3, s.end, 0.7))
    note("b10")
    b.place = ("noir",)
    m = s.actor("mia", Mia(), (0.02, 0.20, 1.25), 180, lids=0.0, brows=(0.9, 0.3), smile=0.7)
    m.place = ("stairs",)
    m.score(roar - 0.5, 0.35, left=(0.24, 0.72, 0.22), right=(-0.24, 0.72, 0.22), left_way=(0.1, 0.5, 1), right_way=(-0.1, 0.5, 1), left_palm=(0, 1, -0.5), right_palm=(0, 1, -0.5),
            left_fist=0.35, right_fist=0.35)
    m.also.append(lambda p, t: setattr(p, "at", (0.02 + 0.03 * math.sin(t * 9) * (t > roar), mix(-0.35, 0.28, ease((t - roar + 0.45) / 0.35)), mix(1.25, 0.43, ease((t - roar) / 0.25)))))
    s.shot(s.start, Camera((-1.30, 1.38, 1.45), (-0.98, 1.02, -0.9), 36, focus=(-0.9, 1.2, -1.0), lens=0.008).to(s.start + 0.3, 2.0, eye=(-1.45, 1.38, 0.95), zoom=42), "noir")
    c = Camera((0, 1.02, 0.06), (0, 0.98, 2.0), fish=1.25)
    s.shot(roar - 0.75, c, "stairs")
    s.shot(fall, Camera((-2.20, 0.52, -1.30), (-1.05, 0.46, -0.66), 30, focus=(-0.95, 0.6, -0.62), lens=0.006), "noir")
    s.shot(S("b10", -0.25), Camera((-1.80, 0.62, -1.24), (-1.00, 0.62, -0.66), 44, focus=(-0.95, 0.65, -0.6), lens=0.006), "noir")
    s.sound(roar - 0.15, "jump", 0.6).sound(fall + 0.22, "thud", 1.2).sound(fall + 0.3, "foil", 1.0)
    return s


def self_kick(p, t, t0):
    """Legs in the air, for a moment."""
    u = (t - t0 - 0.08) / 0.75
    if 0 <= u <= 1:
        h = 0.34 * math.sin(math.pi * u) * (1 - 0.3 * u)
        p.left_foot = (0.17, h, 0.50, 12, -40 * math.sin(math.pi * u))
        p.right_foot = (-0.17, 0.8 * h, 0.46, -12, -30 * math.sin(math.pi * u))


# ------------------------------------------------------------ 5. the address
def address_():
    s = Scene("address")
    photos = photographs()
    s.sets["noir"] = lambda pic: (room_b(pic, photos, time=(19, 50, 40), blinds=25, monitor=False), noir(pic))
    x, z = SEAT
    b = s.actor("broemmel", Broemmel(), (x, 0, z), 0, lean=15, hat=3, brows=(0.9, -0.5), smile=-0.5, lids=0.05, see=(-2.1, 0.78, 0.0), **TYPE)
    b.sit(-1e9, **SIT)
    b.also.append(tremble(s.start, E("b11"), 0.6))
    words = "Heute Abend, 20 Uhr. Sie holen mich. Kastanienweg 8, 2. Stock!!"
    done = S("b11") + 0.90 * (E("b11") - S("b11"))
    text = typing(s, b, words, S("b11", -0.1), done - 0.1, 7)
    log2 = LOG[1:] + (("Brömmel", words),)
    log3 = log2 + (("Adlerblick", "Wir kommen. Denen zeigen wir es."),)
    log4 = log3 + (("Wahrheitsritter", "Ich bringe Steine mit."),)
    monitor(s, lambda t: (LOG, text(t)) if t < done + 0.1 else (log2, "") if t < S("c2", -0.25) else (log3, "") if t < S("c3", -0.25) else (log4, ""))
    b.strokes.append((snap(done + 0.1), ("right", 0.17, 0.0)))
    s.sound(snap(done + 0.1), "enter", 1.4).sound(S("c2", -0.25), "ping").sound(S("c3", -0.25), "ping")
    b.score(done + 0.3, 0.4, see=(-2.5, 1.02, 0.1), lean=6, lids=0.15)
    b.score(M("c2", 0.6), 0.4, smile=0.1, brows=(0.4, 0.0))
    b.score(S("c3", 1.6), 0.35, smile=-0.2, brows=(0.9, -0.4), lids=0.02)
    b.score(S("b12", -0.1), 0.35, see=(-1.7, 1.15, 1.6), head=(0, 0, 8), lean=2)
    b.score(S("n11"), 0.5, see=(-1.70, 0.78, 0.02), head=(0, 0, 0), lids=0.3, brows=(0.3, -0.6))
    b.score(M("n11", 0.45), 0.5, see=(-0.1, 1.4, 0.0), lids=0.2)
    b.score(M("n11", 0.55), 0.4, left=(0.20, 0.86, 0.34), right=(-0.20, 0.86, 0.34), left_point=0, right_point=0, left_fist=0.4, right_fist=0.4)
    b.score(S("n12", -0.1), 0, hat=0).score(S("n12"), 0.3, see=(-1.0, 1.1, 1.4), brows=(0.3, 0.6), lids=0.3, lean=8)
    b.hold(lambda pic, a, t: props.torch(pic, a.puppet, a.palm("right"), 1.0 if t > S("n12", 0.75) else 0.0), S("n12", -0.1))
    b.score(S("n12"), 0.3, right=(-0.06, 0.98, 0.26), right_way=(0.25, 1, 0.25), right_palm=(0, 0, 1), right_fist=0.8)
    s.sound(S("n12", 0.75), "click", 1.0).sound(S("n12", 0.05), "foil", 0.8)
    cat = s.cat(tuple(SCREEN_AT.at(0, 0.425, 0.0)), 60, lids=0.4)
    cat.score(S("n11", 0.3), 0.3, gaze=(-10, 10), head=(-14, 12, 0))
    q = SCREEN_AT
    s.shot(s.start, Camera((-1.24, 1.42, 1.34), (-2.24, 1.20, -0.42), 40, focus=(x, 1.2, z + 0.2), lens=0.010, shake=0.6), "noir")
    s.shot(M("b11", 0.46), Camera(q.at(-0.14, 0.34, 0.98), q.at(0, 0.235, 0.15), 50, lens=0.004).to(M("b11", 0.46), 3, eye=q.at(-0.04, 0.28, 0.78)), "noir", without=("broemmel", "cat"))
    s.shot(S("c2", 0.9), Camera((-1.62, 1.14, 0.56), (-2.10, 1.24, -0.42), 62, focus=(x, 1.3, z + 0.2), lens=0.010), "noir", without=("cat",))
    s.shot(S("c3", -0.3), Camera(q.at(0.10, 0.30, 0.90), q.at(0, 0.235, 0.15), 50, lens=0.004).to(S("c3"), 2.4, eye=q.at(0.04, 0.26, 0.68)), "noir", without=("broemmel", "cat"))
    s.shot(S("b12", -0.35), Camera((-1.72, 1.16, 0.70), (-2.10, 1.26, -0.42), 66, focus=(x, 1.3, z + 0.2), lens=0.010), "noir", without=("cat",))
    s.shot(S("n11", -0.1), Camera((-1.02, 1.24, 1.02), (-2.02, 1.06, -0.36), 40, focus=(x, 1.2, z + 0.1), lens=0.010), "noir")
    s.shot(S("n12", -0.1), Camera((-2.05, 1.22, 1.05), (-2.10, 1.24, -0.42), 62, focus=(x, 1.3, z + 0.2), lens=0.010), "noir", without=("cat",))
    return s


# ------------------------------------------------------ 6. a grey man sneaks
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


def candles(s, places, n=9, k=1.0):
    """The candlestick in the window burns in these places."""
    def f(pic, t, place):
        if place in places:
            m = n(t) if callable(n) else n
            candlestick(pic, (WINDOW_R[0], WINDOW_R[1] - 0.625, 1.54), m, t=t, lamp=k)
    s.things.append(f)


def sneak_():
    s = Scene("sneak")
    s.sets["dusk"] = lambda pic: party_room(pic, 0.0, None)
    s.sets["light"] = lambda pic: party_room(pic, 1.0)
    candles(s, ("dusk", "light"))
    a = s.start
    creak = Track(5.0)
    creak.to(a + 0.25, 84, 1.3)
    b = s.actor("broemmel", grey(), (0.74, 0, -2.12), 0, lean=10, lids=0.12, brows=(0.7, -0.1), smile=-0.35,
                left=(0.24, 0.92, 0.22), left_way=(0.1, 0.4, 1), left_palm=(0, 1, 0), left_fist=0.15, right=(-0.16, 0.98, 0.34), right_way=(0, 0.02, 1), right_palm=(0, 1, 0), right_fist=0.9)
    b.walk(a + 1.1, a + 3.9, [(0.82, -1.45), (1.02, -0.50), (1.12, 0.52)], step=0.27, yaw=75, sneak=True, lift=0.10)
    # Where his torch points.
    spot = Track((0.9, 0.9, 0.2))
    spot.to(a + 1.2, (2.6, 1.2, -0.3), 0.9)
    spot.to(a + 2.3, (1.4, 0.3, 1.2), 0.8)
    spot.to(a + 3.3, (2.9, 1.5, 0.2), 0.8)
    def shine(pic, who, t):
        props.torch(pic, who.puppet, who.palm("right"), 1.0, spot.at(t))
        # What comes back from there falls on his face.
        face = who.stand(t)[0] + (0, 1.32, 0)
        d = spot.at(t) - face
        n = np.linalg.norm(d)
        pic.lamp(face + d * min(0.95, 0.6 * n) / max(n, 0.1), (0.80, 0.68, 0.50), 0.14)
    b.hold(shine)
    b.score(a + 0.5, 0.3, see=lambda t: spot.at(t))
    bench_at, sign_at = (2.15, 0.46, 0.60), (1.41, 1.72, -1.58)
    spot.to(S("b13", -0.5), bench_at, 0.45, 0.1)
    b.score(S("b13", -0.1), 0.3, right=(0.06, 1.02, 0.36), lean=14)
    b.score(E("b13", 0.2), 0.3, head=(0, 4, 12), brows=(0.9, -0.3))
    spot.to(S("b14", -0.35), (1.75, 0.46, 0.60), 0.3)
    b.score(E("b14", 0.1), 0.35, brows=(0.2, -0.7), head=(0, 0, 0))
    # The sign.
    t0 = S("b15")
    b.turn(t0 - 0.55, 168, 0.5)
    spot.to(t0 - 0.45, sign_at, 0.45, 0.15)
    spot.to(t0 + 0.25, (1.90, 1.72, -1.58), 0.3, 0.1)
    b.score(t0 - 0.5, 0.4, right=(-0.12, 1.04, 0.34), lean=4)
    b.score(M("b15", 0.45), 0.2, head=(0, 5, 0)).score(M("b15", 0.58), 0.2, head=(0, 0, 0)).score(M("b15", 0.74), 0.2, head=(0, 7, 0), lids=0.3).score(E("b15", 0.1), 0.5, head=(0, 3, -6), lids=0.5, brows=(0, -0.6))
    # One chip.
    c = S("chip")
    bowl = (TABLE[0] - 0.38, 0.83, TABLE[1] + 0.06)
    b.turn(c - 0.35, 118, 0.35)
    spot.to(c - 0.3, bowl, 0.3)
    b.score(c - 0.2, 0.3, see=bowl, lean=12, head=(0, 0, 0), lids=0.2, brows=(0.4, 0))
    b.score(c + 0.05, 0.3, left=("world", bowl[0] - 0.05, 0.96, bowl[2] + 0.02), left_way=(0.1, -0.7, 1), left_fist=0.35)
    b.hold(lambda pic, a_, t: props.chip(pic, a_.puppet, a_.palm("left"), 0.0 if t < c + 1.45 else 1.0), c + 0.42, E("b16", 0.1))
    b.score(c + 0.45, 0.35, left=(0.10, 1.14, 0.34), left_way=(-0.5, 0.6, 0.4), left_palm=(0.6, 0.3, 0.8), see=None, lean=4, left_fist=0.5)
    b.score(c + 0.45, 0.3, see=lambda t: b.stand(t)[0] + (0.42, 1.26, 0.18))
    b.score(c + 1.2, 0.22, left=(0.03, 1.17, 0.26), open=0.6)
    b.score(c + 1.45, 0.08, open=0.05).score(c + 1.5, 0.25, left=(0.16, 0.98, 0.30))
    s.sound(c + 1.45, "crunch", 1.2).sound(c + 1.72, "chew", 0.7).sound(c + 1.95, "chew", 0.6)
    b.score(c + 1.55, 0.3, see=(2.2, 1.5, 1.8), lids=0.45, brows=(0.1, 0.1))
    # The banner, letter by letter.
    d = S("banner")
    spot.to(d - 0.15, (0.95, 2.16, -1.49), 0.45)
    spot.to(d + 0.5, (1.6, 2.10, -1.49), 1.1)
    spot.to(S("b17", -0.05), (1.25, 2.13, -1.49), 0.35)
    spot.to(S("b17", 0.35), (3.25, 2.13, -1.49), max(E("b17") - S("b17") - 0.45, 0.5))
    b.turn(d - 0.1, 158, 0.5)
    b.score(d - 0.1, 0.4, see=lambda t: spot.at(t), lean=-4, right=(-0.10, 1.12, 0.33), lids=0.05, brows=(0.8, -0.3), left=None)
    spot.to(S("b18", -0.5), (2.55, 2.13, -1.49), 0.6)
    b.score(S("b18", -0.2), 0.5, brows=(0.8, -1.0), head=(0, 2, 8), lids=0.08)
    b.score(E("b18", 0.1), 0.6, right=(-0.18, 0.84, 0.30), right_way=(0, -0.5, 1))
    spot.to(E("b18", 0.1), (1.9, 0.0, -0.6), 0.6)
    # A little color, for the first time.
    def blush(pic, t, place):
        k = smooth(t, S("b18", 0.1), S("b18", 1.0))
        if k > 0 and place == "dusk":
            h = b.puppet.head
            for q in (-1, 1):
                pic.color(h.at(q * 0.095, -0.055, 0.14), 0.085, 0.07, 0.75 * k, group=1)
            pic.color(h.at(0, -0.03, 0.20), 0.075, 0.05, 0.9 * k, group=1)
    s.things.append(blush)
    # She has been there all the time.
    r = S("r4")
    ru = s.actor("ruth", Ruth(), (2.66, 0, -0.42), 0, lids=0.42, smile=0.12, brows=(0.1, 0.1), see=b, left=(0.13, 0.80, 0.30), right=(-0.10, 0.80, 0.32), left_way=(-1, 0.1, 0.5), right_way=(1, 0.1, 0.5),
                 left_palm=(0, 1, 0.2), right_palm=(0, 1, 0.2))
    ru.sit(-1e9, 0.52, 0.26, 0.10)
    ru.place = ("light",)
    k = s.cat((2.20, 0.47, -0.42), 4, lids=0.3, gaze=(-14, 0), head=(-20, 0, 0))
    k.place = ("light",)
    b.score(r - 0.02, 0.18, see=ru, lids=0.0, brows=(1.0, -0.9), lean=-8, left=(0.30, 1.02, 0.18), left_palm=(0, 0, 1), left_way=(0.1, 1, 0.1), left_fist=0)
    b.turn(r, 122, 0.3)
    s.sound(r - 0.1, "click", 1.3).sound(a + 0.3, "creak", 1.0)
    ru.score(r + 0.2, 0.3, left=(0.13, 0.80, 0.30), head=(0, 0, 4))
    s.things.append(lambda pic, t, place: door_r(pic, creak.at(t)) if place == "dusk" else None)
    s.shot(a, Camera((2.05, 1.18, 0.86), (0.84, 1.08, -1.5), 38, focus=(0.8, 1.2, -1.2), lens=0.006), "dusk")
    s.shot(a + 2.35, Camera((3.05, 1.12, 1.25), (1.20, 0.86, 0.0), 32, focus=(1.1, 1.0, 0.2), lens=0.006).to(a + 2.35, 2.6, eye=(2.8, 1.12, 1.30)), "dusk")
    s.shot(S("b13", -0.55), Camera((2.72, 1.02, 1.40), (1.56, 0.96, 0.42), 27, focus=(1.3, 1.1, 0.5), lens=0.005), "dusk")
    s.shot(t0 - 0.5, Camera((1.78, 1.46, 1.38), (1.52, 1.62, -1.58), 37, focus=(1.5, 1.7, -1.5), lens=0.006), "dusk")
    s.shot(M("b15", 0.40), Camera((1.10, 1.34, -0.72), (1.14, 1.28, 0.5), 42, focus=(1.1, 1.3, 0.5), lens=0.008), "dusk")
    s.shot(c - 0.1, Camera((2.20, 1.26, 0.96), (1.24, 1.20, 0.42), 36, focus=(1.2, 1.25, 0.45), lens=0.008), "dusk")
    s.shot(d, Camera((1.94, 1.36, 1.50), (2.04, 1.86, -1.5), 27, focus=(1.9, 2.0, -1.5), lens=0.003).to(S("b17"), 3.0, aim=(2.16, 1.88, -1.5)), "dusk")
    s.shot(S("b18", -0.45), Camera((1.42, 1.28, -0.62), (1.16, 1.31, 0.5), 50, focus=(1.14, 1.33, 0.5), lens=0.008).to(S("b18", -0.4), 2.6, zoom=58), "dusk")
    s.shot(r - 0.1, Camera((0.62, 1.52, 1.48), (2.05, 1.06, -0.45), 27, focus=(2.3, 1.0, -0.4), lens=0.004), "light")
    return s


# ------------------------------------------------------------------ 7. Ruth
def ruth_():
    s = Scene("ruth")
    s.sets["light"] = lambda pic: party_room(pic, 1.0)
    # At the window the candles should be seen, so the lamps are weaker.
    s.sets["window"] = lambda pic: (party_room(pic, 0.35), pic.lamp((0.9, 2.2, -0.9), (1.7, 1.2, 0.72), 0.15), pic.look.update(ambient=(0.035, 0.028, 0.028), haze=0.012))
    candles(s, ("light",))
    candles(s, ("window",), k=0.62)
    s.sets["noir"] = lambda pic: (room_b(pic, photographs(), time=(19, 57, 20), blinds=25, monitor=False, lamp=False), noir(pic, 0.5, 0.5))
    s.sets["1938"] = lambda pic: (pic.look.update(ambient=(0.03,) * 3, tone=0.0, exposure=1.1, vignette=0.6, grain=0.07, haze=0.01, mist=(0.004,) * 3, sky=(0.02,) * 3))
    s.sets["list"] = lambda pic: (pic.lamp((-0.9, 1.5, -0.6), (3.0,) * 3, 0.03), pic.lamp((1.2, 0.8, 0.8), (0.25,) * 3, 0.1),
                                  pic.look.update(ambient=(0.02,) * 3, tone=0.0, exposure=1.1, vignette=0.7, grain=0.07))
    b = s.actor("broemmel", grey(), (1.12, 0, 0.52), 122, lids=0.1, brows=(0.7, -0.5), smile=-0.2)
    r = s.actor("ruth", Ruth(), (2.66, 0, -0.42), 0, lids=0.40, smile=0.12, brows=(0.1, 0.1), left=(0.13, 0.80, 0.30), right=(-0.10, 0.80, 0.32), left_way=(-1, 0.1, 0.5), right_way=(1, 0.1, 0.5),
                left_palm=(0, 1, 0.2), right_palm=(0, 1, 0.2))
    b.score(-1e8, 0, see=r)
    r.score(-1e8, 0, see=b)
    r.sit(-1e9, 0.52, 0.26, 0.10)
    cat = s.cat((2.20, 0.47, -0.42), 4, lids=0.35, gaze=(-10, 0), head=(-16, 0, 0))
    b.place, r.place, cat.place = ("light", "window"), ("light", "window"), ("light",)
    # He does not know where to put his hands.
    b.score(s.start, 0.3, left=(0.10, 0.86, 0.24), right=(-0.08, 0.84, 0.25), left_way=(-1, 0.1, 0.3), right_way=(1, 0.1, 0.3), left_palm=(0, 0.4, 1), right_palm=(0, 0.4, 1), left_fist=0.5, right_fist=0.5)
    b.score(S("b19"), 0.25, right=(-0.34, 1.04, 0.12), right_way=(-1, 0.3, -0.6), right_fist=0.7, right_point=1).score(E("b19", 0.1), 0.4, right=(-0.08, 0.84, 0.25), right_point=0, right_way=(1, 0.1, 0.3))
    cat.score(S("r5", 0.9), 0.35, head=(24, 8, 0), gaze=(8, 0), lids=0.2).score(E("r5", 0.6), 0.5, head=(-16, 0, 0), lids=0.7)
    r.score(S("r5", 1.0), 0.3, right=(-0.34, 0.86, 0.10), right_way=(-1, -0.1, 0.1), right_palm=(0, 1, 0)).score(E("r5", 0.5), 0.5, right=(-0.10, 0.80, 0.32), right_way=(1, 0.1, 0.5))
    b.score(S("b20", -0.1), 0.35, brows=(0.9, -0.9), head=(0, 0, 7), lids=0.05)
    r.score(S("r6"), 0.3, head=(0, 0, -5), smile=0.2).score(M("r6", 0.6), 0.3, head=(0, 5, 4), lids=0.55, smile=-0.05)
    b.score(S("b21", -0.1), 0.3, head=(0, -4, 0), brows=(0.8, -0.6))
    r.score(S("r7", -0.2), 0.4, head=(0, 0, 0), smile=-0.15, lids=0.32, brows=(0.0, -0.1))
    r.score(M("r7", 0.35), 0.35, left=(0.24, 0.98, 0.26), left_way=(1, 0.6, 0.3), left_palm=(0.2, 1, -0.4), left_fist=0.15).score(M("r7", 0.62), 0.4, left=(0.13, 0.80, 0.30), left_way=(-1, 0.1, 0.5), left_palm=(0, 1, 0.2))
    b.score(S("b22", -0.5), 0.35, lids=0.0, brows=(1.0, -1.0), lean=-4, smile=-0.5)
    b.score(E("b22"), 0.6, see=(1.7, 0.35, 0.25), lids=0.45, head=(0, 6, 0), lean=6)
    r.score(S("r8"), 0.3, head=(0, 3, 0), lids=0.45)
    b.score(S("b23", -0.1), 0.4, see=r, lids=0.25, lean=3, head=(0, 8, 4))
    r.score(S("r9", -0.3), 0.5, lids=0.25, head=(0, -3, 0), lean=5, brows=(0.1, 0.35))
    r.score(M("r9", 0.28), 0.25, left=(0.10, 0.94, 0.34), left_way=(-0.2, 1, 0.4), left_palm=(0, 0, 1), left_fist=0.9, left_point=1)
    for q in (0.34, 0.46, 0.72, 0.86):
        r.score(M("r9", q), 0.12, left=(0.10, 0.90, 0.38)).score(M("r9", q) + 0.14, 0.16, left=(0.10, 0.95, 0.34))
    r.score(E("r9", 0.1), 0.4, left=(0.13, 0.80, 0.30), left_way=(-1, 0.1, 0.5), left_palm=(0, 1, 0.2), left_fist=0.25, left_point=0)
    r.score(S("r10"), 0.35, smile=0.55, lids=0.5, brows=(0.3, 0.0), head=(0, 0, 6), lean=0)
    b.score(S("r10", 0.6), 0.5, smile=0.0, brows=(0.6, -0.6))
    b.score(S("b24", -0.1), 0.4, head=(0, 2, 0), lids=0.15, brows=(0.7, -0.8))
    r.score(S("r11", -0.2), 0.5, smile=0.1, head=(0, 3, -4), lids=0.4)
    r.score(M("r11", 0.45), 0.5, see=(0.0, 1.25, 0.3)).score(E("r11", -0.5), 0.5, see=b)
    b.score(E("r11", 0.3), 0.6, see=(1.5, 0.5, 0.3), lids=0.5, head=(0, 6, 0)).score(S("b25", -0.3), 0.5, see=(2.05, 1.1, 1.55), lids=0.15, head=(0, 0, 0))
    # At the window.
    w = S("r12", -0.25)
    b.put(w, (1.42, 0, 1.06), 62).score(w, 0, see=(2.05, 1.18, 1.54), left=None, right=None, lean=4, brows=(0.6, -0.4), smile=-0.1, head=(0, 0, 0), lids=0.15)
    r.sit(w, None).put(w, (2.72, 0, 1.06), -62).score(w, 0, see=(2.05, 1.18, 1.54), left=None, right=(-0.06, 0.82, 0.22), right_way=(1, 0.2, 0.4), smile=0.25, lids=0.4, head=(0, 0, 0), lean=0)
    r.score(M("r12", 0.3), 0.5, see=b).score(M("r12", 0.72), 0.4, see=(2.05, 1.2, 1.54))
    t0 = S("b26")
    b.score(t0 - 0.7, 0.4, lean=16, right=(-0.10, 1.08, 0.36), right_way=(0.5, 0.6, 1), right_fist=0.85, right_point=1, right_palm=(0, 0, -1), lids=0.05)
    for i in range(5):
        b.score(t0 - 0.35 + 0.2 * i, 0.10, head=(6 - 3 * i, -3 * (i % 2), 0), right=(-0.10 + 0.05 * i, 1.08 - 0.02 * (i % 2), 0.36))
    b.score(t0 + 0.75, 0.3, see=r, head=(0, 0, 0), brows=(0.8, 0.1))
    r.score(S("r13", -0.1), 0.3, see=b, smile=0.3)
    r.score(S("r13"), 0.4, right=(-0.12, 1.00, 0.40), right_way=(-0.3, 0.5, 1), right_palm=(0, 0.3, -1), right_fist=0.85, right_point=1)
    b.score(E("b26", 0.2), 0.4, lean=5, right=None, right_point=0, see=(2.05, 1.30, 1.54), lids=0.25)
    r.score(M("r13", 0.55), 0.5, see=(2.05, 1.30, 1.54), right=(-0.06, 0.82, 0.22), right_way=(1, 0.2, 0.4), right_fist=0.3, right_point=0, smile=0.15)
    r.score(S("r14"), 0.6, lids=0.5, smile=-0.05, head=(0, 2, 0), brows=(0.3, -0.5))
    b.score(S("r14", 0.4), 0.6, see=r)
    b.score(S("r15", 0.3), 0.5, see=(2.05, 1.05, 1.54), lids=0.45, smile=-0.2)
    b.score(E("r15", 0.2), 0.5, lids=0.0, brows=(1.0, -1.0), see=(1.9, 1.1, 0.4), smile=-0.4)
    b.score(E("b27", 0.1), 0.8, lids=0.35, head=(0, 8, 0))
    r.score(S("r16", -0.2), 0.5, see=(2.05, 1.2, 1.54), lids=0.5)
    r.score(S("r17", -0.1), 0.6, see=b, lids=0.25, brows=(0.1, 0.0), head=(0, 0, 0), smile=-0.05)
    b.score(S("r17", 0.5), 0.6, see=r, lids=0.15, head=(0, 2, 0))
    # A voice through the wall.
    c = S("c4")
    wall = (0.0, 1.15, 0.2)
    b.score(c + 0.1, 0.25, see=wall, lids=0.0, brows=(1.0, -0.9), lean=0).score(c + 0.3, 0.4, twist=-24)
    r.score(c + 0.35, 0.35, see=wall, lids=0.2, brows=(0.4, 0.1))
    b.score(E("c4", 0.1), 0.4, smile=-0.9, head=(0, 4, 0)).score(E("c4", 0.9), 0.5, see=(1.5, 0.3, 0.9), twist=0, lids=0.35, lean=8)
    r.score(E("c4", 0.5), 0.6, see=b, brows=(0.7, -0.4), lids=0.08)
    b.score(S("r18", 0.8), 0.6, see=r, lids=0.15, brows=(0.9, -1.0))
    b.also.append(tremble(E("c4"), s.end, 0.6))
    s.sound(c - 0.3, "ping", 0.35)
    monitor(s, lambda t: (LOG[1:] + (("Brömmel", "Kastanienweg 8, 2. Stock!!"), ("Adlerblick", "Wir kommen. Denen zeigen wir es."), ("Wahrheitsritter", "Ich bringe Steine mit."),
                                     ("Adlerblick", "Sind gleich da. Danke für die Adresse.")), ""))
    # Her mother, in 1938.
    m0, m1 = M("r14", 0.48), E("r14", 0.55)
    mo = s.actor("mother", Neighbour("old_cloth", "hair_long", "skin_r", "bun", iris="iris_brown"), (0.34, -1.70, -0.66), -14, lids=0.45, smile=-0.25, brows=(0.4, -0.7))
    mo.place = ("1938",)
    lift = m0 + 1.35
    mo.score(m0 + 0.35, 0.8, see=(-0.2, -0.45, -0.22)).score(m0 - 1, 0, see=(0.3, -0.3, 3))
    mo.score(m0 + 0.55, 0.75, left=("world", 0.13, -0.58, -0.30), right=("world", -0.13, -0.58, -0.30), left_way=(-0.6, 0.5, 0.6), right_way=(0.6, 0.5, 0.6), left_palm=(1, 0, 0), right_palm=(-1, 0, 0), lean=14)
    mo.score(lift, 0.7, left=("world", 0.20, -0.36, -0.58), right=("world", -0.05, -0.36, -0.58), lean=2)
    lamp = Track(1.0)
    lamp.to(lift + 0.75, 0.0, 0.30)
    def old(pic, t, place):
        if place == "1938":
            old_window(pic, lamp.at(t))
            u = ease((t - lift) / 0.7)
            on = t < lift + 0.9
            candlestick(pic, (mix(0.0, 0.08, u), -0.75 + mix(0.0, 0.22, u), mix(-0.24, -0.52, u)), 9 if on else 0, t=t)
            snowfall(pic, t, ((-2, -2, 0.2), (2, 2.4, 2.6)), 90, (0.006, 0.012), 0.7, 9)
    s.things.append(old)
    # A page that did the rest.
    p0 = S("r15", -0.25)
    n = len(maps.LIST[3])
    write_ = lambda t: int(n * clamp((t - p0 - 0.15) / 1.75))
    under = lambda t: clamp((t - p0 - 2.05) / 0.55)
    PW, PH = 0.42, 0.29
    def nib(t):
        x, y = maps.pen_at(write_(t), under(t))
        return np.array([(x - 0.5) * PW, 0.006, (y - 0.5) * PH])
    def page(pic, t, place):
        if place == "list":
            box(pic, (-2, -0.06, -1.5), (2, 0, 1.5), "dark_oak")
            sheet("list", maps.who_lives_where(write_(t), round(under(t), 2)), (PW, PH))
            pic.thing(Place((0, 0.002, 0), turn(0, -90))).box((PW, PH, 0.003), "list")
            # A hand without a name.
            tip = nib(t) + np.array([0.0, 0.0, 0.0])
            w_ = tip + np.array([0.070, 0.060, 0.105])
            who = Neighbour("old_cloth", "hair_black", "skin_h")
            who.pic, who.pose, who.tone, who.group = pic, Pose(right_fist=0.6), 1.0, 0
            who.new = lambda place=None, **o: pic.thing(place, **o)
            hand_ = Place(w_, hand_frame(unit(tip - w_ + np.array([0, 0.030, 0])), np.array([0.25, 1, 0.3]), -1))
            who.hand(hand_, -1, 0.55, 0.0)
            who.arm(-1, w_ + np.array([0.30, 0.10, 0.42]), w_ + np.array([0.16, 0.03, 0.22]), w_ + np.array([0.008, 0.0, 0.014]), "old_cloth", cuff="shirt_b")
            g = pic.thing()
            g.limb(tip, tip + np.array([0.055, 0.125, 0.045]), 0.0015, 0.0058, "pen")
            g.limb(tip + np.array([0.022, 0.05, 0.018]), tip + np.array([0.062, 0.141, 0.051]), 0.0056, 0.0060, "pen", k=0.004)
    s.things.append(page)
    for k in range(int(n * 0.55)):
        s.sound(p0 + 0.15 + 1.75 * k / (n * 0.55), "scratch", 0.5 + 0.3 * (k % 3), pan=0.1)
    s.sound(p0 + 2.05, "stroke", 0.9)
    # And another door.
    q0 = M("r16", 0.30)
    swing = Track(3.0)
    swing.to(q0 + 0.35, 78, 1.0)
    s.sets["door38"] = lambda pic: (pic.lamp((-1.6, 2.4, 2.4), (0.9, 0.9, 0.9), 0.1), pic.look.update(ambient=(0.02,) * 3, tone=0.0, exposure=1.05, vignette=0.5, grain=0.07, haze=0.03, mist=(0.004,) * 3))
    h = s.actor("mother2", Neighbour("old_cloth", "hair_long", "skin_r", "bun"), (0.06, 0, 1.55), 180, lean=6, left=(0.10, 0.98, 0.26), right=(-0.10, 0.98, 0.26), left_way=(-0.7, 0.5, 0.5), right_way=(0.7, 0.5, 0.5))
    h.place = ("door38",)
    h.walk(q0 + 1.25, q0 + 3.4, (0.06, 0.34), step=0.30)
    g = s.actor("helper", Neighbour("old_cloth2", "hair_grey", "skin_s", "bun", iris="iris_blue"), (0.05, 0, -1.0), -6, lids=0.2, smile=0.2, brows=(0.4, -0.5), see=(0, 1.2, 1.0))
    g.place = ("door38",)
    g.score(q0 + 1.0, 0.4, right=(-0.34, 1.02, 0.30), right_way=(0.5, 0.8, 0.3), right_palm=(0, 0, -1), right_fist=0)
    for i in range(3):
        g.score(q0 + 1.3 + 0.44 * i, 0.2, right_way=(0.9, 0.5, -0.1)).score(q0 + 1.52 + 0.44 * i, 0.2, right_way=(0.3, 0.9, 0.4))
    def door38(pic, t, place):
        if place == "door38":
            old_door(pic, swing.at(t))
            pa = h.puppet.waist
            at = pa.at(0.0, 0.10, 0.22)
            candlestick(pic, at, 0, yaw=180 + h.stand(t)[1] * 0, k=0.9)
            # Warm light, in color, as far as it falls.
            k = smooth(swing.at(t), 5, 70)
            pic.color((0.1, 1.2, -1.2), 2.4 + 0.9 * k, 1.6, k)
    s.things.append(door38)
    s.sound(q0 + 0.4, "creak", 0.7)
    # Cuts.
    hers = lambda z=52, **o: Camera((1.62, 1.28, 1.42), (2.58, 1.12, -0.42), z, focus=(2.66, 1.2, -0.42), lens=0.009, **o)
    his = lambda z=52, **o: Camera((2.46, 1.30, -0.98), (1.18, 1.22, 0.50), z, focus=(1.14, 1.3, 0.5), lens=0.009, **o)
    both = lambda: Camera((1.92, 1.42, 1.50), (1.96, 1.18, -0.6), 25, lens=0.003)
    s.shot(s.start, his(44), "light")
    s.shot(S("r5", -0.1), hers(40), "light")
    s.shot(S("b20", -0.1), his(50), "light")
    s.shot(S("r6", -0.1), hers(46), "light")
    s.shot(S("b21", -0.1), his(54), "light")
    s.shot(S("r7", -0.15), hers(50).to(S("r7"), 4.5, eye=(1.74, 1.28, 1.16), zoom=56), "light")
    s.shot(S("b22", -0.3), his(64), "light")
    s.shot(S("r8", -0.1), hers(56), "light")
    s.shot(S("b23", -0.1), his(64), "light")
    s.shot(S("r9", -0.15), hers(50).to(S("r9", 0.3), E("r9") - S("r9") - 0.3, eye=(1.92, 1.27, 0.98), zoom=62), "light")
    s.shot(S("b24", -0.25), his(54), "light")
    s.shot(S("r11", -0.1), hers(52), "light")
    s.shot(E("r11", 0.25), his(60), "light")
    at_window = lambda: Camera((2.05, 1.36, -0.72), (2.07, 1.24, 1.5), 36, focus=(2.05, 1.2, 1.35), lens=0.005)
    s.shot(w, at_window().to(w, 5, eye=(2.05, 1.34, -0.46)), "window")
    s.shot(S("b26", -0.75), Camera((2.54, 1.34, 0.42), (1.68, 1.22, 1.24), 42, focus=(1.5, 1.3, 1.1), lens=0.006), "window")
    s.shot(S("r13", -0.15), Camera((1.62, 1.30, 0.44), (2.50, 1.16, 1.20), 46, focus=(2.6, 1.2, 1.1), lens=0.007), "window")
    s.shot(M("r13", 0.52), Camera((2.02, 1.27, 0.85), (2.05, 1.235, 1.54), 62, focus=(2.05, 1.25, 1.54), lens=0.012).to(M("r13", 0.52), 2.4, eye=(2.04, 1.27, 1.00)), "window")
    s.shot(S("r14", -0.2), Camera((1.56, 1.28, 0.50), (2.62, 1.18, 1.16), 60, focus=(2.66, 1.22, 1.06), lens=0.008), "window")
    s.shot(m0, Camera((-0.35, -0.38, 2.9), (0.02, -0.30, 0), 50, focus=(0, -0.3, -0.3), lens=0.006), "1938")
    s.shot(p0, Camera((-0.02, 0.38, 0.27), (0.022, 0.0, 0.026), 34, focus=(0.02, 0, 0.055), lens=0.005), "list")
    s.shot(E("r15", 0.35), Camera((2.42, 1.33, 0.40), (1.50, 1.30, 1.06), 52, focus=(1.46, 1.3, 1.05), lens=0.008), "window")
    s.shot(S("r16", -0.15), Camera((1.56, 1.28, 0.50), (2.62, 1.18, 1.16), 60, focus=(2.66, 1.22, 1.06), lens=0.008), "window")
    s.shot(q0, Camera((-1.80, 1.30, 3.3), (0.14, 1.06, 0), 38, lens=0.004), "door38")
    s.shot(S("r17", -0.2), Camera((1.62, 1.28, 0.56), (2.62, 1.20, 1.14), 62, focus=(2.66, 1.22, 1.06), lens=0.008).to(S("r17"), 3.4, zoom=70), "window")
    s.shot(c - 0.35, Camera((2.05, 1.34, -0.46), (2.05, 1.22, 1.5), 36, focus=(2.05, 1.2, 1.2), lens=0.005), "window")
    q = SCREEN_AT
    s.shot(c + 0.9, Camera(q.at(-0.35, 0.50, 1.9), q.at(0, 0.235, 0.15), 50, lens=0.004).to(c + 0.9, 3.0, eye=q.at(-0.06, 0.32, 0.88)), "noir")
    s.shot(E("c4", 0.05), Camera((0.66, 1.31, 1.50), (1.42, 1.29, 1.05), 40, focus=(1.36, 1.3, 1.07), lens=0.008), "window")
    s.shot(S("r18", -0.15), Camera((1.62, 1.28, 0.56), (2.62, 1.20, 1.14), 62, focus=(2.66, 1.22, 1.06), lens=0.008), "window")
    return s


wool("old_cloth", "#4a5568", scale=0.016)
wool("old_cloth2", "#6a4a3a", scale=0.016)


# --------------------------------------------------------------- 8. at eight
def dark_():
    s = Scene("dark")
    s.sets["light"] = lambda pic: party_room(pic, 1.0, None, crisps=False)
    s.sets["candle"] = lambda pic: (party_room(pic, 0.0), pic.lamp((1.2, 1.9, 0.6), (0.5, 0.42, 0.5), 0.2))
    candles(s, ("light",))
    candles(s, ("candle",), k=0.85)
    a = s.start
    st = S("strike")
    swing = Track(8.0)
    swing.to(a + 0.05, 84, 0.35, 0.1)
    s.things.append(lambda pic, t, place: door_r(pic, swing.at(t)) if place == "light" else None)
    b = s.actor("broemmel", grey(), (1.62, 0, 0.98), -150, lids=0.15, brows=(0.9, -1.0), smile=-0.6, lean=6)
    r = s.actor("ruth", Ruth(), (2.66, 0, 0.98), -128, lids=0.2, brows=(0.5, -0.4), smile=-0.15, right=(-0.06, 0.82, 0.22), right_way=(1, 0.2, 0.4))
    m = s.actor("mia", Mia(), (0.72, 0, -2.0), 8, lids=0.05, smile=1.0, brows=(0.8, 0))
    to = s.actor("tom", Tom(), (0.50, 0, -2.5), 10, lids=0.2, smile=0.7)
    e = s.actor("emil", Emil(), (0.95, 0, -2.75), 4, lids=0.2, smile=0.7, left=(0.15, 1.02, 0.34), right=(-0.15, 1.02, 0.34), left_way=(-0.4, 0, 1), right_way=(0.4, 0, 1), left_palm=(0, -1, 0), right_palm=(0, -1, 0))
    for q in (m, to, e):
        q.score(-1e8, 0, see=b)
    b.score(-1e8, 0, see=m)
    r.score(-1e8, 0, see=m)
    done = [False]
    e.hold(lambda pic, w, t: cake(pic, (w.palm("left").at(0, 0.05, 0) + w.palm("right").at(0, 0.05, 0)) / 2 + (0, 0.030, 0), 8, False), -1e9, S("e3", -0.3))
    m.walk(a + 0.02, a + 0.75, (1.18, -0.62), step=0.26, yaw=30)
    m.score(a + 0.05, 0.25, left=(0.22, 0.98, 0.04), right=(-0.22, 0.98, 0.04), left_way=(0.2, 1, 0), right_way=(-0.2, 1, 0), left_fist=0, right_fist=0)
    stop = M("m4", 0.36)
    m.score(stop + 0.05, 0.35, left=(0.18, 0.62, 0.14), right=(-0.18, 0.62, 0.14), smile=0.0, brows=(0.6, -0.3)).score(stop + 0.9, 0.4, left=None, right=None, smile=-0.35)
    to.walk(a + 0.25, a + 1.35, [(0.66, -1.5), (0.72, -0.98)], step=0.5, yaw=26)
    e.walk(a + 0.5, a + 1.7, [(0.74, -1.6), (0.80, -1.42)], step=0.45, yaw=22)
    to.score(stop + 0.3, 0.4, smile=0.0, brows=(0.3, -0.2))
    e.score(stop + 0.4, 0.4, smile=0.0, brows=(0.5, -0.2))
    # He says it.
    b.score(S("b28", -0.3), 0.5, see=(1.3, 0.2, -0.2), lids=0.5, head=(0, 8, 0))
    b.score(M("b28", 0.55), 0.4, see=m, lids=0.3)
    to.score(E("b28", 0.1), 0.5, brows=(0.0, 0.7), smile=-0.4, lids=0.25)
    e.score(E("b28", 0.1), 0.5, brows=(0.5, -0.7), smile=-0.4, lids=0.1)
    m.score(E("b28", 0.4), 0.4, see=to)
    e.put(S("e3", -0.3), (1.05, 0, -1.02), 30).score(S("e3", -0.3), 0, left=None, right=None)
    e.score(S("e3"), 0.3, lean=5)
    b.score(S("b29", -0.1), 0.3, see=e, lids=0.35).score(M("b29", 0.5), 0.4, see=(1.4, 0.1, 0.0), lids=0.55, head=(0, 10, 0))
    # What happened at the old flat.
    t4 = S("t4", -0.15)
    to.put(t4, (0.86, 0, -0.40), 52).score(t4, 0, see=(1.5, 1.2, 0.9), right=None, left=None)
    m.put(t4, (1.22, 0, -0.10), 46).score(t4, 0, see=(1.5, 1.2, 0.9), smile=-0.3, lids=0.15, brows=(0.6, -0.5))
    to.score(t4, 0, left=("world", 1.17, 0.74, -0.16), left_way=(0.4, -0.5, 1), left_palm=(0.3, 1, 0), left_fist=0.2)
    to.score(M("t4", 0.42), 0.6, see=m, lids=0.5, head=(0, 0, 0), brows=(0.2, 0.1))
    m.score(M("t4", 0.62), 0.5, see=to).score(E("t4", 0.1), 0.5, see=(1.4, 0.1, 0.6), lids=0.45, head=(0, 6, 0))
    to.score(E("t4", -0.2), 0.5, see=b, lids=0.25, brows=(0.0, 0.5))
    e4 = S("e4", -0.15)
    e.put(e4, (1.02, 0, -0.95), 40).score(e4, 0, right=(-0.19, 1.43, 0.16), right_way=(0.25, 1, 0.05), right_palm=(-1, 0, 0.2), right_fist=0.5, see=r, brows=(0.3, 0.4), lids=0.15)
    e.hold(lambda pic, w, t: props.phone(pic, w.puppet, w.palm("right")), e4, 1e9)
    for q, pos, yaw in ((b, (1.62, 0, 0.98), -150), (r, (2.66, 0, 0.98), -128)):
        q.still.append((0, 0))
    # Eight strokes, and after each a window goes dark.
    beat_ = (E("strike") - st - 0.6) / 8
    bells_ = [st + 0.35 + beat_ * i for i in range(8)]
    for i, t in enumerate(bells_):
        s.sound(t, "bell", 1.0)
    order = ["amara", "schulze", "tran", "yildiz", "paula", "mia", "ruth"]
    off = {n: bells_[i] + 0.10 for i, n in enumerate(order)}
    for n, t in off.items():
        s.sound(t, "switch", 0.6)
    def house(pic, t, place):
        if place != "house":
            return
        on = {n: 1.0 - smooth(t, q, q + 0.10) for n, q in off.items()}
        facade(pic, on)
        night(pic, 1.0)
        # With the last stroke the colors go as well.
        pic.look.update(tone=1.0 - 0.96 * smooth(t, bells_[6] - 0.1, bells_[7] + 0.5))
        wx, wy, _ = WINDOWS["ruth"]
        candlestick(pic, (wx, wy - SILL, -0.16), 9, t=t, k=1.2)
        pic.color((wx, wy - 0.45, -0.1), 0.62, 0.5, 1.0)
        if on["mia"] > 0:
            wx, wy, _ = WINDOWS["mia"]
            rainbow_lamp(pic, Place((wx, wy - SILL, -0.18)), on["mia"], 1.3)
        snowfall(pic, t, ((-10, 0, 0.3), (10, 15, 10)), 620)
    s.things.append(house)
    s.sets["house"] = lambda pic: None
    for name, make, at, kw in (("paula", "paula", inside("paula"), {}), ("mr_yildiz", "mr_yildiz", inside("yildiz", -0.30), {}), ("mrs_yildiz", "mrs_yildiz", inside("yildiz", 0.30), {}),
                               ("tran", "tran", inside("tran", 0.1), {}), ("schulze", "schulze", inside("schulze", -0.2), {}), ("amara", "amara", inside("amara", 0.15), {})):
        q = s.actor(name, NEIGHBOURS[make](), at, 0, smile=0.4, lids=0.25, **kw)
        q.place = ("house",)
        # Each of them turns to the switch.
        q.score(off[name.split("_")[-1] if "yildiz" in name else name] - 0.5, 0.35, left=(0.42, 1.16, 0.10), left_way=(1, 0.4, 0), yaw=0)
    for q in (b, r, m, to, e):
        q.place = ("light", "candle")
    # In the dark: a child, and a lamp that is off.
    d = S("m5", -0.6)
    m.put(d, (1.95, 0, -0.30), 16).sit(d, 0.50, 0.20, 0.07).score(d, 0, see=r, left=(0.17, 0.80, 0.22), right=(-0.17, 0.80, 0.22), left_way=(-0.5, 0.2, 1), right_way=(0.5, 0.2, 1), left_palm=(1, 0, 0), right_palm=(-1, 0, 0), left_fist=0.15, right_fist=0.15,
                                                       smile=-0.4, brows=(0.8, -1.0), lids=0.15, head=(0, 0, 0))
    m.also.append(lambda p, t: None if t < d else (setattr(p, "left_foot", (0.07, 0.16, 0.20, 8, 20)), setattr(p, "right_foot", (-0.07, 0.16, 0.20, -8, 20))))
    def lamp_off(pic, w, t):
        rainbow_lamp(pic, Place((1.95 + 0.07, 0.725, -0.30 + 0.26), turn(16)), 0.0, 0.92)
    m.hold(lamp_off, d, 1e9)
    to.put(d, (1.05, 0, -0.52), 60).score(d, 0, left=None, right=None, see=m, lids=0.5, brows=(0.3, -0.4))
    e.put(d, (0.62, 0, -0.95), 50).score(d, 0, see=m, brows=(0.5, -0.6))
    b.put(d, (1.42, 0, 1.06), 105).score(d, 0, see=m, lids=0.3, lean=4, smile=-0.5, left=None, right=None, head=(0, 0, 0))
    r.put(d, (2.72, 0, 1.06), -75).score(d, 0, see=m, lids=0.35, brows=(0.5, -0.7), smile=-0.2)
    m.score(E("m5", 0.5), 0.6, see=(1.95, 0.55, 0.0), lids=0.4, head=(0, 6, 0))
    b.score(E("m5", 0.4), 0.8, see=(2.05, 1.1, 1.54), lids=0.25)
    # Her hands, and his.
    g = S("reach")
    foot = (WINDOW_R[0], WINDOW_R[1] - 0.625, 1.54)
    r.score(g - 0.3, 0.6, see=(2.05, 1.1, 1.54), lids=0.5)
    r.score(g + 0.3, 0.9, right=("world", 2.19, 0.985, 1.42), right_way=(-0.75, 0.15, 0.5), right_palm=(0.2, 1, -0.5), right_fist=0.35, lean=10)
    b.score(S("b30", -0.75), 0.55, right=("world", 2.05, 1.04, 1.36), right_way=(0.9, 0.0, 0.35), right_palm=(0, 1, -0.2), right_fist=0.25, lean=16, lids=0.1, brows=(0.6, -0.3), smile=-0.1)
    r.score(S("b30", 0.3), 0.4, see=b, lids=0.15, brows=(0.7, -0.4))
    b.score(S("b31", -0.2), 0.4, see=r, brows=(0.8, -0.9))
    r.score(E("b31", 0.1), 0.7, right=(-0.06, 0.82, 0.22), lean=0, smile=0.1)
    b.score(E("b31", 0.1), 0.6, right=(-0.12, 0.80, 0.20), right_way=(0, -1, 0.2), lean=0)
    b.score(S("b32", -0.4), 0.5, see=(2.05, 1.30, 1.54), lids=0.2, brows=(0.3, 0.2), smile=0.0)
    b.score(E("b32", 0.1), 0.5, brows=(0.1, 0.8), lids=0.22, head=(0, -3, 0)).turn(E("b32", 0.35), 190, 0.5)
    b.score(E("b32", 0.35), 0.4, see=(0.7, 1.2, -1.6))
    s.sound(a + 0.05, "door", 1.0)
    # Cuts.
    s.shot(a, Camera((2.30, 1.30, 0.82), (0.92, 1.05, -1.05), 29, focus=(1.1, 0.8, -0.7), lens=0.005), "light")
    s.shot(S("b28", -0.25), Camera((0.95, 1.30, -0.80), (1.78, 1.16, 0.95), 42, focus=(1.62, 1.25, 0.95), lens=0.007), "light")
    s.shot(S("e3", -0.12), Camera((1.86, 1.42, 0.78), (0.90, 1.36, -0.8), 34, focus=(1.0, 1.4, -0.9), lens=0.006), "light", without=("mia", "broemmel"))
    s.shot(S("b29", -0.1), Camera((0.98, 1.28, -0.35), (1.70, 1.22, 0.95), 56, focus=(1.62, 1.25, 0.95), lens=0.008), "light")
    s.shot(t4, Camera((2.25, 1.26, 1.20), (1.00, 1.06, -0.30), 28, focus=(0.95, 1.3, -0.35), lens=0.006).to(t4 + 0.3, E("t4") - t4, eye=(2.02, 1.24, 0.92), zoom=30), "light", without=("emil", "broemmel", "ruth"))
    s.shot(e4, Camera((1.72, 1.42, 0.30), (1.02, 1.42, -0.9), 46, focus=(1.0, 1.5, -0.92), lens=0.007), "light", without=("tom", "mia"))
    s.shot(st, Camera((0.0, 6.3, 31), (0.0, 7.0, 0), 47).to(st, E("n13") - st, eye=(0.9, 7.2, 24), aim=(0.7, 7.3, 0)), "house")
    s.shot(d, Camera((2.52, 1.05, 1.15), (1.92, 0.78, -0.3), 46, focus=(1.95, 0.85, -0.25), lens=0.008).to(d, 4.5, eye=(2.36, 1.00, 0.86)), "candle")
    s.shot(g - 0.1, Camera((2.02, 1.24, 0.52), (2.06, 1.13, 1.54), 43, focus=(2.1, 1.0, 1.45), lens=0.007), "candle")
    s.shot(S("b31", -0.35), Camera((2.05, 1.36, -0.62), (2.06, 1.22, 1.5), 38, focus=(2.05, 1.2, 1.1), lens=0.005), "candle", without=("mia",))
    s.shot(S("b32", -0.45), Camera((2.36, 1.32, 0.30), (1.54, 1.27, 1.06), 52, focus=(1.46, 1.3, 1.05), lens=0.008), "candle")
    return s


SCENES = dict(street=street_, room=room_, wall=wall_, spyhole=spyhole_, address=address_, sneak=sneak_, ruth=ruth_, dark=dark_)


# ------------------------------------------------------------------- main
def write(scene, path, pictures):
    n = 0
    with open(path, "wb") as f:
        for shot, k, pose, t, hold in pictures:
            scene.draw(shot, pose, t).write(f, hold)
            n += 1
    STUFF.save(path.replace(".bin", ".maps"))
    return n


def main(what, *a):
    if what == "list":
        for name, make in SCENES.items():
            s = make()
            print(f"{name}: {s.start:.1f} .. {s.end:.1f}")
            shots = sorted(s.shots, key=lambda q: q["t"])
            for q, r in zip(shots, shots[1:] + [dict(t=s.end)]):
                print(f"   {q['name']:12} {q['t']:7.2f}  {r['t'] - q['t']:5.2f} s  {q['place']}")
    elif what == "stills":
        out, name, *rest = a
        s = SCENES[name]()
        shots = sorted(s.shots, key=lambda q: q["t"])
        rows, info = [], []
        if rest and ":" in rest[0]:
            # first:last:step in seconds
            t0, t1, d = map(float, rest[0].split(":"))
            t = t0
            while t < t1:
                shot = [q for q in shots if q["t"] <= t + 1e-6][-1]
                rows.append((shot, 0, snap(t), t, 1))
                info.append(f"{shot['name']} {t:.2f}")
                t += d
        else:
            for q, r in zip(shots, shots[1:] + [dict(t=s.end)]):
                if not rest or q["name"] in rest:
                    t = (q["t"] + r["t"]) / 2
                    rows.append((q, 0, snap(t), t, 1))
                    info.append(f"{q['name']} {t:.2f}")
        write(s, out, rows)
        open(out.replace(".bin", ".txt"), "w").write("\n".join(info))
        print(len(rows), "pictures")
    elif what == "part":
        out, name, first, last = a[:4]
        s = SCENES[name]()
        print(write(s, out, s.pictures(int(first), int(last), int(a[4]) if len(a) > 4 else 1)), "pictures")


if __name__ == "__main__":
    main(*sys.argv[1:])
