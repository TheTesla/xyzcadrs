"""Build pictures out of implicit shapes and hand them to the renderer.

A `Picture` holds things; each thing is a field of its own, made of shapes
that are added, cut or melted together. x is right, y is up, z comes towards
the viewer; lengths are meters, angles degrees.
"""

import math
import struct

import numpy as np

BALL, EGG, BOX, LIMB, DRUM, RING, ARC, CONE, WIRE, HALF, PRISM = range(11)
ADD, CUT, COMMON = range(3)
(PLAIN, KNIT, WOOD, STRIPES, BRICK, CHECK, SNOW, MAP, GLOWMAP, PLANKS, FELT, TILES, DOTS, SHADE, STONE, HAIR,
 PAPER, FLAME) = range(18)
SAME = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)


# ---------------------------------------------------------------- numbers
def vec(*a):
    return np.array(a, float)


def unit(a):
    a = np.asarray(a, float)
    return a / max(np.linalg.norm(a), 1e-12)


def mix(a, b, t):
    return a + (b - a) * t


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smooth(t, a=0.0, b=1.0):
    """0 before `a`, 1 after `b`, smooth in between."""
    if a == b:
        return float(t >= a)
    x = clamp((t - a) / (b - a))
    return x * x * (3 - 2 * x)


def rgb(h):
    """A color as people write it, in linear light."""
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x < 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


# ------------------------------------------------------------------ places
def turn(yaw=0.0, pitch=0.0, roll=0.0):
    """Roll around z first, then pitch around x, then yaw around y.
    Positive pitch nods forward, positive yaw looks to the viewer's right
    for a puppet that faces the viewer."""
    a, b, c = (math.radians(x) for x in (yaw, pitch, roll))
    sa, ca, sb, cb, sc, cc = math.sin(a), math.cos(a), math.sin(b), math.cos(b), math.sin(c), math.cos(c)
    y = np.array([[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]])
    x = np.array([[1, 0, 0], [0, cb, -sb], [0, sb, cb]])
    z = np.array([[cc, -sc, 0], [sc, cc, 0], [0, 0, 1]])
    return y @ x @ z


def along(d, side=None):
    """A turn that brings the y axis into direction `d`, z close to `side`."""
    y = unit(d)
    s = np.asarray(side if side is not None else ((0, 0, 1) if abs(y[2]) < 0.9 else (1, 0, 0)), float)
    x = unit(np.cross(y, s))
    return np.stack([x, y, np.cross(x, y)], 1)


class Place:
    """Where something is and how it is turned."""
    __slots__ = ("r", "t")

    def __init__(self, t=(0, 0, 0), r=None):
        self.t = np.asarray(t, float)
        self.r = np.eye(3) if r is None else r

    def __mul__(self, o):
        return Place(self.t + self.r @ o.t, self.r @ o.r)

    def at(self, *p):
        """A point of this place in the world."""
        return self.t + self.r @ np.asarray(p if len(p) == 3 else p[0], float)

    def inside(self, p):
        """A point of the world as seen from here."""
        return self.r.T @ (np.asarray(p, float) - self.t)

    def moved(self, *t):
        return self * Place(t)

    def turned(self, yaw=0.0, pitch=0.0, roll=0.0):
        return Place(self.t, self.r @ turn(yaw, pitch, roll))


# --------------------------------------------------------------- materials
class Stuffs:
    """Materials by name."""

    def __init__(self):
        self.rows, self.names, self.maps, self.sheets = [], {}, {}, []

    def add(self, name, kind=PLAIN, a="#808080", b=None, rough=0.6, f0=0.04, metal=0.0, sheen=0.0, glow=0.0, scale=0.1,
            bump=0.0, map=None, size=(1, 1), shift=(0, 0), extra=0.0, clay=0.0):
        a = rgb(a) if isinstance(a, str) else a
        b = a if b is None else rgb(b) if isinstance(b, str) else b
        row = [kind, *a, *b, rough, f0, metal, sheen, glow, scale, bump, self.sheet(map) if map is not None else -1,
               *size, *shift, extra, clay, 0, 0, 0]
        if name in self.names:
            self.rows[self.names[name]] = row
        else:
            self.names[name] = len(self.rows)
            self.rows.append(row)
        return name

    def sheet(self, picture):
        """Register a PIL picture; returns its number."""
        if isinstance(picture, int):
            return picture
        key = id(picture)
        if key not in self.maps:
            self.maps[key] = len(self.sheets)
            self.sheets.append(picture)
        return self.maps[key]

    def save(self, path):
        with open(path, "wb") as f:
            f.write(struct.pack("<I", len(self.sheets)))
            for p in self.sheets:
                p = p.convert("RGBA")
                f.write(struct.pack("<II", *p.size) + p.tobytes())


