"""The director: who stands where, what they do on which beat, and what the
camera sees.

    film.py list                          the shots and their times
    film.py stills OUT [SHOT ...|a:b:d]   one picture of every shot, or one every d seconds
    film.py part OUT SCENE FIRST LAST     film frames for the renderer
"""

import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "eight"))

import numpy as np

import hall as H
import inside as I
import people
import score
import song
from people import CLASS, Professor, Student
from puppets import Pose
from score import BEAT, LINE, LOUD, ease as soft, section, word
from song import BAR, EIGHTH, START, at
from stage import *

P = H.P
SHOW = ("riff", "chorus1", "break", "chorus2", "solo", "chorus3", "tag", "end")


def say(i):
    """When a line starts."""
    return LINE[i].start


def near(t):
    """1 on the beat, 0 between two."""
    x = (score.beat(t) + 0.5) % 1.0 - 0.5
    return math.exp(-(x / 0.2) ** 2)


def loud(t):
    """How much of a concert it is: 0 neon tubes, 1 spotlights."""
    s = section(t)
    if s == "lab":
        return 0.12 + 0.88 * smooth(t, at("lab", 48) - 0.25, at("lab", 48) + 0.05)
    return dict(opening=0.0, outro=0.0, verse1=0.30, pre1=0.45, verse2=0.35, pre2=0.55).get(s, 0.08 if s == "class" else 1.0)


def plus(t):
    """The color of the light is the sign of the base-collector voltage: blue
    is minus, red is plus."""
    return soft((score.state(t)[4] + 0.10) / 0.30)


# ------------------------------------------------------------ movements
ENERGY = dict(opening=0.0, riff=0.9, verse1=0.45, pre1=0.6, chorus1=0.9, verse2=0.55, pre2=0.75, chorus2=1.0, lab=0.35, solo=0.9, chorus3=1.1, tag=1.1, end=0.3, outro=0.0)
ENERGY["break"], ENERGY["class"] = 1.0, 0.45


def energy(t):
    s = section(t)
    if s == "lab" and t > at("lab", 48) - 0.1:
        return 0.9
    return ENERGY[s]


def groove(a):
    """What a guitarist does while he plays. Sets his hands, too."""
    p = a.puppet

    def f(q, t):
        b, k, n = score.beat(t), energy(t), near(t)
        big = k > 0.8
        q.hip -= 0.035 * k * n
        q.side += 3.5 * k * math.sin(math.pi * b)
        q.twist += 7 * k * math.sin(math.pi * b / 2)
        h = q.head
        q.head = (h[0], h[1] + (17 if big else 8) * k * (n - 0.35), h[2] - 3 * k * math.sin(math.pi * b))
        # The hair is late.
        x = (b - 0.22) % 1.0
        swing = math.sin(math.tau * x)
        p.blow = (-0.07 * k * math.sin(math.pi * (b - 0.35)), 0.07 * k * max(swing, 0), (0.10 if big else 0.05) * k * swing)
        p.strum, p.neck_at = score.stroke(t), score.fret(t)
        p.light = "led_on" if score.sign(t) >= 0 else "led_blue"
    return f


def spin(t0, dur=0.46, turns=1.0, high=0.13):
    """Around himself, in the air."""
    def f(q, t):
        u = (t - t0) / dur
        if 0 < u < 1:
            q.yaw += 360 * turns * soft(u)
            q.at = (q.at[0], q.at[1] + high * 4 * u * (1 - u), q.at[2])
            q.hip -= 0.04 * (1 - 4 * u * (1 - u))
        elif u >= 1:
            q.yaw += 360 * (turns % 1.0)
    return f


def stance(t0, t1, wide=0.09, one=0.0):
    """Feet apart, one in front of the other."""
    def f(q, t):
        if t0 <= t < t1:
            (x, y, z, w), (u, v, r, s) = q.left_foot, q.right_foot
            q.left_foot, q.right_foot = (x + wide, y, z + one, w + 12), (u - wide, v, r - one, s - 12)
            q.hip -= 0.035 * (wide / 0.09)
    return f


def windmill(a, t0, turns=1):
    """The great blow: the arm comes round from above."""
    d = 0.62

    def hand(t):
        u = clamp((t - t0) / d + 1)
        q = math.tau * turns * (u - 1)
        c = (-0.235, a.height - a.puppet.body.head[1] * 2 - 0.10, 0.10)
        return np.array([c[0] - 0.10, c[1] + 0.40 * math.cos(q + 2.5), c[2] + 0.40 * math.sin(q + 2.5)])
    a.score(t0 - d, 0.12, right=hand, pick=0.0)
    a.score(t0 - 0.06, 0.08, right=None, pick=1.0)


# ---------------------------------------------------------- the students
ROWS = (("lena", "minh", "aylin", "kwame"), ("jonas", "sofia", "paul", "nele"), ("omar", "ida", "tim", "amina"))
DESK_Y, SIT = 0.70, 0.50


