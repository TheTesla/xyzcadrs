"""Time: when somebody speaks, where they look, how they walk.

The film runs at 24 pictures per second; the puppets hold each pose for two
of them, as they do when a hand moves them. Only the camera never rests."""

import json
import math
import os
import random

import numpy as np

import script
from kit import *
from puppets import Cat, Pose

FPS, HOLD = 24, 2
WORK = os.environ.get("WORK", "work")
VOICES = f"{WORK}/voices"


# ------------------------------------------------------------------- time
def snap(t):
    return round(t * 12) / 12


class Clock:
    """Start and end of every line and beat, scene after scene."""

    def __init__(self):
        path = f"{VOICES}/lengths.json"
        said = json.load(open(path)) if os.path.exists(path) else {}
        self.start, self.end, self.scene, self.lines, self.scenes = {}, {}, {}, [], {}
        t = 0.0
        for name, items in script.SCENES:
            self.scenes[name] = [t, t]
            for x in items:
                i = x["id"]
                if "who" in x:
                    # Without a recording: what it will take, more or less.
                    d = said.get(i, 0.35 + 0.068 * len(x["text"]))
                    t = max(t - x["over"], self.scenes[name][0])
                    # In a song the music says when.
                    at = x.get("at", snap(t))
                    self.start[i], self.end[i] = at, at + d
                    self.lines.append(x)
                    t = snap(t) + d + x["gap"]
                else:
                    self.start[i], self.end[i] = snap(t), snap(t) + x["seconds"]
                    t = snap(t) + x["seconds"]
                self.scene[i] = name
            t = max(math.ceil(t * 12) / 12, getattr(script, "LENGTH", 0))
            self.scenes[name][1] = t
        self.length = t


CLOCK = Clock()


def S(i, more=0.0):
    """When something starts."""
    return CLOCK.start[i] + more


def E(i, more=0.0):
    """When it has ended."""
    return CLOCK.end[i] + more


def M(i, share, more=0.0):
    """Somewhere in between."""
    return mix(CLOCK.start[i], CLOCK.end[i], share) + more


class Lips:
    """What the mouth does: twelve times a second, for every line."""

    def __init__(self):
        path = f"{VOICES}/lips.json"
        self.rows = json.load(open(path)) if os.path.exists(path) else {}

    def at(self, line, t):
        """(open, wide, loud) `t` seconds into a line."""
        rows = self.rows.get(line["id"])
        if rows is None:
            # No recording yet: syllables of a fifth of a second.
            d = E(line["id"]) - S(line["id"])
            if not 0 <= t <= d:
                return 0.0, 0.5, 0.0
            n = int(t * 5.5)
            r = random.Random(f"{line['id']}{n}")
            a = math.sin((t * 5.5 - n) * math.pi)
            return a * r.uniform(0.3, 0.9), r.uniform(0.2, 0.9), a
        i = int(round(t * 12))
        return tuple(rows[i]) if 0 <= i < len(rows) else (0.0, 0.5, 0.0)


LIPS = Lips()


# ------------------------------------------------------------------- keys
def ease(x, over=0.0):
    """0..1, soft at both ends; `over`: shoots a little past the goal."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    y = x * x * (3 - 2 * x)
    return y + over * math.sin(math.pi * x) * x * x


class Track:
    """A value that goes softly from key to key."""

    def __init__(self, value):
        self.keys = [(-1e9, self.pack(value), 0.0, 0.0)]

    @staticmethod
    def pack(v):
        return np.asarray(v, float) if isinstance(v, (tuple, list, np.ndarray)) else float(v)

    def to(self, t, value, dur=0.35, over=0.0):
        # What changes at once does so with a cut, and cuts are on the grid.
        self.keys.append((t if dur else snap(t), self.pack(value), dur, over))
        self.keys.sort(key=lambda k: k[0])

    def at(self, t, view=None):
        v = None
        for t0, value, dur, over in self.keys:
            if t < t0:
                break
            value = view(value) if view else value
            v = value if v is None else v + (value - v) * ease((t - t0) / dur if dur > 0 else 1.0, over)
        return v


class Wish:
    """A point in the world, or something that moves."""

    def __init__(self, what):
        self.what = what

    def at(self, t):
        w = self.what
        return w.eyes(t) if hasattr(w, "eyes") else np.asarray(w(t) if callable(w) else w, float)


# ----------------------------------------------------------------- actors
VOICE_OF = {"broemmel": "b", "ruth": "r", "tom": "t", "emil": "e", "mia": "m"}


def speaks(name, line):
    """Does this line come out of this puppet's mouth?"""
    who = line["who"]
    return who == name or who == "all" and name in VOICE_OF and name != "broemmel" or line["id"] == "te" and name == "emil"