STUFF = Stuffs()
stuff = STUFF.add


# ------------------------------------------------------------------ shapes
RADIUS = 16                                             # of a ball, in its row


class Thing:
    """Shapes that share one field."""
    __slots__ = ("place", "rows", "tone", "flags")

    def __init__(self, place, tone, flags):
        self.place, self.rows, self.tone, self.flags = place, [], tone, flags

    def put(self, kind, mat, size, at=(0, 0, 0), rot=None, op=ADD, k=0.0, round=0.0, shell=0.0, twin=False):
        rot = SAME if rot is None else rot.T.ravel() if kind != WIRE else rot
        a, b, c = size
        self.rows.append([kind, op, STUFF.names[mat], k, *at, *rot, a, b, c, 0.0, round, shell, twin, 0.0])
        return self

    def ball(self, r, mat, at=(0, 0, 0), **o):
        return self.put(BALL, mat, (r, r, r), at, **o)

    def egg(self, size, mat, at=(0, 0, 0), **o):
        return self.put(EGG, mat, size, at, **o)

    def box(self, size, mat, at=(0, 0, 0), **o):
        """Full sizes, unlike the renderer."""
        o["round"] = min(o.get("round", 0.0), min(size) / 2)
        return self.put(BOX, mat, tuple(s / 2 for s in size), at, **o)

    def limb(self, p, q, a, b, mat, **o):
        p, q = np.asarray(p, float), np.asarray(q, float)
        l = max(float(np.linalg.norm(q - p)), 1e-4)
        if abs(a - b) > 0.95 * l:
            b = a - math.copysign(0.95 * l, a - b)
        return self.put(LIMB, mat, (a, b, l), p, rot=along(q - p), **o)

    def drum(self, r, h, mat, at=(0, 0, 0), axis=None, **o):
        """Full height."""
        if axis is not None:
            o["rot"] = along(axis)
        return self.put(DRUM, mat, (r, h / 2, r), at, **o)

    def cone(self, low, high, h, mat, at=(0, 0, 0), axis=None, **o):
        if axis is not None:
            o["rot"] = along(axis)
        return self.put(CONE, mat, (low, h / 2, high), at, **o)

    def ring(self, a, b, mat, at=(0, 0, 0), axis=None, **o):
        if axis is not None:
            o["rot"] = along(axis)
        return self.put(RING, mat, (a, b, 0), at, **o)

    def arc(self, a, b, half, mat, at=(0, 0, 0), **o):
        return self.put(ARC, mat, (a, b, math.radians(half)), at, **o)

    def wire(self, p, q, s, a, mat, b=None, **o):
        return self.put(WIRE, mat, (a, a if b is None else b, 0), rot=np.array([*p, *q, *s], float), **o)

    def prism(self, n, r, h, mat, at=(0, 0, 0), **o):
        return self.put(PRISM, mat, (r, h / 2, n), at, **o)

    def half(self, mat, at=(0, 0, 0), up=(0, 1, 0), op=CUT, **o):
        """Cut away everything below a plane."""
        return self.put(HALF, mat, (0, 0, 0), at, rot=along(up), op=op, **o)