class Group:
    """Twelve students who mostly do the same, but not quite."""

    def __init__(self, s, place):
        look = dict(CLASS)
        self.all = []
        for k, row in enumerate(ROWS):
            z, y = H.ROWS[k]
            for i, n in enumerate(row):
                a = s.actor(n, Student(**look[n]), (H.SEATS[i], y, z + 0.06), 180, see=(0, 1.35, 1.5), lids=0.25)
                a.place, a.number, a.row = place, 4 * k + i, k
                a.sit(-1e9, SIT, 0.24, 0.11)
                a.score(-1e9, 0, phone=0.0, blow=(0, 0, 0))
                a.up = []
                a.also.append(self.move(a))
                self.all.append(a)

    def __getitem__(self, name):
        return next(a for a in self.all if a.name == name)

    def stands(self, a, t):
        v = False
        for t0, yes in a.up:
            if t >= t0:
                v = yes
        return v

    def rise(self, t, yes=True, some=None):
        for a in self.all:
            if some is None or a.name in some:
                # One after the other, within a fifth of a second.
                q = snap(t + 0.05 * (a.number * 7 % 4))
                a.sit(q, None if yes else SIT, 0.24, 0.11)
                a.up.append((q, yes))
        return self

    def low(self, a, t):
        return 0.0 if self.stands(a, t) else SIT - a.puppet.body.hip

    def move(self, a):
        late = 0.05 * ((a.number * 5) % 4)

        def f(q, t):
            if t < START["riff"] or t > song.END:
                return
            b, k = score.beat(t - late * 0.5), energy(t)
            n = near(t - late * 0.5)
            q.side += 4.5 * k * math.sin(math.pi * b)
            h = q.head
            q.head = (h[0], h[1] + 9 * k * (n - 0.4), h[2] - 4 * k * math.sin(math.pi * b))
            if self.stands(a, t) and k > 0.8:
                j = abs(math.sin(math.pi * (b - 0.08)))
                q.at = (q.at[0], q.at[1] + 0.085 * k * j, q.at[2])
                q.hip -= 0.04 * (1 - j)
                a.puppet.blow = (-0.03 * math.sin(math.pi * b), 0.06 * (1 - j) * k, 0.02)
            else:
                q.hip -= 0.012 * k * n
        return f

    # Gestures; points are measured from the shoulders.
    def reach(self, a, x, y, z):
        """A hand, left is +x; higher by what the shoulder is higher."""
        b = a.puppet.body
        top = b.hip + b.waist + b.chest - 0.055
        return lambda t: np.array([x(t) if callable(x) else x, top + self.low(a, t) + (y(t) if callable(y) else y), z(t) if callable(z) else z])

    def pose(self, t, kind, dur=0.18, some=None, late=True):
        for a in self.all:
            if some is not None and a.name not in some:
                continue
            q = t + (0.03 * ((a.number * 3) % 4) if late else 0)
            m = 1 if a.number % 2 else -1
            sw = lambda t, d=m: math.sin(math.pi * score.beat(t))
            R = lambda x, y, z: self.reach(a, x, y, z)
            free = dict(left_way=(0, 0.25, 1), right_way=(0, 0.25, 1), left_palm=(0, 1, 0), right_palm=(0, 1, 0), left_fist=0.15, right_fist=0.15, left_elbow=(0.7, -0.6, -0.3), right_elbow=(-0.7, -0.6, -0.3),
                        left_point=0.0, right_point=0.0, long=1.0)
            if kind == "desk":
                y = (lambda t: DESK_Y - (a.puppet.body.hip + a.puppet.body.waist + a.puppet.body.chest - 0.055) - self.low(a, t) + 0.01)
                o = {**free, "left": R(0.13, y, 0.34), "right": R(-0.13, y, 0.34), "left_way": (-0.45, 0, 1), "right_way": (0.45, 0, 1)}
            elif kind == "knock":                       # how students in Germany applaud
                top = DESK_Y - (a.puppet.body.hip + a.puppet.body.waist + a.puppet.body.chest - 0.055) + 0.035
                own = 5.2 + 1.3 * ((a.number * 7) % 5) / 4, (a.number * 11) % 7 / 7
                y = lambda t, d: top - self.low(a, t) + 0.085 * max(0.0, math.sin(2 * math.pi * (own[0] * t + own[1] + 0.5 * d))) ** 0.7
                o = {**free, "left": R(0.15, lambda t: y(t, 0), 0.33), "right": R(-0.15, lambda t: y(t, 1), 0.33), "left_way": (-0.25, -0.15, 1), "right_way": (0.25, -0.15, 1),
                     "left_fist": 1.0, "right_fist": 1.0, "left_elbow": (1, -0.2, -0.2), "right_elbow": (-1, -0.2, -0.2)}
            elif kind == "wave":
                o = {**free, "left": R(lambda t: 0.30 + 0.11 * sw(t), lambda t: 0.44 + 0.02 * abs(sw(t)), 0.10), "right": R(lambda t: -0.30 + 0.11 * sw(t), lambda t: 0.44 + 0.02 * abs(sw(t)), 0.10),
                     "left_way": (0.1, 1, 0.1), "right_way": (-0.1, 1, 0.1), "left_palm": (0, 0.1, -1), "right_palm": (0, 0.1, -1), "left_elbow": (1, -0.3, 0), "right_elbow": (-1, -0.3, 0), "long": 1.06}
            elif kind == "fists":
                o = {**free, "left": R(0.24, lambda t: 0.30 + 0.16 * near(t), 0.20), "right": R(-0.24, lambda t: 0.30 + 0.16 * near(t), 0.20), "left_way": (0, 1, 0.1), "right_way": (0, 1, 0.1),
                     "left_palm": (0, 0.1, -1), "right_palm": (0, 0.1, -1), "left_fist": 1.0, "right_fist": 1.0, "left_elbow": (1, -0.6, 0), "right_elbow": (-1, -0.6, 0)}
            elif kind == "yes":                         # it conducts: straight ahead
                o = {**free, "left": R(0.25, 0.05, 0.42), "right": R(-0.25, 0.05, 0.42), "left_way": (0.05, 0.15, 1), "right_way": (-0.05, 0.15, 1), "left_palm": (0, 1, -0.3), "right_palm": (0, 1, -0.3),
                     "left_fist": 0.9, "right_fist": 0.9, "left_point": 1.0, "right_point": 1.0}
            elif kind == "no":                          # it blocks: arms crossed
                o = {**free, "left": R(-0.13, 0.10, 0.27), "right": R(0.13, 0.10, 0.33), "left_way": (-0.55, 1, 0), "right_way": (0.55, 1, 0), "left_palm": (0, 0, 1), "right_palm": (0, 0, 1),
                     "left_fist": 1.0, "right_fist": 1.0, "left_elbow": (1, -0.8, 0), "right_elbow": (-1, -0.8, 0)}
            elif kind == "minus":
                o = {**free, "left": R(0.03, -0.03, 0.30), "right": R(-0.03, -0.03, 0.30), "left_way": (-1, 0, 0), "right_way": (1, 0, 0), "left_palm": (0, 0, 1), "right_palm": (0, 0, 1),
                     "left_fist": 0.05, "right_fist": 0.05, "left_elbow": (1, 0.10, -0.1), "right_elbow": (-1, 0.10, -0.1)}
            elif kind == "null":                        # a ring around the head, not through it
                y = 0.60 if a.puppet.style == "crest" else 0.545
                o = {**free, "left": R(0.085, y, 0.07), "right": R(-0.085, y, 0.07), "left_way": (-1, 0.15, 0), "right_way": (1, 0.15, 0), "left_palm": (0, 1, 0), "right_palm": (0, 1, 0),
                     "left_fist": 0.15, "right_fist": 0.15, "left_elbow": (1, 0.05, 0), "right_elbow": (-1, 0.05, 0), "long": 1.3 + 2 * (y - 0.545)}
            elif kind == "wide":
                o = {**free, "left": R(0.33, 0.20, 0.24), "right": R(-0.33, 0.20, 0.24), "left_way": (0.3, 1, 0.2), "right_way": (-0.3, 1, 0.2), "left_palm": (0, 0, 1), "right_palm": (0, 0, 1),
                     "left_elbow": (1, -0.6, 0), "right_elbow": (-1, -0.6, 0)}
            elif kind == "plus":                        # the whole body is the sign, up to the hands of the neighbours
                o = {**free, "left": R(0.55, 0.0, 0.06), "right": R(-0.55, 0.0, 0.06), "left_way": (1, 0.03, 0), "right_way": (-1, 0.03, 0), "left_palm": (0, 0, -1), "right_palm": (0, 0, -1),
                     "left_fist": 0.0, "right_fist": 0.0, "left_elbow": (0, -1, -0.3), "right_elbow": (0, -1, -0.3), "long": 0.82}
            elif kind == "clap":
                def side(d):
                    # Together on the third beat of every half bar.
                    def g(t, d=d):
                        e = ((t - START["class"]) / EIGHTH) % 4.0
                        apart = clamp(abs(e - 2.0) / 0.75)
                        return d * (0.022 + 0.16 * apart)
                    return g
                o = {**free, "left": R(side(1), 0.0, 0.32), "right": R(side(-1), 0.0, 0.32), "left_way": (-0.1, 0.9, 0.5), "right_way": (0.1, 0.9, 0.5), "left_palm": (1, 0, 0), "right_palm": (-1, 0, 0),
                     "left_fist": 0.02, "right_fist": 0.02, "left_elbow": (1, -0.5, 0), "right_elbow": (-1, -0.5, 0)}
            elif kind == "phone":
                o = {**free, "left": R(lambda t: 0.29 + 0.12 * math.sin(math.pi * score.beat(t) / 2), 0.43, 0.14), "right": None, "left_way": (0, 1, 0.05), "left_palm": (0, 0, -1), "left_fist": 0.5,
                     "left_elbow": (1, -0.3, 0)}
            else:
                o = dict(left=None, right=None)
            a.score(q, dur, **o)
        return self

    def face(self, t, dur=0.2, some=None, **o):
        for a in self.all:
            if some is None or a.name in some:
                a.score(t + 0.03 * ((a.number * 3) % 4), dur, **o)
        return self

    def whirl(self, a_, b_):
        """"Um! Um!": away, and back again. Who sits throws the arms instead."""
        for a in self.all:
            def f(q, t, a=a):
                if not self.stands(a, t):
                    return
                for k, t0 in enumerate((a_, b_)):
                    u = (t - t0 + 0.06) / 0.20
                    if u > 0:
                        v = min(u, 1)
                        if k == 0 and t < b_ - 0.06 or k == 1:
                            q.yaw += 180 * soft(v) + 180 * k
                        if u < 1:
                            q.at = (q.at[0], q.at[1] + 0.10 * 4 * v * (1 - v), q.at[2])
                    if k == 1 and t > b_ + 0.3:
                        q.yaw -= 360
            a.also.append(f)
        return self


# -------------------------------------------------------------- the light
BLUE, RED, WARM = vec(0.10, 0.32, 1.0), vec(1.0, 0.13, 0.05), vec(1.0, 0.86, 0.68)


def lights(pic, t, place, who):
    k = loud(t)
    c = BLUE + (RED - BLUE) * plus(t)
    # Red light hardly pulses with the beat: that would be a flash for the eye.
    beat = 1 - (0.28 - 0.18 * plus(t)) * (1 - near(t)) if k > 0.9 else 1.0
    full = max(0.0, 1 - 1.15 * k)
    front = place.startswith(("stage", "hall", "show"))
    people_ = place.startswith(("hall", "class"))
    if section(t) == "class":
        full = 0.04
        pic.lamp((0.0, 3.6, 7.6), (6, 12, 27), 0.4)
        pic.lamp((-2.6, 3.0, 2.2), (4, 7, 13), 0.4)
        if people_:
            pic.lamp((-0.2, 1.75, 3.55), (2.6, 2.7, 3.0), 0.5)
            pic.lamp((0.6, 2.05, 4.7), (2.4, 2.5, 2.8), 0.5)
    if full > 0.02:
        pic.lamp((-1.7, 3.75, 3.3), tuple(18 * full * v for v in (1, 0.99, 0.96)), 0.3)
        pic.lamp((1.7, 3.75, 3.3), tuple(18 * full * v for v in (1, 0.99, 0.96)), 0.3)
        if people_:
            pic.lamp((0, 3.75, 6.2), tuple(15 * full * v for v in (1, 0.99, 0.96)), 0.3)
    at_ = who.stand(t)[0]
    chest = at_ + (0, 1.05, 0)
    if k > 0.05 or section(t) == "class":
        if front:
            # Follow spot, colored light from behind, and beams that swing.
            pic.lamp((1.3, 3.5, 5.2), tuple(42 * min(k + 0.35, 1) * v for v in WARM), 0.12, aim=chest, cone=(13, 19))
            pic.lamp(tuple(at_ + (-1.5, 2.7, -0.95)), tuple(26 * k * beat * c + 1.0), 0.15)
            if k > 0.9:
                b = score.beat(t)
                for i, (x, z) in enumerate(H.SPOTS):
                    a = vec(x * 0.35 + 1.1 * math.sin(math.pi * b / 4 + i * 1.9), 0.1, 1.9 + 0.9 * math.cos(math.pi * b / 4 + i * 2.6))
                    col = c if i % 2 == 0 else 0.55 * c + 0.45 * vec(1, 1, 1) * 0.6
                    p = H.spot(pic, x, a, col, 1.0, "beam_r" if plus(t) > 0.5 else "beam_b")
                    pic.lamp(tuple(p), tuple(85 * beat * col), 0.05, aim=a, cone=(6.5, 9.5), shaft=1.0)
            pic.lamp((0, 3.3, 1.6), tuple(3.2 * k * vec(0.9, 0.95, 1.0) + 1.5 * c * k), 0.4)       # the board stays readable
        if people_ and (k > 0.25):
            pic.lamp((0.0, 3.4, 1.2), tuple(24 * k * beat * (0.7 * c + 0.3)), 0.3)
            pic.lamp((-2.4, 3.3, 2.6), tuple(16 * k * WARM), 0.2)
    dim = 0.012 + 0.125 * full
    tint = (1 - k) * vec(1, 1, 1.02) + k * (0.6 * c + 0.5)
    pic.look.update(ambient=tuple(dim * tint + 0.010 * k * c), haze=0.004 + 0.030 * k, mist=tuple(0.005 * k * c + 0.001), exposure=1.08, vignette=0.25 + 0.1 * k, grain=0.012, bloom=0.05 + 0.05 * k,
                    sky=(0, 0, 0), zenith=(0, 0, 0))