speaks = getattr(script, "speaks", speaks)


class Actor:
    """A puppet with a score of what it does when."""

    def __init__(self, name, puppet, at=(0, 0, 0), yaw=0.0, see=None, **pose):
        self.name, self.puppet = name, puppet
        self.base = Pose()
        self.first = np.asarray(at, float)
        self.moves = []                     # walks and turns in order
        self.first_yaw = yaw
        self.tracks = {}
        self.looks = [(-1e9, Wish(see) if see is not None else None, 0.0)]
        self.hands = {"left": [(-1e9, None, None, 0.0)], "right": [(-1e9, None, None, 0.0)]}
        self.shown = [(-1e9, True)]
        self.score(-1e9, 0, **pose)
        r = random.Random(name)
        self.blinks, t = [], r.uniform(0.5, 3)
        while t < CLOCK.length + 5:
            self.blinks.append(t)
            t += r.choice([r.uniform(1.6, 3), r.uniform(2.5, 5.5), 0.3])
        self.height = puppet.body.hip + puppet.body.waist + puppet.body.chest + puppet.body.neck + puppet.body.head[1]
        self.still = []                     # times without small movements
        self.also = []                      # changes to the finished pose
        self.holds = []                     # things in its hands
        self.seat = [(-1e9, None)]
        self.steps = []                     # when a foot comes down
        self.place = None                   # only to be seen in these places

    # ---------------------------------------------------------- the score
    def score(self, t, dur=0.35, over=0.0, **o):
        """From `t` on, go to these values. `see` takes points and actors;
        hands take points seen from the puppet, or ("world", x, y, z)."""
        t = t if dur else snap(t)
        for k, v in o.items():
            if k == "see":
                self.looks.append((t, Wish(v) if v is not None else None, dur))
                self.looks.sort(key=lambda q: q[0])
            elif k in ("left", "right"):
                world = isinstance(v, tuple) and len(v) == 4 and v[0] == "world"
                p = None if v is None else v if callable(v) else v[1] if world and callable(v[1]) else np.asarray(v[1:] if world else v, float)
                self.hands[k].append((t, "world" if world else "self", p, dur))
                self.hands[k].sort(key=lambda q: q[0])
            else:
                if k not in self.tracks:
                    self.tracks[k] = Track(getattr(self.base, k) if hasattr(self.base, k) and getattr(self.base, k) is not None else v)
                    if t < -1e8:
                        self.tracks[k] = Track(v)
                        continue
                self.tracks[k].to(t, v, dur, over)
        return self

    def sit(self, t, hip=0.50, forward=0.28, wide=0.12):
        """Sit down at once; `hip=None` stands up again."""
        self.seat.append((snap(t), None if hip is None else (hip, forward, wide)))
        self.seat.sort(key=lambda q: q[0])
        return self

    def hold(self, draw, t0=-1e9, t1=1e9):
        """Draw something with every picture between two times."""
        self.holds.append((snap(t0), snap(t1), draw))
        return self

    def show(self, t, yes=True):
        self.shown.append((snap(t), yes))
        return self

    def turn(self, t, yaw, dur=0.5):
        self.moves.append(("turn", t, dur, yaw))
        self.moves.sort(key=lambda m: m[1])
        return self

    def walk(self, t0, t1, to, step=0.34, yaw=None, lift=0.06, sneak=False, back=False, dip=0.02):
        """Walk to a place, over corners if there is more than one point."""
        to = [to] if np.isscalar(to[0]) else list(to)
        self.moves.append(("walk", t0, t1 - t0, [np.asarray(p if len(p) == 3 else (p[0], None, p[1]), object) for p in to],
                           step, yaw, lift, sneak, back, dip))
        self.moves.sort(key=lambda m: m[1])
        at = self.stand(t0 - 1e-3)[0]
        path = [at] + [np.array([p[0], at[1] if p[1] is None else p[1], p[2]], float) for p in self.moves_to(t0)]
        length = sum(float(np.linalg.norm((b - a) * (1, 0, 1))) for a, b in zip(path, path[1:]))
        n = max(1, round(length / step))
        self.steps += [(t0 + (k + 1) * (t1 - t0) / (n + 1), 0.4 if sneak else 1.0) for k in range(n + 1)]
        return self

    def moves_to(self, t0):
        return [m for m in self.moves if m[0] == "walk" and m[1] == t0][0][3]

    def put(self, t, at, yaw=None):
        """Be somewhere else at once, off screen."""
        self.moves.append(("put", snap(t), 0.0, np.asarray(at, float), yaw))
        self.moves.sort(key=lambda m: m[1])
        return self

    # ------------------------------------------------- where it stands
    def stand(self, t):
        """Place, yaw, feet in the world, and how the legs carry it."""
        at, yaw = self.first.copy(), self.first_yaw
        b = self.puppet.body
        w = 0.1 * b.thick * (b.hip / 0.66) ** 0.5

        def feet(at, yaw):
            r = turn(yaw)
            return [np.array([*(at + r @ np.array([s * w, 0, 0])), yaw + s * 12.0]) for s in (1, -1)]
        f = feet(at, yaw)
        dip, swing, busy = 0.0, 0.0, False
        for m in self.moves:
            kind, t0, dur = m[:3]
            if t < t0:
                break
            if kind == "put":
                at = m[3].copy()
                yaw = yaw if m[4] is None else m[4]
                f = feet(at, yaw)
            elif kind == "turn":
                new = m[3]
                n = max(1, math.ceil(abs(new - yaw) / 70))
                u = clamp((t - t0) / dur)
                goal = feet(at, new)
                out = []
                for i in (0, 1):
                    # One foot after the other.
                    v = clamp((u * 2 - (i if new > yaw else 1 - i)) * 1.0) if n == 1 else clamp(u * 1.6 - 0.6 * i)
                    e = ease(v)
                    q = f[i] + (goal[i] - f[i]) * e
                    q[1] += 0.035 * math.sin(math.pi * v)
                    out.append(q)
                f, yaw = out, mix(yaw, new, ease(u))
            else:
                at, yaw, f, dip, swing = self.step(t, m, at, yaw, f, w)
                busy = t < t0 + dur
                if not busy:
                    dip = swing = 0.0
        return at, yaw, f, dip, swing, busy

    def step(self, t, m, at, yaw, f, w):
        _, t0, dur, points, step, last, lift, sneak, back, dip = m
        path = [at] + [np.array([p[0], at[1] if p[1] is None else p[1], p[2]], float) for p in points]
        flat = [np.array([p[0], 0, p[2]]) for p in path]
        legs = [np.linalg.norm(b - a) for a, b in zip(flat, flat[1:])]
        length = sum(legs)
        n = max(1, round(length / step))
        step = length / n
        sign = -1 if back else 1

        def where(s):
            s = clamp(s, 0, length)
            for a, b, l in zip(path, path[1:], legs):
                if s <= l or b is path[-1]:
                    q = a + (b - a) * (s / max(l, 1e-9))
                    d = (b - a) * sign
                    return q, math.degrees(math.atan2(d[0], d[2]))
                s -= l
        # Each foot rests on the ground until it is its turn.
        beat = dur / (n + 1)
        u = clamp((t - t0) / beat, 0, n + 1)
        final = where(length)[1] if last is None else last
        rest = [0.0, 0.0]
        now = [None, None]
        for k in range(n + 1):
            i = k % 2
            goal = length if k >= n - 1 else step * (k + 1)
            v = clamp(u - k)
            if v <= 0:
                break
            a, e = rest[i], ease(v)
            now = [None, None]
            if v < 1:
                now[i] = (a, goal, e, lift * math.sin(math.pi * v))
            rest[i] = goal
        out, mid = [], 0.0
        for i, s in ((0, 1), (1, -1)):
            if now[i]:
                a, b, e, h = now[i]
                q = mix(a, b, e)
            else:
                q, h, b, a, e = rest[i], 0.0, rest[i], rest[i], 1.0
            p, head = where(q)
            if q < 1e-6 and not now[i]:
                out.append(f[i])
                continue
            p0, h0 = where(a)
            if b >= length - 1e-6:
                head = head + wrap(final - head) * (e if now[i] else 1.0)
            r = turn(head)
            goal = np.array([*(p + r @ np.array([s * w * (0.62 if b < length - 1e-6 else 1.0), 0, 0])), head + s * 10])
            if a < 1e-6 and now[i]:
                start = f[i].copy()
                goal = start + (goal - start) * np.array([1, 1, 1, 1.0])
                goal[3] = start[3] + wrap(head + s * 10 - start[3]) * e
                if e < 1:
                    line = np.array([*(where(b)[0] + r @ np.array([s * w * 0.62, 0, 0]))])
                    goal[:3] = start[:3] + (line - start[:3]) * e
            # Steps of a staircase lift the foot over their edge.
            goal[1] = max(goal[1], where(b)[0][1] if now[i] and where(b)[0][1] > p0[1] and e > 0.3 else goal[1]) + h
            out.append(goal)
        sb = (rest[0] if not now[0] else mix(now[0][0], now[0][1], now[0][2])) * 0.5 + \
             (rest[1] if not now[1] else mix(now[1][0], now[1][1], now[1][2])) * 0.5
        p, head = where(sb)
        turned = ease(clamp((t - t0) / max(min(0.5, dur * 0.3), 1e-3)))
        end = ease(clamp((t - (t0 + dur - min(0.5, dur * 0.3))) / max(min(0.5, dur * 0.3), 1e-3)))
        y = yaw + wrap(head - yaw) * turned
        y = y + wrap(final - y) * end
        phase = math.sin(math.pi * (u % 1.0)) if 0 < u < n + 1 else 0.0
        side = 1 if int(u) % 2 == 0 else -1
        return p, y, out, dip * phase + (0.05 if sneak else 0.0), side * phase * (0.0 if sneak else 1.0)

    def eyes(self, t):
        at = self.stand(t)[0]
        hip = self.tracks["hip"].at(t) if "hip" in self.tracks else self.puppet.body.hip
        return at + np.array([0, self.height - self.puppet.body.hip + hip, 0.0])

    # ----------------------------------------------------- the pose
    def pose(self, t):
        o = {k: v.at(t) for k, v in self.tracks.items()}
        o = {k: tuple(v) if isinstance(v, np.ndarray) else v for k, v in o.items()}
        p = Pose(**{k: v for k, v in o.items() if hasattr(self.base, k)})
        p.extra = {k: v for k, v in o.items() if not hasattr(self.base, k)}
        at, yaw, feet, dip, swing, busy = self.stand(t)
        seed = int(round(t * 12))
        r = random.Random(f"{self.name}{seed}")
        shake = 0.0 if any(a <= t <= b for a, b in self.still) else 1.0
        p.at = (at[0], at[1], at[2])
        p.yaw = yaw
        p.hip = (self.puppet.body.hip if p.hip is None else p.hip) - dip
        root = Place(p.at, turn(yaw))
        if "left_foot" not in self.tracks:
            p.left_foot, p.right_foot = [(*root.inside(q[:3]), q[3] - yaw) for q in feet]
        seat = [q for t0, q in self.seat if t >= t0][-1]
        if seat:
            p.hip = seat[0] + (p.hip - self.puppet.body.hip)
            if "left_foot" not in self.tracks:
                p.left_foot, p.right_foot = (seat[2], 0, seat[1] + 0.02, 8), (-seat[2], 0, seat[1] - 0.02, -8)
        # Hands: points of the world come along only as far as they must.
        for k, s in (("left", 1), ("right", -1)):
            v, seen = None, False
            for t0, frame, point, dur in self.hands[k]:
                if t < t0:
                    break
                e = ease((t - t0) / dur if dur > 0 else 1.0)
                if point is None:
                    b = self.puppet.body
                    q = np.array([s * (b.shoulders + 0.07), (p.hip + b.waist + b.chest - 0.055) - (b.upper + b.lower) * 0.97,
                                  0.05 + 0.16 * s * swing + 0.35 * math.sin(math.radians(p.lean))])
                else:
                    seen = True
                    q = point(t) if callable(point) else point
                    q = root.inside(q) if frame == "world" else q
                v = q if v is None else v + (q - v) * e
            setattr(p, k, tuple(v) if v is not None and (seen or swing) else None)
        # Eyes: from one point to the next by turning, and always past the
        # front. A straight line between two points could go through the head.
        up = self.height - self.puppet.body.hip + p.hip
        v = None
        for t0, wish, dur in self.looks:
            if t < t0:
                break
            d = np.array([0.0, 0.0, 3.0]) if wish is None else root.inside(wish.at(t)) - np.array([0, up, 0])
            far = max(float(np.linalg.norm(d)), 1e-6)
            q = np.array([math.atan2(d[0], d[2]), math.asin(clamp(d[1] / far, -1, 1)), far])
            v = q if v is None else v + (q - v) * ease((t - t0) / dur if dur > 0 else 1.0)
        if len(self.looks) > 1 or self.looks[0][1] is not None:
            y, x, far = v
            p.see = tuple(root.at(far * math.cos(x) * math.sin(y), up + far * math.sin(x), far * math.cos(x) * math.cos(y)))
        # Talking.
        loud = 0.0
        for line in CLOCK.lines:
            if speaks(self.name, line):
                a, b = S(line["id"]), E(line["id"])
                if a - 0.1 <= t <= b + 0.1:
                    o, w, loud = LIPS.at(line, t - a)
                    p.open, p.wide = max(p.open, o), w if o > 0.05 else p.wide
        if loud:
            h = p.head
            p.head = (h[0], h[1] - 4.5 * loud, h[2] + 1.2 * loud * math.sin(t * 2.1))
            p.brows = (p.brows[0] + 0.28 * loud, p.brows[1])
        # Blinking, breathing, and the hand of the animator.
        for b in self.blinks:
            if b <= t < b + 0.25 and shake:
                k = (0.6, 1.0, 0.5)[min(int((t - b) * 12), 2)]
                p.lids = max(p.lids, k) if np.isscalar(p.lids) else tuple(max(q, k) for q in p.lids)
                break
        p.lean += shake * (0.5 * math.sin(t * 1.9 + len(self.name)) + r.uniform(-0.15, 0.15))
        h = p.head
        p.head = (h[0] + shake * (0.8 * math.sin(t * 0.9 + len(self.name)) + r.uniform(-0.3, 0.3)), h[1] + shake * r.uniform(-0.3, 0.3),
                  h[2] + shake * (0.7 * math.sin(t * 0.7 + 2) + r.uniform(-0.25, 0.25)))
        for f in self.also:
            f(p, t)
        return p

    def visible(self, t):
        v = True
        for t0, yes in self.shown:
            if t >= t0:
                v = yes
        return v

    def build(self, pic, t):
        if self.visible(t):
            p = self.pose(t)
            for k, v in p.extra.items():
                setattr(self.puppet, k, int(round(v)) if k == "hat" else v)
            self.puppet.build(pic, p)
            for t0, t1, draw in self.holds:
                if t0 <= t < t1:
                    draw(pic, self, t)

    def palm(self, side):
        """Where a hand is now; after `build`."""
        return self.puppet.arms[0 if side == "left" else 1][4]