class Picture:
    def __init__(self):
        self.things, self.lamps, self.tones, self.base = [], [], [], []
        self.flakes = []
        self.look = dict(eye=(0, 1.2, 4), aim=(0, 1.0, 0), roll=0.0, half=0.25, focus=4.0, lens=0.0, fish=0.0,
                         sky=(0, 0, 0), zenith=(0, 0, 0), ambient=(0.1, 0.1, 0.1), haze=0.0, mist=(0, 0, 0), tone=1.0,
                         samples=4, seed=1, exposure=1.0, bloom=0.05, streak=0.0, vignette=0.3, fringe=0.6, grain=0.02,
                         flash=0.0, fade=0.0, saturation=1.1)

    def thing(self, place=None, tone=1.0, group=0, seen=True, casts=True):
        t = Thing(place or Place(), tone, (1 if seen else 0) + (2 if casts else 0) + 4 * group)
        self.things.append(t)
        return t

    def lamp(self, at, rgb, radius=0.05, aim=None, cone=(-1, -1), shaft=0.0):
        """`rgb` is the light in one direction, `cone` two half angles."""
        d, c = (0, -1, 0), (-1.0, -1.0)
        if aim is not None:
            d = unit(np.asarray(aim, float) - np.asarray(at, float))
            c = (math.cos(math.radians(cone[0])), math.cos(math.radians(cone[1])))
        self.lamps.append([*at, radius, *rgb, *d, *c, shaft, 0, 0, 0])

    def color(self, at, radius, soft=0.3, share=1.0, group=0, plane=False):
        """Color returns here: a ball, or up to `radius` along direction `at`."""
        self.tones.append([float(plane), *at, radius, soft, group, share])

    def aim(self, eye, aim, zoom=35.0, focus=None, lens=0.0, roll=0.0):
        """Camera; `zoom` is a focal length as on a full frame camera."""
        eye, aim = np.asarray(eye, float), np.asarray(aim, float)
        far = float(np.linalg.norm(aim - eye)) if focus is None else \
            float(focus) if np.isscalar(focus) else float(np.dot(np.asarray(focus, float) - eye, unit(aim - eye)))
        self.look.update(eye=tuple(eye), aim=tuple(aim), half=10.125 / zoom, focus=far, lens=lens,
                         roll=math.radians(roll), fish=0.0)

    def melt(self, small=0.22, big=0.40):
        """A flake right in front of the lens would cover the whole picture, so
        it melts on the way there. Radii as shares of half the height."""
        l = self.look
        eye, way = np.array(l["eye"]), unit(np.subtract(l["aim"], l["eye"]))
        for f in self.flakes:
            d, r = float(np.dot(f.place.t - eye, way)), f.rows[0][RADIUS]
            if 0 < d < r / (big * l["half"]):
                f.rows.clear()
            elif 0 < d < r / (small * l["half"]):
                f.rows[0][RADIUS] = r * (big - r / (d * l["half"])) / (big - small)

    def freeze(self):
        """What is there now never changes: pack it once."""
        self.base.append(pack(self.things))
        self.things = []

    def copy(self):
        p = Picture()
        p.look, p.lamps, p.tones, p.base = dict(self.look), list(self.lamps), list(self.tones), list(self.base)
        p.things = list(self.things)
        return p

    def write(self, f, hold=1):
        packs = [*self.base, pack(self.things)]
        things, prims, n = [], [], 0
        for t, p in packs:
            if len(t):
                t = t.copy()
                t[:, 0] += n
                things.append(t)
                prims.append(p)
                n += len(p)
        l = self.look
        look = [*l["eye"], *l["aim"], l["roll"], l["half"], l["focus"], l["lens"], l["fish"], *l["sky"], *l["zenith"],
                *l["ambient"], l["haze"], *l["mist"], l["tone"], l["samples"], l["seed"], l["exposure"], l["bloom"],
                l["streak"], l["vignette"], l["fringe"], l["grain"], l["flash"], l["fade"], l["saturation"]]
        f.write(struct.pack("<8I", 0x38544845, len(look), sum(map(len, things)), n, len(STUFF.rows), len(self.lamps),
                            len(self.tones), hold))
        for a in [look, *things, *prims, STUFF.rows, self.lamps, self.tones]:
            f.write(np.asarray(a, np.float32).tobytes())


def pack(things):
    rows, heads, n = [], [], 0
    for t in things:
        if t.rows:
            heads.append([n, len(t.rows), t.tone, t.flags, *t.place.t, *t.place.r.T.ravel()])
            rows += t.rows
            n += len(t.rows)
    return np.array(heads, np.float32).reshape(-1, 16), np.array(rows, np.float32).reshape(-1, 24)


def bend(a, c, l1, l2, pole):
    """The joint between `a` and `c` of two limbs, towards `pole`; if the
    target is too far, the limb stretches out and the end stays behind."""
    a, c, pole = np.asarray(a, float), np.asarray(c, float), np.asarray(pole, float)
    d = float(np.linalg.norm(c - a))
    e = unit(c - a)
    if d > (l1 + l2) * 0.999:
        d = (l1 + l2) * 0.999
        c = a + e * d
    d = max(d, abs(l1 - l2) * 1.01, 1e-3)
    x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = math.sqrt(max(l1 * l1 - x * x, 0.0))
    side = pole - e * float(np.dot(pole, e))
    if np.linalg.norm(side) < 1e-6:
        side = np.cross(e, (1, 0, 0))
    return a + e * x + unit(side) * h, c