def reading_light(pic, much):
    """A little lamp for who looks at the needle."""
    pic.lamp((1.35, 1.60, 2.1), tuple(much * WARM), 0.12, aim=(1.95, 1.0, 0.98), cone=(16, 26))


H.stuff("beam_b", a="#4a9cff", glow=14.0)
H.stuff("beam_r", a="#ff4a24", glow=14.0)


# ------------------------------------------------------ signs in the air
def neon_sign(pic, kind, p, h=0.62, mat="neon", r=0.028):
    """A minus, a zero or a plus made of light."""
    t = pic.thing(p)
    if kind == "minus":
        t.limb((-h * 0.34, 0, 0), (h * 0.34, 0, 0), r, r, mat)
    elif kind == "plus":
        t.limb((-h * 0.34, 0, 0), (h * 0.34, 0, 0), r, r, mat)
        t.limb((0, -h * 0.34, 0), (0, h * 0.34, 0), r, r, mat)
    else:
        q = h * 0.26
        t.arc(q, r, 92, mat, (0, h * 0.20, 0))
        t.arc(q, r, 92, mat, (0, -h * 0.20, 0), rot=turn(0, 0, 180))
        for s in (1, -1):
            t.limb((s * q, h * 0.20, 0), (s * q, -h * 0.20, 0), r, r, mat)


def confetti(pic, t, t0, n=150, seed=5):
    """Charges of both signs rain on the class."""
    r = random.Random(seed)
    for i in range(n):
        x, z, s, w = r.uniform(-3.4, 3.4), r.uniform(2.2, 7.6), r.uniform(0.75, 1.25), r.random()
        u = t - t0 - 3.0 * r.random()
        if u < 0:
            continue
        y = 3.7 - 0.95 * s * u
        if y < 0.03:
            continue
        k = pic.thing(Place((x + 0.10 * math.sin(2 * u + 6 * w), y, z + 0.08 * math.cos(1.7 * u + 5 * w)), turn(200 * u * w, 120 * u)))
        k.ball(0.032, "electron" if i % 2 else "hole")


# --------------------------------------------------------------- the hall
def hall_():
    s = Scene("hall")
    r = random.Random(1)

    # Places. "stage" has no benches, so that the camera can stand there.
    def made(kind="song", ink=H.CHALK, front=True, rows=False, lit=True, lect=False):
        def f(pic):
            H.walls(pic, back=front, kind=kind, rear=rows, lit=lit)
            H.truss(pic)
            if front:
                H.desk(pic)
                if kind == "song":
                    H.circuit(pic, ink)
            if rows:
                H.benches(pic)
                H.clutter(pic)
            if lect:
                H.lectern(pic)
        return f
    s.sets = dict(stage=made(), show=made(ink=H.NEON, lit=False), stage_in=made("intro", lect=True), stage_out=made("mosfet"),
                  hall_in=made("intro", rows=True, lect=True), hall=made(rows=True), hall_show=made(ink=H.NEON, rows=True, lit=False), hall_out=made("mosfet", rows=True),
                  class_in=made(front=False, rows=True), class_=made(front=False, rows=True, lit=False), inside=I.world)
    s.sets["class"] = s.sets.pop("class_")
    FRONT = ("stage", "show", "stage_in", "stage_out", "hall_in", "hall", "hall_show", "hall_out")
    ROOMS = ("hall_in", "hall", "hall_show", "hall_out", "class_in", "class")

    prof = s.actor("prof", Professor(), (-0.95, P, 1.40), 0, see=(0.2, 1.1, 5.2), lids=0.16, smile=0.25, brows=(0.2, 0.0), wild=0.0, play=0.0, pick=1.0)
    # What these are before somebody changes them.
    prof.score(-1e9, 0, hip=0.74, axe=0.0, sling=Professor.sling, blow=(0, 0, 0))
    prof.place = FRONT + ("inside",)
    c = Group(s, ROOMS)

    def things(pic, t, place):
        if place == "inside":
            return
        lights(pic, t, place, prof)
        if place in FRONT:
            ink = H.NEON if place in ("show", "hall_show") else H.CHALK
            if place not in ("stage_in", "hall_in", "stage_out", "hall_out"):
                H.voltage(pic, t, ink)
                H.working_point(pic, t)
                H.sparks(pic, t)
                z = word("w2", "Zäh")[0]
                H.resistor(pic, H.BOARD + (H.R_AT[0], H.R_AT[1], 0.02 + 0.03 * smooth(t, z, z + 0.15) * (t < START["pre2"])), bite=smooth(t, z, z + 0.15) * (t < START["pre2"]) + 0.55 * (score.state(t)[4] > 0.1) * (t > START["pre2"] or t < START["verse2"]),
                           look=(0.8 * math.sin(t * 1.7), 0.4 * math.sin(t * 1.1)), brow=1.0 if score.state(t)[1] < 1.0 else -0.4)
            H.displays(pic, t)
            H.amplifier(pic, t, shake=near(t) * loud(t))
            H.scope(pic, t)
            m = energy(t)
            H.mascot(pic, H.MASCOT, t, mood=min(m, 1.0), sleepy=1.0 if t < START["riff"] else 0.0)
        if place in ("stage_in", "stage", "show", "hall_show", "hall") and prof.puppet.axe > 0.5 and getattr(prof.puppet, "seen", None) is pic:
            cable(pic, prof)
    s.things.append(things)

    opening(s, prof, c)
    riff(s, prof, c)
    verse1(s, prof, c)
    pre(s, prof, c, 1)
    chorus1(s, prof, c)
    break_(s, prof, c)
    verse2(s, prof, c)
    pre(s, prof, c, 2)
    chorus2(s, prof, c)
    lab(s, prof, c)
    solo(s, prof, c)
    alone(s, prof, c)
    chorus3(s, prof, c)
    tag(s, prof, c)
    outro(s, prof, c)
    prof.also.append(groove(prof))
    return s


def cable(pic, prof):
    """From the guitar over the floor to the amplifier."""
    g = prof.puppet.guitar
    a = g.at(-0.285, -0.060, 0.0)
    f = vec(a[0] - 0.12, P + 0.008, a[2] + 0.10)
    m = vec((a[0] + 1.6) / 2, P + 0.008, a[2] + 0.35)
    e = H.AMPLIFIER.at(H.JACK[0], 0.008, 0.24)
    t = pic.thing()
    t.wire(tuple(a), (a[0] - 0.14, a[1] - 0.28, a[2] + 0.02), tuple(f), 0.0055, "black_plastic")
    t.wire(tuple(f), tuple(m), tuple(e), 0.0055, "black_plastic")
    j = H.AMPLIFIER.at(*H.JACK)
    t.wire(tuple(e), tuple(H.AMPLIFIER.at(H.JACK[0], H.JACK[1] * 0.55, 0.28)), tuple(j), 0.0055, "black_plastic")
    t.limb(tuple(j), tuple(H.AMPLIFIER.at(H.JACK[0], H.JACK[1], H.JACK[2] - 0.05)), 0.011, 0.011, "black_plastic")


def mark(a, t, x, z=1.7, yaw=0.0, y=P):
    a.put(t, (x, y, z), yaw)