def wrap(a):
    return (a + 180) % 360 - 180


class Inspector:
    """The cat. It moves when it likes."""

    def __init__(self, at, yaw=0.0, lids=0.45, head=(0, 0, 0), gaze=(0, 0), tone=1.0, group=0):
        self.name = "cat"
        self.cat = Cat()
        self.cat.tone, self.cat.group = tone, group
        self.place = None
        self.at, self.turned = Track(at), Track(yaw)
        self.tracks = dict(lids=Track(lids), head=Track(head), gaze=Track(gaze), open=Track(0.0), ears=Track(0.0))
        self.shown = [(-1e9, True)]
        r = random.Random(8)
        self.blinks, t = [], 1.0
        while t < CLOCK.length + 5:
            self.blinks.append(t)
            t += r.uniform(2.5, 7)

    visible, show = Actor.visible, Actor.show

    def score(self, t, dur=0.3, over=0.0, **o):
        for k, v in o.items():
            (self.at if k == "at" else self.turned if k == "yaw" else self.tracks[k]).to(t, v, dur, over)
        return self

    def yawn(self, t, dur=1.5):
        self.score(t, 0.35, open=1.0, lids=0.95, ears=0.8)
        self.score(t + dur - 0.35, 0.3, open=0.0, lids=0.5, ears=0.0)
        self.score(t, 0.4, head=(0, -14, 4))
        return self.score(t + dur - 0.3, 0.3, head=(0, 0, 0))

    def eyes(self, t):
        return self.at.at(t) + np.array([0, 0.45, 0.05])

    def build(self, pic, t):
        if not self.visible(t):
            return
        o = {k: v.at(t) for k, v in self.tracks.items()}
        for b in self.blinks:
            if b <= t < b + 0.2:
                o["lids"] = 1.0
        self.cat.build(pic, tuple(self.at.at(t)), self.turned.at(t), tail=0.6 * math.sin(t * 1.3) + 0.3 * math.sin(t * 2.9), **o)