# ------------------------------------------------------------ the scenes
def opening(s, prof, c):
    a, b = say("morning"), say("seven")
    duck, rise = b + 5.75, b + 6.70
    # Behind the lectern.
    rest = dict(left_way=(-0.3, 0, 1), right_way=(0.3, 0, 1), left_palm=(0, 1, 0), right_palm=(0, 1, 0), left_fist=0.35, right_fist=0.35, left_elbow=(1, -0.4, -0.2), right_elbow=(-1, -0.4, -0.2))
    prof.score(-1e8, 0, left=(0.27, 1.075, 0.26), right=(-0.27, 1.075, 0.26), **rest)
    prof.score(a, 0.3, brows=(0.6, 0.0), smile=0.6)
    up = dict(right=(-0.33, 1.28, 0.30), right_way=(-0.3, 0.9, 0.5), right_palm=(-0.3, -0.2, -1), right_fist=0.1)
    down = dict(right=(-0.27, 1.075, 0.26), right_way=(0.3, 0, 1), right_palm=(0, 1, 0), right_fist=0.35)
    prof.score(a + 1.1, 0.3, **up)
    prof.score(a + 4.2, 0.35, **down, smile=0.3)
    prof.score(b, 0.3, brows=(0.9, 0.3), head=(0, 4, 0))
    prof.score(b + 0.35, 0.25, **{**up, "right_fist": 0.9, "right_point": 1.0, "right": (-0.30, 1.38, 0.28)})
    prof.score(b + 2.9, 0.35, **down, right_point=0.0, head=(0, 0, 0))
    prof.score(b + 3.6, 0.5, brows=(1.0, -0.1), smile=0.9, head=(0, 8, -5), lids=0.30, see=(0.0, 1.2, 4.0))
    prof.score(b + 5.0, 0.25, brows=(1.0, 0.9), head=(0, 10, 0), lids=0.45)
    # Down ... and up again with the guitar.
    prof.score(duck, 0.30, hip=0.34, lean=34, left=None, right=None)
    for k, v in dict(axe=1.0, play=1.0, pick=1.0).items():
        prof.score(duck + 0.55, 0, **{k: v})
    prof.score(rise, 0.16, over=0.25, hip=0.74, lean=-4, head=(0, -6, 0), smile=1.0, brows=(1.0, 0.5), lids=0.05, see=(0.2, 1.1, 5.2))
    prof.turn(rise + 0.40, 20, 0.25)
    prof.walk(rise + 0.45, rise + 1.35, [(-0.42, 1.28), (0.0, 1.62)], yaw=0, step=0.40)
    n = [word("count", k)[0] for k in range(3)]
    prof.score(n[0] - 0.25, 0.2, pick=0.0, right=(-0.34, 1.52, 0.16), right_way=(-0.1, 1, 0.1), right_palm=(0, 0, -1), right_fist=0.75, right_point=1.0, right_elbow=(-1, -0.3, 0))
    for k in n:
        prof.score(k - 0.05, 0.08, head=(0, 12, 0))
        prof.score(k + 0.10, 0.20, head=(0, -4, 0))
    # A morning in a lecture hall.
    c.pose(-1e8, "desk", 0)
    m = c["minh"]
    m.score(-1e8, 0, lean=46, head=(8, 24, 8), lids=1.0, left=(-0.10, 0.735, 0.50), right=(0.12, 0.735, 0.47), left_way=(-1, 0, 0.3), right_way=(1, 0, 0.3), left_elbow=(1, -0.2, 0.5), right_elbow=(-1, -0.2, 0.5))
    m.still.append((0, START["riff"] - 0.1))
    for n_, lids, lean, see in (("lena", 0.45, 10, None), ("aylin", 0.18, 4, (-0.9, 1.5, 1.6)), ("kwame", 0.55, 14, None), ("jonas", 0.5, 12, None), ("sofia", 0.35, 6, (-0.9, 1.5, 1.6)),
                                ("paul", 0.6, 16, None), ("omar", 0.4, 8, None), ("ida", 0.3, 4, None), ("tim", 0.65, 14, None), ("amina", 0.4, 6, None)):
        c[n_].score(-1e8, 0, lids=lids, lean=lean, smile=-0.1, see=see or (0.3, 1.0, 1.8))
    # A head has to be held up.
    for n_ in ("kwame", "tim"):
        c[n_].score(-1e8, 0, left=(0.085, 0.94, 0.27), left_way=(-0.15, 1, -0.1), left_palm=(0.9, 0, 0.4), left_fist=0.8, left_elbow=(0.5, -1, 0.4), head=(-4, 6, 13))
    q = c["nele"]
    q.score(-1e8, 0, phone=0.0, left=(0.05, 0.80, 0.34), left_way=(0.1, 0.8, 0.6), left_palm=(0, -0.5, 1), left_fist=0.5, head=(0, 24, 0), see=(1.90, 0.95, 4.72), lids=0.35)
    q.hold(lambda pic, a, t: pic.thing(a.palm("left")).box((0.066, 0.125, 0.010), "phone", (0, 0.10, -0.032), round=0.005), -1e9, START["riff"])
    q.score(START["riff"], 0, left=None)
    c.face(rise, 0.25, brows=(0.9, 0.2), lids=0.05, see=prof, some=[n for row in ROWS for n in row if n != "minh"])
    s.shot(0, Camera((1.75, 2.75, 8.2), (-0.35, 1.25, 1.2), 25, lens=0.0).to(0, 5.0, eye=(0.75, 2.35, 7.3), aim=(-0.55, 1.35, 1.2)), "hall_in", name="morning")
    s.shot(a + 2.45, Camera((-0.9, 1.50, 1.95), (-0.75, 0.95, 4.2), 30, lens=0.012, focus=(-0.65, 1.0, 4.0)).to(a + 2.45, 2.6, eye=(0.7, 1.50, 1.95), aim=(0.9, 0.98, 4.2), focus=(0.65, 1.0, 4.0)), "class_in", name="asleep")
    s.shot(b - 0.15, Camera((-0.55, 1.50, 3.55), (-0.93, 1.42, 1.45), 42, lens=0.012), "stage_in", name="seven")
    s.shot(b + 3.45, Camera((-0.75, 1.52, 3.15), (-0.95, 1.52, 1.45), 47, lens=0.014).to(b + 3.5, 2.4, eye=(-0.80, 1.52, 2.85)), "stage_in", name="today")
    s.shot(duck + 0.30, Camera((-0.35, 0.95, 3.55), (-0.80, 1.30, 1.45), 34, lens=0.008).to(rise + 0.3, 0.9, eye=(0.15, 0.85, 3.9), aim=(-0.1, 1.15, 1.55)), "stage_in", name="guitar")
    s.shot(n[0] - 0.22, Camera((0.55, 0.85, 3.15), (-0.04, 1.33, 1.6), 27, lens=0.006), "stage_in", name="count")


def riff(s, prof, c):
    t = START["riff"]
    mark(prof, t, 0.0, 1.75)
    prof.score(t - 0.05, 0.05, right=None, pick=1.0, right_point=0.0)
    prof.score(t, 0.10, wild=1.0, head=(0, -14, 0), open=0.0, lean=-10, brows=(0.3, 0.9), smile=0.8, lids=0.3)
    prof.score(t + 1.0, 0.3, lean=0, head=(0, 0, 0))
    prof.also.append(stance(t, START["verse1"] - 0.4, 0.085, 0.05))
    # It blows them away.
    wind = t + 0.02
    c.face(wind, 0.08, lean=-13, lids=0.0, brows=(1.0, -0.2), open=0.5, smile=0.3, head=(0, -10, 0), blow=(0.0, 0.10, -0.15))
    c.pose(wind, "none", 0.10)
    m = c["minh"]
    m.score(wind, 0.10, lean=-12, head=(0, -8, 0), lids=0.0, open=0.7, brows=(1.0, -0.8), left=None, right=None)
    for a in c.all:
        q = t + 2.9 + 0.1 * (a.number % 4)
        a.score(q, 0.5, lean=0, blow=(0, 0, 0), head=(0, 0, 0), open=0.0, smile=0.9, brows=(0.4, 0.2), lids=0.12)
    c.pose(t + 3.2, "fists", 0.3)
    e = BEAT
    s.shot(t, Camera((0.45, 0.62, 3.25), (0.0, 1.22, 1.7), 27, lens=0.005, shake=2.0), "show", name="riff_hero")
    s.shot(t + 3 * e, Camera((0.0, 1.30, 1.75), (0.0, 1.02, 4.6), 24, lens=0.006, shake=2.0), "class", name="riff_wind")
    s.shot(t + 6 * e, Camera((0.55, 1.12, 2.75), (0.13, 1.08, 1.85), 42, lens=0.010, focus=(0.15, 1.05, 1.95)).to(t + 6 * e, 1.7, eye=(0.10, 1.00, 2.75), aim=(0.02, 1.02, 1.85)), "show", name="riff_hands")
    s.shot(t + 9 * e - 0.04, Camera((-0.10, 2.75, 8.1), (0.0, 1.75, 1.2), 27, lens=0.0).to(t + 9 * e, 3.0, eye=(0.05, 2.45, 7.2)), "hall_show", name="riff_wide")


def verse1(s, prof, c):
    t = START["verse1"]
    v = [say(f"v{k}") for k in (1, 2, 3, 4)]
    c.pose(t - 0.1, "desk", 0.3)
    c.face(t, 0.3, smile=0.6, lids=0.2, brows=(0.2, 0.0), open=0.0)
    n = [word("v1", q)[0] for q in (7, 8, 9)]
    # Three layers fall into place.
    drops = lambda t: [7.0 * (1 - clamp((t - q + 0.30) / 0.30) ** 2) + 0.10 * abs(math.sin(math.pi * min(max(t - q, 0) / 0.16, 1))) for q in n]

    def layers(pic, t):
        I.light(pic, 0.9)
        d = drops(t)
        I.ground(pic, t, d)
        if max(d) < 0.01:
            I.spout(pic)
    jolt = Camera((0.35, 1.0, 7.3), (0.45, -0.45, 0), 32, lens=0.02)
    for q in n:
        jolt.to(q - 0.02, 0.05, eye=(0.35, 0.93, 7.3)).to(q + 0.06, 0.12, eye=(0.35, 1.0, 7.3))
    mark(prof, v[0] - 0.05, -0.15, 1.75, 4)
    prof.score(v[0] - 0.05, 0, lean=2, lids=0.15, smile=0.7, brows=(0.6, 0.2))
    s.shot(v[0] - 0.05, Camera((-0.75, 1.10, 3.7), (-0.12, 1.34, 1.75), 33, lens=0.008).to(v[0], 2.0, eye=(-0.35, 1.15, 3.5)), "stage", name="v1_open")
    s.shot(n[0] - 0.42, jolt, "inside", each=layers, name="v1_layers", only=())

    # Half asleep.
    h = word("v2", "Halb")[0]
    mark(prof, v[1] - 0.3, 0.2, 1.75, 6)
    prof.score(v[1] - 0.3, 0, lean=2, lids=0.2, smile=0.5)
    m = c["minh"]
    m.score(v[1] - 0.5, 0, lean=46, head=(8, 24, 8), lids=1.0, open=0.0, smile=0.4, left=(-0.10, 0.735, 0.50), right=(0.12, 0.735, 0.47), left_way=(-1, 0, 0.3), right_way=(1, 0, 0.3), left_elbow=(1, -0.2, 0.5), right_elbow=(-1, -0.2, 0.5))
    m.still.append((v[1] - 0.5, v[2] - 0.2))
    # The sign goes around his head, not through it.
    m.score(h + 0.17, 0.17, left=(0.36, 0.92, 0.46), left_way=(0.7, 0.7, 0.1), left_palm=(0, 0, -1), left_fist=0.55, left_elbow=(1, -0.6, 0.2))
    m.score(h + 0.34, 0.25, left=(0.16, 1.18, 0.30), left_way=(0.05, 1, 0.1))
    card = H.sheet("npn_card", H.label_map("NPN", 420, 220, 190, (200, 30, 24), (246, 242, 230), "Fredoka"), (0.30, 0.157))
    m.hold(lambda pic, a, t: pic.thing(a.palm("left") * Place((0, 0.19, -0.030), turn(180))).box((0.30, 0.157, 0.004), card), h - 0.1, v[2])
    s.shot(v[1] - 0.10, Camera((0.9, 1.25, 3.55), (0.15, 1.36, 1.75), 34, lens=0.010).to(v[1] - 0.1, 1.5, eye=(0.55, 1.25, 3.45)), "stage", name="v1_prof")
    s.shot(h - 0.10, Camera((-0.35, 1.32, 2.30), (-0.60, 1.14, 3.85), 28, lens=0.012).to(h + 0.2, 1.3, eye=(-0.50, 1.28, 2.25)), "class", name="v1_sleeper")
    m.score(v[2], 0.3, lean=0, head=(0, 0, 0), lids=0.2, left=None, right=None)

    # One small charge.
    drop = word("v3", "Strom")[0]

    def small(pic, t):
        I.light(pic, 0.9)
        I.ground(pic, t)
        I.spout(pic)
        I.waiting(pic, t, calm=0.6)
        I.dripping(pic, t, [drop, drop + 1.0, drop + 2.05])
    s.shot(v[2] - 0.05, Camera((0.15, 1.85, 3.2), (0.0, 1.15, 0.0), 36, lens=0.02, focus=(0, 0.9, 0.1)).to(drop - 0.1, 0.75, eye=(0.35, 1.05, 3.1), aim=(0.0, 0.45, 0.1)), "inside", each=small, name="v1_drop", only=())

    # And a hundred that come running.
    go = word("v4", "hun")[0]

    def rush(pic, t):
        I.light(pic, 1.0)
        I.ground(pic, t)
        I.spout(pic)
        I.waiting(pic, t)
        I.running(pic, t, share=1.9)
        I.dripping(pic, t, [drop + 2.05, drop + 4.1])
        I.numbers(pic, t, (3.05, 1.15, -0.5))
    s.shot(go - 0.35, Camera((3.3, 0.15, 3.0), (-0.1, 0.0, 0.0), 27, lens=0.02, focus=(0.6, 0, 0.4)).to(go - 0.3, 3.4, eye=(3.9, 0.75, 4.6), aim=(0.5, -0.35, 0.0)), "inside", each=rush, name="v1_rush", only=())


def pre(s, prof, c, n):
    t = START[f"pre{n}"]
    ask1, on, ask2 = t, say(f"on{n}"), say(f"ask2{n}")
    off = say("off" if n == 1 else "both")
    mark(prof, t - 0.1, -0.25, 1.75, 10)
    prof.score(t - 0.1, 0, lean=8, lids=0.1, brows=(0.9, 0.5), smile=0.4)
    mark(prof, ask2 - 0.1, 0.30, 1.75, -12)
    prof.score(ask2 - 0.1, 0, lean=10, brows=(0.9, 0.7))
    c.face(t, 0.2, smile=0.5, lids=0.1)
    if n == 1:
        s.shot(t - 0.05, Camera((0.55, 1.15, 3.3), (-0.20, 1.40, 1.75), 34, lens=0.008, shake=1.0), "stage", name="p1_ask")
        s.shot(ask2 - 0.05, Camera((-0.45, 1.15, 3.1), (0.30, 1.43, 1.75), 35, lens=0.008, shake=1.0), "stage", name="p1_ask2")
    else:
        s.shot(t - 0.05, Camera((-0.9, 1.20, 3.0), (-0.20, 1.42, 1.75), 33, lens=0.008, shake=1.0), "stage", name="p2_ask")
        s.shot(ask2 - 0.05, Camera((0.55, 1.35, 2.85), (0.32, 1.50, 1.75), 41, lens=0.010, shake=1.0), "stage", name="p2_ask2")
    c.pose(on - 0.12, "yes", 0.12)
    c.face(on - 0.1, 0.1, brows=(0.9, 0.3))
    c.pose(ask2 - 0.2, "desk" if n == 1 else "none", 0.2)
    s.shot(on - 0.10, Camera((0.9 * (1 if n == 1 else -1), 1.55, 1.70), (0.0, 1.12, 4.7), 25, lens=0.005, shake=1.5), "class", name=f"p{n}_on")
    if n == 1:
        c.pose(off - 0.12, "no", 0.12)
        c.face(off - 0.1, 0.1, brows=(0.3, 0.9), smile=0.0)
        s.shot(off - 0.10, Camera((-1.2, 1.45, 1.85), (0.1, 1.12, 4.7), 27, lens=0.005, shake=1.5), "class", name="p1_off")
        u = say("active")
        mark(prof, u - 0.1, 0.15, 1.72, 0)
        prof.score(u - 0.1, 0, lean=0, smile=0.9, brows=(0.6, 0.2))
        prof.also.append(stance(u - 0.1, START["chorus1"], 0.08, 0.03))
        last = at("pre1", 40)
        windmill(prof, last)
        c.pose(last - 0.1, "fists", 0.2)
        c.face(last, 0.2, smile=1.0, brows=(0.6, 0.2))
        s.shot(u - 0.10, Camera((1.55, 1.22, 2.45), (1.98, 1.03, 0.98), 50, lens=0.010), "stage", each=lambda pic, t: reading_light(pic, 1.2), name="p1_amp")
        s.shot(u + 6 * EIGHTH, Camera((0.10, 0.95, 3.75), (0.15, 1.22, 1.7), 36, lens=0.006, shake=1.0).to(u + 6 * EIGHTH, 2.0, eye=(0.15, 0.85, 3.5)), "stage", name="p1_prof")
    else:
        c.rise(off - 0.12)
        c.pose(off - 0.12, "yes", 0.12)
        s.shot(off - 0.10, Camera((0.0, 1.45, 1.70), (0.0, 1.25, 4.7), 24, lens=0.005, shake=1.5), "class", name="p2_both")
        # Up to the belly.
        u = say("belly")
        yb = I.heights(u + 1.5)[0]
        prof.put(u - 0.12, (0.0, yb, 0.10), 0)
        prof.score(u - 0.12, 0, lean=0, brows=(1.0, -0.6), smile=0.2, lids=0.05, sling=(-0.055, 0.055, 0.215, 24.0, -6.0))
        full = word("belly", "Bauch")[0]

        def pool(pic, t):
            I.light(pic, 1.0)
            I.ground(pic, t)
            I.waiting(pic, t)
            I.running(pic, t)
            k = smooth(t, u - 1.2, full)
            I.pile(pic, t, 0.25 + 0.75 * k, around=(0.0, 0.10, 0.26))
            I.numbers(pic, t, (1.45, 1.62, -0.6))
        s.shot(u - 0.10, Camera((0.9, 1.05, 4.1), (0.05, 0.85, 0.0), 33, lens=0.015, focus=(0, 1.0, 0.2)).to(u, 3.3, eye=(0.25, 1.25, 3.5), aim=(0.05, 0.98, 0.0), zoom=37), "inside", each=pool, name="p2_pool", only=("prof",))
        prof.score(START["chorus2"] - 0.05, 0, sling=Professor.sling, smile=0.7, brows=(0.4, 0.2))


def signs(c, n):
    """The dance that everybody can do at home."""
    p = f"plus{n}"
    for w, k in (("mi", "minus"), ("null", "null"), ("plus", "plus")):
        q = snap(word(p, w)[0] - 0.14)
        if k == "plus":
            c.pose(q - 1 / 12, k, 1 / 4, late=False)                # the ring opens
        else:
            c.pose(q, k, 0.15, late=False)
    c.pose(word(p, "und")[0] - 0.02, "fists", 0.2)


def each_hook(s, prof, c, n, part):
    """Movements that belong to the two lines of the hook."""
    h, um = f"hook{n}{part}", f"um{n}{part}"
    a, b = word(um, 0)[0], word(um, 1)[0]
    top = word(h, "um!")[0]
    if n > 1 or part == "b":
        prof.also.append(spin(top - 0.10, 0.46))
    c.whirl(a, b)
    return word(h, 0)[0], word(h, "kehrt")[0], top, a, b


def chorus1(s, prof, c):
    t = START["chorus1"]
    a, k, top, u1, u2 = each_hook(s, prof, c, 1, "a")
    mark(prof, t - 0.05, 0.0, 1.62, 0)
    prof.score(t - 0.05, 0, lean=-2, smile=0.8, brows=(0.5, 0.3), lids=0.12)
    prof.also.append(stance(t - 0.05, START["break"], 0.085, 0.03))
    c.pose(t, "wave", 0.25)
    c.face(t, 0.3, smile=1.0, brows=(0.6, 0.2), lids=0.1)
    s.shot(t - 0.05, Camera((0.0, 1.35, 5.9), (0.0, 1.66, 0.3), 31, lens=0.0).to(t, 3.4, eye=(0.0, 1.45, 5.2)), "show", name="c1_wide")
    s.shot(k - 0.05, Camera((1.65, 1.20, 2.55), (2.0, 1.02, 0.98), 47, lens=0.008).to(k, 2.6, eye=(1.72, 1.12, 2.05), aim=(1.86, 1.00, 0.98)), "show", each=lambda pic, t: reading_light(pic, 2.4), name="c1_amp")
    s.shot(top + 0.24, Camera((-0.5, 1.35, 1.75), (0.0, 1.10, 4.7), 24, lens=0.005, shake=2.0), "class", name="c1_um")
    signs(c, 1)
    m = word("plus1", "mi")[0]
    s.shot(m - 0.16, Camera((0.0, 1.22, 2.0), (0.0, 1.02, 4.3), 27, lens=0.006).to(m, 4.6, eye=(0.0, 1.30, 1.35), aim=(0.0, 1.06, 4.7)), "class", name="c1_signs")
    z = word("plus1", "und")[0]

    def flat(pic, t):
        I.light(pic, 1.0)
        I.ground(pic, t)
        I.spout(pic)
        I.waiting(pic, t)
        I.running(pic, t)
        I.pile(pic, t)
        I.dripping(pic, t, [z - 0.2 + 0.42 * k_ for k_ in range(9)])
        I.numbers(pic, t, (2.95, 1.35, -0.4))
    s.shot(z - 0.05, Camera((0.35, 1.15, 7.0), (0.45, -0.02, 0), 33, lens=0.02).to(z, 2.4, eye=(0.30, 1.0, 5.9), aim=(0.35, 0.10, 0)), "inside", each=flat, name="c1_flat", only=())
    a, k, top, u1, u2 = each_hook(s, prof, c, 1, "b")
    c.pose(a - 0.1, "wave", 0.25)
    mark(prof, a - 0.1, 0.15, 1.85, 0)
    s.shot(a - 0.08, Camera((-0.25, 1.75, 0.25), (0.10, 1.22, 4.6), 24, lens=0.004).to(a, 3.3, eye=(-0.95, 1.82, 0.25), aim=(-0.10, 1.18, 4.6)), "hall_show", name="c1_over")
    mark(prof, k - 0.05, 0.45, 1.85, -6)
    s.shot(k - 0.05, Camera((-0.55, 1.85, 2.55), (-1.43, 1.98, 0.0), 44, lens=0.0).to(k, 2.5, eye=(-1.05, 1.90, 2.15), aim=(-1.55, 2.02, 0.0), zoom=50), "show", name="c1_arrow")
    s.shot(top + 0.24, Camera((0.9, 0.85, 4.0), (0.35, 1.30, 1.7), 30, lens=0.004, shake=2.0), "show", name="c1_end")