# ---------------------------------------------------------------- cameras
class Camera:
    def __init__(self, eye, aim, zoom=35.0, focus=None, lens=0.01, roll=0.0, fish=None, shake=0.0):
        self.eye, self.aim, self.zoom = Track(eye), Wishes(aim), Track(zoom)
        self.focus = None if focus is None else Wishes(focus)
        self.lens, self.roll, self.fish, self.shake = Track(lens), Track(roll), fish, shake
        self.moving = []

    def to(self, t, dur, eye=None, aim=None, zoom=None, focus=None, lens=None, roll=None):
        for track, v in ((self.eye, eye), (self.zoom, zoom), (self.lens, lens), (self.roll, roll)):
            if v is not None:
                track.to(t, v, dur)
        if aim is not None:
            self.aim.to(t, aim, dur)
        if focus is not None:
            self.focus = self.focus or Wishes(aim if aim is not None else focus)
            self.focus.to(t, focus, dur)
        self.moving.append((t, t + dur))
        return self

    def moves(self, t):
        return self.shake > 0 or any(a <= t <= b for a, b in self.moving)

    def set(self, pic, t):
        eye, aim = self.eye.at(t), self.aim.at(t)
        if self.shake:
            k = self.shake
            eye = eye + k * np.array([math.sin(t * 2.3), math.sin(t * 3.1 + 1), 0]) * 0.01
            aim = aim + k * np.array([math.sin(t * 1.7 + 2), math.sin(t * 2.7), 0]) * 0.012
        pic.aim(eye, aim, self.zoom.at(t), None if self.focus is None else self.focus.at(t), self.lens.at(t), self.roll.at(t))
        if self.fish:
            pic.look.update(fish=1.0, half=self.fish, lens=0.0)