def break_(s, prof, c):
    t = START["break"]
    mark(prof, t, 0.0, 1.75, 0)
    prof.score(t, 0.2, lean=-12, brows=(0.3, 0.8), lids=0.6)
    prof.score(t + 2.6, 0.3, lean=0, lids=0.15)
    prof.also.append(stance(t, START["verse2"] - 0.2, 0.10, 0.06))
    s.shot(t, Camera((-1.25, 1.22, 2.45), (-1.80, 1.12, 0.95), 40, lens=0.008), "show", name="b_mascot")
    s.shot(t + BAR, Camera((-0.8, 0.80, 3.3), (0.0, 1.20, 1.75), 30, lens=0.005).to(t + BAR, 1.8, eye=(0.9, 0.90, 3.2)), "show", name="b_prof")


def verse2(s, prof, c):
    t = START["verse2"]
    w = [say(f"w{k}") for k in (1, 2, 3, 4)]
    c.pose(t, "desk", 0.3)
    c.face(t, 0.3, smile=0.5, brows=(0.2, 0), lids=0.2)
    mark(prof, w[0] - 0.12, 0.28, 1.25, 14)
    prof.score(w[0] - 0.12, 0, lean=0, smile=0.6, brows=(0.5, 0.2), lids=0.18, see=(0.4, 1.35, 4.5))
    prof.score(w[0] + 0.9, 0.35, see=tuple(H.BOARD + (1.3, 0.0, 0)))
    prof.score(w[0] + 2.3, 0.35, see=(0.4, 1.35, 4.5))
    s.shot(w[0] - 0.10, Camera((0.75, 1.55, 4.1), (0.92, 1.72, 0.5), 40, lens=0.0).to(w[0], 3.2, eye=(0.95, 1.65, 3.7), aim=(1.02, 1.80, 0.4)), "stage", name="v2_graph")
    z = word("w2", "Zäh")[0]
    s.shot(w[1] - 0.10, Camera((-0.95, 1.85, 2.3), (-1.33, 2.05, 0.0), 46, lens=0.0).to(w[1], 1.9, eye=(-1.20, 2.25, 1.05), aim=(-1.29, 2.33, 0.05), zoom=52), "stage", name="v2_teeth", without=("prof",))
    a, b, d = word("w3", "fünf")[0], word("w3", "drei")[0], word("w3", "null")[0]
    u = Camera((-0.62, 2.85, 2.6), (-0.62, 3.00, 0.12), 46, lens=0.0)
    for q, zoom in ((a, 56), (b, 70), (d, 92)):
        u.to(q - 0.05, 0.10, zoom=zoom)
    s.shot(w[2] - 0.05, u, "stage", name="v2_volts", without=("prof",))
    g = word("w4", "nichts")[0]
    mark(prof, w[3] - 0.1, 0.10, 1.70, -8)
    prof.score(w[3] - 0.1, 0, see=(0, 1.3, 5), brows=(0.9, -0.5), smile=0.1)
    s.shot(w[3] - 0.08, Camera((-1.2, 1.90, 2.5), (-1.62, 2.06, 0.0), 50, lens=0.0).to(w[3], 1.3, eye=(-1.45, 2.02, 1.55), aim=(-1.63, 2.12, 0.0), zoom=52), "stage", name="v2_gone", without=("prof",))
    s.shot(g + 0.10, Camera((0.45, 1.42, 3.05), (0.12, 1.47, 1.7), 39, lens=0.010), "stage", name="v2_prof")


def chorus2(s, prof, c):
    t = START["chorus2"]
    a, k, top, u1, u2 = each_hook(s, prof, c, 2, "a")
    mark(prof, t - 0.05, 0.0, 1.85, 0)
    prof.score(t - 0.05, 0, lean=-4, smile=0.9, lids=0.15, brows=(0.4, 0.5), see=(0, 1.3, 5))
    prof.also.append(stance(t - 0.05, START["lab"] - 0.1, 0.09, 0.05))
    c.pose(t - 0.05, "wave", 0.2)
    c.face(t, 0.2, smile=1.0, brows=(0.7, 0.2), lids=0.08)
    s.shot(t - 0.05, Camera((-0.7, 0.50, 3.9), (0.0, 1.35, 1.7), 26, lens=0.003, shake=1.5).to(t, 3.3, eye=(0.7, 0.55, 3.7)), "show", name="c2_low")
    # The whole picture turns around.
    roll = Camera((0.0, 2.15, 7.6), (0.0, 1.45, 1.0), 25, lens=0.0).to(k, 2.3, eye=(0.0, 2.0, 7.0))
    roll.to(top - 0.05, 0.22, roll=180).to(u2 - 0.02, 0.24, roll=360)
    s.shot(k - 0.05, roll, "hall_show", name="c2_roll")
    signs(c, 2)
    m = word("plus2", "mi")[0]

    def steps(pic, t):
        v = max(t, m + 0.10)                            # nothing is left of the "um!" before
        I.light(pic, 1.0)
        I.ground(pic, v)
        I.spout(pic)
        I.waiting(pic, v)
        I.running(pic, v)
        I.pile(pic, v)
        q = "minus" if t < word("plus2", "null")[0] - 0.05 else "zero" if t < word("plus2", "plus")[0] - 0.05 else "plus"
        t0 = dict(minus=m, zero=word("plus2", "null")[0], plus=word("plus2", "plus")[0])[q]
        grow = 0.6 + 0.4 * soft((t - t0 + 0.05) / 0.12) + 0.06 * near(t)
        neon_sign(pic, q, Place((2.35, 1.40, -0.9)), 1.55 * grow, dict(minus="neon_b", zero="neon", plus="neon_r")[q], 0.085)
    s.shot(m - 0.05, Camera((0.45, 1.25, 7.4), (0.65, 0.02, 0), 32, lens=0.02).to(m, 4.3, eye=(0.45, 1.20, 6.6)), "inside", each=steps, name="c2_steps", only=())
    z = word("plus2", "und")[0]
    last = word("plus2", "Schluss")[0]
    mark(prof, z - 0.05, -0.1, 1.9, 0)
    windmill(prof, last)
    s.shot(z - 0.05, Camera((0.75, 1.05, 3.9), (0.0, 1.20, 1.8), 36, lens=0.005, shake=2.0), "show", name="c2_mill")
    a, k, top, u1, u2 = each_hook(s, prof, c, 2, "b")
    c.pose(a - 0.1, "wave", 0.25)
    s.shot(a - 0.08, Camera((1.5, 1.55, 1.9), (-0.2, 1.15, 4.8), 25, lens=0.004, shake=1.0).to(a, 3.3, eye=(-0.9, 1.45, 1.8), aim=(0.3, 1.15, 4.8)), "class", name="c2_class")
    mark(prof, k - 0.05, 0.0, 1.80, 0)
    s.shot(k - 0.05, Camera((0.55, 1.45, 3.1), (0.02, 1.47, 1.8), 41, lens=0.010).to(k, 2.0, eye=(-0.35, 1.45, 3.0)), "show", name="c2_face")
    s.shot(top - 0.12, Camera((0.0, 1.35, 5.6), (0.0, 1.62, 0.6), 30, lens=0.0, shake=2.0), "show", name="c2_spin")