class Wishes:
    """Keys of points and actors."""

    def __init__(self, what):
        self.keys = [(-1e9, Wish(what), 0.0)]

    def to(self, t, what, dur):
        self.keys.append((t, Wish(what), dur))

    def at(self, t):
        v = None
        for t0, w, dur in self.keys:
            if t < t0:
                break
            q = w.at(t)
            v = q if v is None else v + (q - v) * ease((t - t0) / dur if dur > 0 else 1.0)
        return v


# ----------------------------------------------------------------- scenes
class Scene:
    """Places, actors, things that move, and the cuts."""

    def __init__(self, name):
        self.name = name
        self.start, self.end = CLOCK.scenes[name]
        self.actors, self.shots, self.things, self.sounds = [], [], [], []
        self.sets = {}

    def sound(self, t, name, gain=1.0, pan=0.0, **o):
        """Something is to be heard."""
        self.sounds.append(dict(t=float(t), name=name, gain=gain, pan=pan, **o))
        return self

    def actor(self, *a, **o):
        self.actors.append(Actor(*a, **o))
        return self.actors[-1]

    def cat(self, *a, **o):
        self.actors.append(Inspector(*a, **o))
        return self.actors[-1]

    def shot(self, t, camera, place="main", look=None, only=None, without=(), each=None, name=None):
        """From `t` on the film shows this."""
        self.shots.append(dict(t=snap(t), camera=camera, place=place, look=look or {}, only=only, without=without, each=each,
                               name=name or f"{self.name}{len(self.shots) + 1:02d}"))
        return camera

    def pictures(self, first=None, last=None, step=1):
        """(shot, frame, time of the poses, time of the camera, hold)."""
        shots = sorted(self.shots, key=lambda s: s["t"])
        a = round(self.start * FPS) if first is None else first
        b = round(self.end * FPS) if last is None else last
        k = a
        while k < b:
            shot = [s for s in shots if s["t"] <= k / FPS + 1e-6][-1]
            n = HOLD - k % HOLD
            pose = (k - k % HOLD) / FPS
            if shot["camera"].moves(k / FPS) and step == 1:
                n = 1
            yield shot, k, pose, k / FPS, min(n if step == 1 else step, b - k)
            k += n if step == 1 else step

    def draw(self, shot, pose, t):
        """One picture."""
        make = self.sets[shot["place"]]
        if not isinstance(make, Picture):
            pic = Picture()
            make(pic)
            pic.freeze()
            self.sets[shot["place"]] = make = pic
        pic = make.copy()
        pic.look.update(seed=sum(map(ord, shot["name"])) % 997)
        for a in self.actors:
            if (shot["only"] is None or a.name in shot["only"]) and a.name not in shot["without"] and \
                    (a.place is None or shot["place"] in a.place):
                a.build(pic, pose)
        for f in self.things:
            f(pic, pose, shot["place"])
        if shot["each"]:
            shot["each"](pic, pose)
        shot["camera"].set(pic, t)
        pic.look.update({k: v(t) if callable(v) else v for k, v in shot["look"].items()})
        pic.melt()
        return pic