def lab(s, prof, c):
    t, big = START["lab"], say("loud")
    c.pose(t, "none", 0.3)
    c.face(t, 0.4, smile=0.5, brows=(0.3, 0), lids=0.2, lean=4)
    mark(prof, t - 0.05, -0.95, 1.62, -14)
    prof.score(t - 0.05, 0, lean=5, smile=0.5, brows=(0.6, -0.2), lids=0.3, see=(0.0, 1.3, 4.5))
    s.shot(t - 0.05, Camera((-0.55, 1.35, 3.75), (-1.30, 1.27, 1.1), 33, lens=0.008).to(t, 3.6, eye=(-0.85, 1.28, 3.5)), "stage", name="l_soft")
    prof.score(t + 2.4, 0.4, see=tuple(H.SCOPE.at(-0.05, 0.19, 0.2)))
    s.shot(at("lab", 16) - 0.05, Camera(tuple(H.SCOPE.at(0.18, 0.24, 1.10)), tuple(H.SCOPE.at(-0.02, 0.185, 0.16)), 50, lens=0.0).to(at("lab", 16), 3.2, eye=tuple(H.SCOPE.at(0.0, 0.20, 0.86))), "stage", name="l_sine", without=("prof",))
    turn_ = big + 1.15
    mark(prof, big - 0.06, 0.85, 1.58, 20)
    prof.score(big - 0.06, 0, lean=4, smile=1.0, brows=(0.3, 1.0), lids=0.3, see=(0.5, 1.3, 4.5), head=(0, 6, 0))
    s.shot(big - 0.06, Camera((1.05, 1.35, 3.35), (0.98, 1.41, 1.5), 40, lens=0.010), "stage", name="l_grin")
    s.shot(big + 0.85, Camera((1.95, 1.10, 2.0), (2.08, 0.985, 0.98), 62, lens=0.006).to(big + 0.95, 1.3, eye=(2.06, 1.05, 1.90), aim=(2.16, 0.985, 0.98), zoom=56), "stage", name="l_knob", without=("prof",))
    q = big + 2.35
    c.face(q, 0.15, lean=-8, brows=(1.0, 0.2), smile=1.0, lids=0.0, blow=(0, 0.08, -0.12))
    c.face(q + 1.4, 0.4, lean=0, blow=(0, 0, 0), lids=0.12)
    c.pose(q + 1.2, "fists", 0.3)
    s.shot(q, Camera(tuple(H.SCOPE.at(-0.28, 0.22, 0.95)), tuple(H.SCOPE.at(-0.04, 0.185, 0.16)), 46, lens=0.0, shake=2.0).to(q, 2.5, eye=tuple(H.SCOPE.at(0.04, 0.20, 0.80))), "show", name="l_clip", without=("prof",))
    q += 2.35
    mark(prof, q - 0.05, 0.0, 1.85, 0)
    prof.score(q - 0.05, 0, lean=-12, lids=0.5, brows=(0.2, 1.0), head=(0, -6, 0), see=(0, 1.6, 5))
    prof.also.append(stance(q - 0.05, START["solo"], 0.09, 0.06))
    s.shot(q, Camera((-0.9, 0.55, 3.5), (0.0, 1.22, 1.8), 30, lens=0.004, shake=1.5).to(q, 2.1, eye=(0.5, 0.60, 3.3)), "show", name="l_loud")


def solo(s, prof, c):
    t, here, now = START["solo"], say("here"), say("now")
    mark(prof, t - 0.02, 0.0, 1.9, 0)
    prof.score(t - 0.02, 0, lean=-15, lids=0.85, brows=(0.9, -0.6), head=(0, -12, 6), see=(0, 2.2, 5), smile=0.3, sling=(-0.05, 0.0, 0.222, 32.0, 2.0))
    prof.also.append(stance(t - 0.02, START["class"], 0.10, 0.07))
    c.pose(t + 0.5, "wave", 0.4)
    c.face(t, 0.3, smile=1.0, brows=(0.7, 0.1), lids=0.1)
    s.shot(t, Camera((0.9, 0.72, 3.6), (0.05, 1.20, 1.85), 32, lens=0.005).to(t, 1.8, eye=(0.35, 0.70, 3.3)), "show", name="s_hero")
    s.shot(here - 0.08, Camera((1.05, 1.75, 2.4), (1.2, 1.92, 0.0), 42, lens=0.0).to(here + 0.1, 0.9, eye=(0.99, 2.05, 1.05), aim=(0.985, 2.19, 0.0), zoom=44), "show", name="s_edge", without=("prof",))
    b = here + 1.95
    prof.score(b - 0.05, 0, lean=-8, lids=0.5, head=(4, 4, 4), see=None)
    s.shot(b, Camera((0.62, 1.42, 2.75), (0.12, 1.14, 1.98), 46, lens=0.010).to(b, 1.8, eye=(0.20, 1.35, 2.75), aim=(0.05, 1.12, 1.98)), "show", name="s_hands")
    s.shot(b + 1.78, Camera((0.6, 1.9, 0.45), (0.0, 1.15, 4.8), 22, lens=0.003).to(b + 1.78, 2.4, eye=(-0.7, 1.95, 0.45)), "hall_show", name="s_crowd")
    d = b + 3.95
    prof.score(d - 0.05, 0, lean=-14, lids=0.9, head=(0, -10, -6))
    orbit = Camera((1.30, 1.00, 3.35), (0.0, 1.32, 1.9), 27, lens=0.004).to(d, 4.2, eye=(-0.95, 1.22, 3.30))
    s.shot(d, orbit, "show", name="s_orbit")
    e = now - 0.28
    prof.score(e, 0.1, lean=2, lids=0.05, brows=(1.0, 0.3), head=(0, 0, 0), smile=0.9, see=(0, 1.3, 5), sling=Professor.sling)
    prof.score(now - 0.1, 0.15, pick=0.0, right=(-0.30, 1.56, 0.20), right_way=(-0.1, 1, 0.2), right_palm=(0, 0, -1), right_fist=0.9, right_point=1.0, right_elbow=(-1, -0.3, 0))
    s.shot(e, Camera((0.25, 1.20, 3.4), (-0.06, 1.42, 1.9), 31, lens=0.006, shake=1.5), "show", name="s_now")


def alone(s, prof, c):
    """Without the band: feet, hands, telephones."""
    t = START["class"]
    light = ("lena", "aylin", "paul", "nele", "omar", "amina")
    c.pose(t - 0.1, "phone", 0.25, light)
    c.pose(t - 0.1, "clap", 0.25, [n for row in ROWS for n in row if n not in light])
    c.face(t - 0.1, 0.2, some=light, phone=1.0)
    c.face(t, 0.2, smile=0.9, brows=(0.6, 0.0), lids=0.15)

    def beat_(a):
        def f(pic_, t):
            # He conducts with the free hand.
            return None
        return f
    b = lambda t: score.beat(t)
    conduct = lambda t: np.array([-0.30 + 0.10 * math.sin(math.pi * b(t)), 1.36 + 0.16 * abs(math.cos(math.pi * b(t))), 0.30])
    mark(prof, t, 0.0, 1.9, 0)
    prof.score(t, 0.2, right=conduct, right_way=(0, 0.6, 0.8), right_palm=(0, 0.8, -0.5), right_fist=0.3, right_point=0.6, smile=0.9, lids=0.25, brows=(0.7, -0.1))
    s.shot(t - 0.04, Camera((0.0, 1.30, 1.85), (0.0, 1.20, 4.7), 27, lens=0.006).to(t, 3.4, eye=(0.0, 1.45, 1.2)), "class", name="a_phones")
    k = word("crowd", "kehrt")[0]
    s.shot(k - 0.05, Camera((0.75, 1.72, 0.55), (-0.1, 1.28, 4.4), 26, lens=0.004).to(k, 3.1, eye=(0.35, 1.72, 0.35)), "hall_show", name="a_back")
    c.whirl(word("umc", 0)[0], word("umc", 1)[0])
    prof.score(START["chorus3"] - 0.25, 0.15, right=None, pick=1.0, right_point=0.0)
    c.face(START["chorus3"] - 0.1, 0.2, some=light, phone=0.0)


def chorus3(s, prof, c):
    t = START["chorus3"]
    a, k, top, u1, u2 = each_hook(s, prof, c, 3, "a")
    mark(prof, t - 0.05, 0.0, 1.85, 0)
    prof.score(t - 0.05, 0, lean=-3, smile=1.0, lids=0.1, brows=(0.6, 0.3), see=(0, 1.3, 5), head=(0, 0, 0))
    prof.also.append(stance(t - 0.05, song.END, 0.09, 0.05))
    c.pose(t - 0.1, "wave", 0.2)
    c.face(t, 0.2, smile=1.0, brows=(0.9, 0.2), lids=0.05)
    rain = lambda pic, t_: confetti(pic, t_, t)
    s.shot(t - 0.05, Camera((0.32, 2.20, 8.2), (0.0, 1.60, 1.6), 25, lens=0.0).to(t, 3.4, eye=(-0.20, 3.05, 7.4), aim=(0.0, 1.35, 1.6)), "hall_show", each=rain, name="c3_wide")
    s.shot(k - 0.05, Camera((0.9, 1.30, 1.55), (-0.1, 1.15, 4.7), 23, lens=0.004, shake=2.0).to(k, 2.5, eye=(-0.9, 1.35, 1.55)), "class", each=rain, name="c3_class")
    s.shot(top - 0.12, Camera((0.0, 0.62, 4.3), (0.0, 1.35, 1.6), 27, lens=0.003, shake=2.0), "show", name="c3_spin")
    signs(c, 3)
    m, o, p_ = (word("plus3", w)[0] for w in ("mi", "null", "plus"))
    for i, (q, eye, aim) in enumerate(((m, (-0.6, 1.42, 1.85), (-0.85, 1.20, 4.2)), (o, (0.0, 1.45, 1.7), (0.0, 1.25, 4.4)), (p_, (0.6, 1.42, 1.85), (0.85, 1.20, 4.2)))):
        s.shot(q - 0.16, Camera(eye, aim, 29, lens=0.006, shake=1.0), "class", each=rain, name=f"c3_sign{i}")
    z = word("plus3", "und")[0]
    last = word("plus3", "Schluss")[0]
    windmill(prof, last)
    s.shot(z - 0.05, Camera((-0.8, 0.95, 3.8), (0.0, 1.20, 1.85), 34, lens=0.005, shake=2.0), "show", name="c3_mill")
    a, k, top, u1, u2 = each_hook(s, prof, c, 3, "b")
    c.pose(a - 0.1, "wave", 0.25)

    def party(pic, t_):
        v = max(t_, a + 0.10)                           # nothing is left of the line before
        c_ = BLUE + (RED - BLUE) * plus(v)
        I.light(pic, 0.75)
        b = score.beat(t_)
        pic.lamp((2.5 * math.sin(math.pi * b / 4), 3.5, 2.2), tuple(60 * c_), 0.2)
        I.ground(pic, v)
        I.spout(pic)
        I.waiting(pic, v)
        I.running(pic, v)
        I.pile(pic, v)
        I.dripping(pic, v, [a + BEAT * q for q in range(9)])
        I.numbers(pic, v, (2.95, 1.35, -0.4))
    s.shot(a - 0.08, Camera((-2.6, 1.3, 5.4), (0.3, 0.0, 0), 30, lens=0.02).to(a, 3.3, eye=(2.2, 1.0, 5.8), aim=(0.55, -0.1, 0)), "inside", each=party, name="c3_inside", only=())
    s.shot(k - 0.05, Camera((0.0, 1.70, 0.42), (0.0, 1.25, 4.8), 21, lens=0.003, shake=1.0).to(k, 2.2, eye=(0.0, 2.15, 0.36)), "hall_show", each=rain, name="c3_back", without=())
    s.shot(top - 0.12, Camera((0.0, 1.35, 5.4), (0.0, 1.60, 0.6), 30, lens=0.0, shake=2.0), "show", name="c3_front")


def tag(s, prof, c):
    t = START["tag"]
    for i in (1, 2):
        top = word(f"tag{i}", "um!")[0]
        prof.also.append(spin(top - 0.10, 0.46 if i == 1 else 0.60, 1.0, 0.13 if i == 1 else 0.22))
    a, b = word("tag1", "um!")[0], word("tag2", 0)[0]
    c.pose(t, "wave", 0.2)
    c.whirl(a, a + 0.42)
    s.shot(t - 0.02, Camera((0.95, 1.42, 3.2), (0.03, 1.47, 1.85), 38, lens=0.008).to(t, 2.0, eye=(0.25, 1.42, 3.1)), "show", name="t_face")
    s.shot(a - 0.12, Camera((-0.95, 1.92, 2.5), (-1.55, 2.02, 0.0), 48, lens=0.0, shake=1.5), "show", name="t_arrow", without=("prof",))
    top = word("tag2", "um!")[0]
    rain = lambda pic, t_: confetti(pic, t_, t - 2.0, 190, 8)
    s.shot(b - 0.06, Camera((0.0, 1.38, 1.60), (0.0, 1.18, 4.7), 23, lens=0.004, shake=1.5), "class", each=rain, name="t_class")
    s.shot(b + 9 * EIGHTH, Camera((0.0, 1.30, 5.3), (0.0, 1.62, 0.6), 30, lens=0.0).to(b + 9 * EIGHTH, 4.5, eye=(0.0, 1.05, 4.3), aim=(0.0, 1.45, 0.9)), "show", name="t_last")
    c.pose(top, "fists", 0.15)
    end = START["end"]
    prof.score(end + 0.1, 0.25, lean=-10, head=(0, -12, 0), lids=0.9, brows=(1.0, -0.2), pick=0.0, right=(-0.34, 1.58, 0.06), right_way=(-0.25, 1, 0), right_palm=(0, 0, -1), right_fist=1.0, right_elbow=(-1, -0.2, 0))
    s.shot(end + 1.35, Camera((0.10, 2.75, 8.0), (0.0, 1.50, 1.6), 26, lens=0.0).to(end + 1.35, 2.2, eye=(-0.05, 2.55, 7.4)), "hall_show", each=rain, name="t_wide")


def outro(s, prof, c):
    e = song.END
    q, m, n, y, o, x = (say(i) for i in ("question", "mosfet", "no", "yes", "oh", "exam"))
    # With the cut everybody has sat for a while: no steps in between.
    cut = e - 0.04
    for k in c.all:
        k.sit(cut, SIT, 0.24, 0.11)
        k.up.append((cut, False))
        k.score(cut, 0, smile=0.7, lids=0.2, brows=(0.3, 0), lean=0, head=(0, 0, 0), blow=(0, 0, 0))
    c.pose(cut, "desk", 0, late=False)
    prof.score(cut, 0, right=None, pick=1.0, lean=0, lids=0.25, smile=0.5, brows=(0.3, 0), head=(0, 0, 0), see=(0.6, 1.2, 4.0))
    mark(prof, cut, 0.0, 1.72, 6)
    a = c["aylin"]
    a.score(q - 0.75, 0.3, right=(-0.16, 1.32, 0.10), right_way=(0, 1, 0.1), right_palm=(0, 0, -1), right_fist=0.8, right_point=1.0, right_elbow=(-1, -0.3, 0.2), brows=(0.8, -0.2))
    for k in c.all:
        if k.name != "aylin":
            k.score(q - 0.2, 0.3, see=a)
            k.score(m - 0.1, 0.3, see=prof)
    a.score(m + 0.2, 0.3, right=None)
    s.shot(e, Camera((0.15, 1.32, 2.25), (0.56, 1.12, 4.0), 31, lens=0.012), "class_in", name="o_question")
    prof.score(m - 0.1, 0.25, brows=(0.9, 0.2), smile=0.5, head=(0, 5, 4), lids=0.3)
    prof.score(m + 1.5, 0.25, brows=(1.0, 0.6), smile=0.9)
    s.shot(m - 0.12, Camera((-0.02, 1.42, 3.28), (-0.26, 1.45, 1.7), 40, lens=0.010).to(m + 0.6, 2.3, eye=(-0.05, 1.42, 3.14)), "stage_out", name="o_mosfet")
    c.face(n - 0.12, 0.12, brows=(1.0, -1.0), lids=0.0, smile=-0.5, lean=6, see=prof)
    s.shot(n - 0.14, Camera((-0.3, 1.38, 1.9), (0.0, 1.08, 4.7), 26, lens=0.006), "class_in", name="o_no")
    prof.score(y - 0.1, 0.1, brows=(0.6, 0.9), smile=0.8, head=(0, 10, 0))
    s.shot(y - 0.10, Camera((0.12, 1.45, 2.80), (0.0, 1.50, 1.7), 48, lens=0.012), "stage_out", name="o_yes")
    c.face(o - 0.1, 0.2, brows=(0.7, -0.9), smile=-0.2, lean=-4, head=(0, -4, 0))
    s.shot(o - 0.08, Camera((0.3, 1.38, 1.9), (0.0, 1.08, 4.7), 29, lens=0.006), "class_in", name="o_oh")
    prof.score(x - 0.1, 0.25, brows=(1.0, 0.1), smile=1.0, head=(0, 4, -6), lids=(0.15, 0.15))
    wink = x + 1.55
    prof.score(wink, 0.08, lids=(1.0, 0.15))
    prof.score(wink + 0.33, 0.1, lids=(0.15, 0.15))
    c.face(x + 1.7, 0.2, lean=40, head=(0, 22, 6), lids=1.0, some=("minh",))
    s.shot(x - 0.10, Camera((0.0, 1.45, 4.6), (0.0, 1.60, 0.8), 36, lens=0.0).to(x, 2.1, eye=(0.0, 1.42, 3.7), aim=(0.0, 1.45, 1.0)), "stage_out", name="o_exam")
    # The gong, and then all of them knock on their desks. He bows.
    g = score.GONG
    c.pose(g + 0.12, "knock", 0.16)
    c.face(g + 0.1, 0.25, brows=(0.6, 0.1), smile=1.0, lids=0.15, lean=5, head=(0, 0, 0), see=prof)
    prof.score(g + 0.1, 0.2, see=c["aylin"], smile=1.0, brows=(0.7, 0.2), head=(0, 0, 0), lids=0.2)
    mark(prof, g - 0.02, 0.0, 1.85, 4)
    prof.score(g + 1.9, 0.40, lean=38, head=(0, 16, 0))
    prof.score(g + 2.75, 0.45, lean=0, head=(0, 0, 0))
    s.shot(g, Camera((0.55, 1.62, 1.75), (0.05, 0.98, 4.7), 25, lens=0.004).to(g, 1.8, eye=(0.35, 1.58, 1.95)), "class_in", name="o_knock")
    s.shot(g + 1.60, Camera((0.0, 1.95, 5.22), (0.0, 1.35, 0.9), 24, lens=0.0).to(g + 1.6, 2.0, eye=(0.0, 1.88, 4.90)), "hall_out", name="o_bow")


SCENES = dict(hall=hall_)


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
    s = hall_()
    shots = sorted(s.shots, key=lambda q: q["t"])
    if what == "list":
        for q, r in zip(shots, shots[1:] + [dict(t=s.end)]):
            print(f"{q['name']:12} {q['t']:7.2f}  {r['t'] - q['t']:5.2f} s  {q['place']}")
        print(len(shots), "shots")
    elif what == "stills":
        out, *rest = a
        rows, info = [], []
        if rest and ":" in rest[0]:
            t0, t1, d = map(float, rest[0].split(":"))
            while t0 < t1:
                q = [q for q in shots if q["t"] <= t0 + 1e-6][-1]
                rows.append((q, 0, snap(t0), t0, 1))
                info.append(f"{q['name']} {t0:.2f}")
                t0 += d
        else:
            for q, r in zip(shots, shots[1:] + [dict(t=s.end)]):
                if not rest or any(q["name"].startswith(w) for w in rest):
                    t = (q["t"] + r["t"]) / 2
                    rows.append((q, 0, snap(t), t, 1))
                    info.append(f"{q['name']} {t:.2f}")
        write(s, out, rows)
        open(out.replace(".bin", ".txt"), "w").write("\n".join(info))
        print(len(rows), "pictures")
    elif what == "part":
        out, name, first, last = a[:4]
        print(write(s, out, s.pictures(int(first), int(last), int(a[4]) if len(a) > 4 else 1)), "pictures")


if __name__ == "__main__":
    main(*sys.argv[1:])
