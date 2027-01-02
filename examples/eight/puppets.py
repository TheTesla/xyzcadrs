"""The puppets: a skeleton that can be posed, and the eight who wear it."""

import math
from dataclasses import dataclass, field, replace

import numpy as np

from kit import *

# ------------------------------------------------------------- materials
SKIN = dict(rough=0.52, f0=0.035, sheen=0.25, clay=0.0011)
stuff("skin_b", a="#e3a184", **SKIN)            # Broemmel, rosy
stuff("skin_r", a="#e2ab8d", **SKIN)            # Ruth
stuff("skin_t", a="#d99a78", **SKIN)            # Tom
stuff("skin_e", a="#c98a63", **SKIN)            # Emil
stuff("skin_m", a="#dfa07c", **SKIN)            # Mia
stuff("skin_y", a="#b97d57", **SKIN)
stuff("skin_v", a="#d8a273", **SKIN)
stuff("skin_s", a="#e6b196", **SKIN)
stuff("skin_x", a="#8a5436", **SKIN)
stuff("skin_h", a="#dca286", **SKIN)
stuff("ears_red", a="#d8583c", **SKIN)
stuff("nose_b", a="#d98468", **SKIN)
stuff("mouth", a="#3a0b0d", rough=0.5)
stuff("tongue", a="#b8434a", rough=0.35, f0=0.05)
stuff("teeth", a="#f0e9d8", rough=0.3, f0=0.05)
stuff("white", a="#f4f1ea", rough=0.12, f0=0.05)
stuff("pupil", a="#070707", rough=0.08, f0=0.06)
for n, c in dict(blue="#3f78a8", brown="#5b3517", green="#4e7a3c", grey="#66757c", dark="#2b1a10").items():
    stuff("iris_" + n, a=c, rough=0.12, f0=0.05)


def wool(name, a, b=None, scale=0.02, bump=0.0045, extra=0.0, sheen=0.9):
    return stuff(name, KNIT, a, b, rough=0.9, f0=0.02, sheen=sheen, scale=scale, bump=bump, extra=extra)


def felt(name, a, b=None, scale=0.012, bump=0.0016, extra=0.7, sheen=1.2):
    return stuff(name, FELT, a, b or a, rough=0.95, f0=0.02, sheen=sheen, scale=scale, bump=bump, extra=extra)


def hair(name, a, b, scale=0.011, bump=0.006):
    return stuff(name, HAIR, a, b, rough=0.7, f0=0.03, sheen=0.8, scale=scale, bump=bump, extra=1.0)


wool("cardigan", "#e0702a")
wool("cardigan_rib", "#b8541c", scale=0.016)
felt("trousers_b", "#5b4a3b", "#4a3b2e")
stuff("slippers", CHECK, "#7d2f2b", "#d9b98a", rough=0.95, sheen=0.8, scale=0.05, extra=0.4)
stuff("sole", a="#3b2c22", rough=0.9)
stuff("shirt_b", a="#e9e2d0", rough=0.85, sheen=0.4, clay=0.0008)
stuff("tie_b", STRIPES, "#24557a", "#d8c04a", rough=0.7, scale=0.03)
hair("hair_b", "#b9b4ab", "#8f8a83")
hair("moustache_b", "#a8a39b", "#77726c")
stuff("button", a="#6b3a1a", rough=0.25, f0=0.05)
stuff("horn", a="#3a1d0e", rough=0.18, f0=0.05)
stuff("foil", a="#c9ccd2", rough=0.24, metal=1.0, scale=0.05, bump=0.0, clay=0.012)


@dataclass
class Body:
    """Sizes of a puppet, in meters."""
    hip: float = 0.66
    thigh: float = 0.31
    shin: float = 0.31
    waist: float = 0.22
    chest: float = 0.26
    neck: float = 0.06
    shoulders: float = 0.19
    upper: float = 0.245
    lower: float = 0.235
    head: tuple = (0.185, 0.21, 0.18)
    eyes: tuple = (0.064, 0.045, 0.047)     # apart, up, radius
    mouth: float = -0.105
    foot: float = 0.075
    hand: float = 1.0
    thick: float = 1.0
    skin: str = "skin_b"
    iris: str = "iris_blue"


@dataclass
class Pose:
    at: tuple = (0, 0, 0)
    yaw: float = 0.0
    hip: float = None                       # height of the hips, if not standing
    lean: float = 0.0
    side: float = 0.0
    twist: float = 0.0
    head: tuple = (0, 0, 0)                 # yaw, pitch, roll against the chest
    gaze: tuple = (0, 0)                    # yaw, pitch against the head
    see: tuple = None                       # or a point in the world to look at
    lids: float = 0.22                      # 0 wide open, 1 shut
    brows: tuple = (0.0, 0.0)               # up, and angry (+) or worried (-)
    open: float = 0.0                       # mouth
    wide: float = 0.5
    smile: float = 0.1
    left: tuple = None                      # hands, seen from the puppet's place
    right: tuple = None
    left_way: tuple = None                  # where the fingers point, in the same way
    right_way: tuple = None
    left_palm: tuple = None                 # where the back of the hand points
    right_palm: tuple = None
    left_fist: float = 0.25                 # 0 flat, 1 fist
    right_fist: float = 0.25
    left_point: float = 0.0                 # the first finger stays straight
    right_point: float = 0.0
    left_elbow: tuple = (0.6, -0.5, -0.5)
    right_elbow: tuple = (-0.6, -0.5, -0.5)
    long: float = 1.0                       # arms that stretch: they are short and heads are big
    left_foot: tuple = (0.1, 0.0, 0.0, 12.0)    # x, y, z, turned out
    right_foot: tuple = (-0.1, 0.0, 0.0, -12.0)
    knees: tuple = (0, 0.1, 1)
    extra: dict = field(default_factory=dict)

    def but(self, **o):
        return replace(self, **o)


class Puppet:
    """Left and right are those of the viewer when the puppet looks at them:
    +x is the puppet's own left hand."""
    body = Body()
    group = 0
    tone = 1.0

    def __init__(self, **o):
        self.body = replace(self.body, **o)

    # ------------------------------------------------------ the skeleton
    def build(self, pic, pose, seen=True):
        b, p = self.body, pose
        self.pic, self.pose = pic, pose
        new = lambda place=None, **o: pic.thing(place, tone=self.tone, group=self.group, seen=seen, **o)
        self.new = new
        root = Place(p.at, turn(p.yaw))
        hip = b.hip if p.hip is None else p.hip
        # Feet that do not reach the floor pull the hips down.
        feet = [root.at(*f[:3]) + np.array([0, b.foot, 0]) for f in (p.left_foot, p.right_foot)]
        hips = root * Place((0, hip, 0), turn(p.twist * 0.2, p.lean * 0.35, p.side * 0.35))
        waist = hips.moved(0, b.waist, 0).turned(p.twist * 0.8, p.lean * 0.65, p.side * 0.65)
        neck = waist.moved(0, b.chest, 0)
        head = self.look(p, neck)
        self.root, self.hips, self.waist, self.neck, self.head = root, hips, waist, neck, head
        # arms
        self.arms = []
        upper, lower = b.upper * p.long, b.lower * p.long
        for s, hand, way, palm, pole in ((1, p.left, p.left_way, p.left_palm, p.left_elbow),
                                         (-1, p.right, p.right_way, p.right_palm, p.right_elbow)):
            a = waist.at(s * b.shoulders, b.chest - 0.055, 0)
            c = root.at(*hand) if hand is not None else a + root.r @ np.array([s * 0.07, -(upper + lower) * 0.97, 0.05])
            e, c = bend(a, c, upper, lower, root.r @ np.array(pole, float))
            way = unit(c - e) if way is None else unit(root.r @ np.array(way, float))
            back = root.r @ np.array(palm if palm is not None else (s * 1.0, 0.25, 0.25), float)
            self.arms.append((s, a, e, c, Place(c, hand_frame(way, back, s))))
        self.legs = []
        for s, f, foot in ((1, p.left_foot, feet[0]), (-1, p.right_foot, feet[1])):
            a = hips.at(s * 0.085 * b.thick, -0.02, 0)
            k, foot = bend(a, foot, b.thigh, b.shin, root.r @ np.array(p.knees, float))
            self.legs.append((s, a, k, foot, Place(foot, root.r @ turn(f[3], f[4] if len(f) > 4 else 0))))
        self.dress()
        self.face()
        return self

    def look(self, p, neck):
        b = self.body
        yaw, pitch, roll = p.head
        self.eye_way = p.gaze
        if p.see is not None:
            # The head does most of the turning, the eyes the rest.
            base = neck.moved(0, b.neck + b.head[1] * 0.82, 0)
            d = unit(base.inside(p.see))
            y, x = math.degrees(math.atan2(d[0], d[2])), -math.degrees(math.asin(clamp(d[1], -1, 1)))
            # Nobody can look behind: on the way there the head comes back to
            # the front, or it would jump from one shoulder to the other.
            can = smooth(180 - abs(y), 0, 55)
            hy, hx = clamp(y * 0.68, -70, 70) * can, clamp(x * 0.58, -30, 40) * can
            yaw, pitch = yaw + hy, pitch + hx
            self.eye_way = (p.gaze[0] + clamp(y - yaw, -38, 38) * can, p.gaze[1] + clamp(x - pitch, -28, 28) * can)
        return neck * Place((0, b.neck * 0.3, 0), turn(yaw, pitch, roll)) * Place((0, b.neck * 0.7 + b.head[1] * 0.82, 0.012))

    # ------------------------------------------------------------ face
    def skin_at(self, x, y):
        """How far in front the face is, seen from the middle of the head."""
        a, b, c = self.body.head
        return c * math.sqrt(max(1 - (x / a) ** 2 - (y / b) ** 2, 0.02))

    def skull(self, t):
        b = self.body
        t.egg(b.head, b.skin)
        # cheeks and chin
        t.egg((0.075, 0.066, 0.06), b.skin, (0.085, b.mouth + 0.045, self.skin_at(0.085, b.mouth + 0.045) - 0.045),
              twin=True, k=0.06)
        t.egg((0.062, 0.05, 0.05), b.skin, (0, b.mouth - 0.055, self.skin_at(0, b.mouth - 0.055) - 0.032), k=0.05)

    def nose(self, t):
        b = self.body
        t.egg((0.04, 0.043, 0.045), b.skin, (0, -0.015, self.skin_at(0, -0.015) + 0.016), k=0.018)

    def ears(self, t):
        b = self.body
        t.egg((0.02, 0.05, 0.034), b.skin, (b.head[0] + 0.004, -0.005, -0.012), rot=turn(18), twin=True, k=0.012)
        t.egg((0.014, 0.032, 0.02), b.skin, (b.head[0] + 0.02, -0.003, -0.002), rot=turn(18), twin=True, op=CUT, k=0.012)

    def lips(self, t):
        """The mouth is cut into the face."""
        b, p, m = self.body, self.pose, self.mouth_scale
        w = (0.036 + 0.034 * p.wide + 0.014 * max(p.smile, 0)) * m
        y, up = b.mouth, 0.026 * p.smile * m
        h = (0.004 + 0.042 * p.open * (1.15 - 0.3 * p.wide)) * m
        h = min(h, (y - 0.55 * up + self.jaw * b.head[1]) / 1.4)
        z = self.skin_at(0, y) + self.front(0, y)
        r = 0.0036 + 0.003 * p.open
        # Three points of a curve that a knife draws into the face.
        # An O has no corners.
        c = w * (1 - 0.48 * p.open * (1 - min(max(p.wide, 0), 1)))
        t.wire((-c, y + up, z), (0, y - up * 1.5, z), (c, y + up, z), r, "mouth", op=CUT, k=0.004, round=0.045)
        top = max(y - up * 0.25 + r * 0.5, y - up * 0.55 + h * 0.6)
        if p.open > 0.04:
            # The lips part along this line, more and more from the corners to
            # the middle. A little open the lower lip is as round as the line,
            # wide open the upper one stays as bent as it. It goes deep: the
            # chin is further back than the lips are.
            g = min(h, 0.90 * w)
            f = smooth(g / m, 0.012, 0.036)
            by = top - g + f * (0.28 * (y + up + r - top) + (g - r) / 2)
            t.wire((c, y + up, z), (c * (0.5 + 0.25 * f), by, z), (0, top - g, z), r, "mouth", g, op=CUT, k=0.006, round=0.075, twin=True)
            if h > g * 1.01:
                t.wire((0, top - g, z), (0, top - h, z), (0, top - 2 * h + g, z), g, "mouth", op=CUT, k=0.006, round=0.075)
        self.mouth_size = (w, h, top - h, z)

    mouth_scale = 1.0
    jaw = 0.95                                          # how far down a mouth may open: a part of the head
    bush = None                                         # a full beard: half axes and middle of its egg

    def front(self, x, y):
        return 0.018

    def face_at(self, y):
        """How far in front the middle of the face is, with chin and beard."""
        m = self.body.mouth - 0.055
        eggs = [((0, 0.05, 0.05), (0, m, self.skin_at(0, m) - 0.032))] + ([self.bush] if self.bush else [])
        return max([self.skin_at(0, y)] + [c[2] + r[2] * math.sqrt(max(1 - ((y - c[1]) / r[1]) ** 2, 0)) for r, c in eggs])

    def inner_mouth(self):
        w, h, y, z = self.mouth_size
        if self.pose.open > 0.12:
            t = self.new(self.head)
            # The teeth look out under the upper lip, never more than a third
            # of the way, and never as far in front as the lips.
            far = min(0.14 * h + 0.016, 0.64 * h)
            self.teeth(t, w, y + h - far + 0.016, z - 0.008 * (1 - smooth(self.pose.open, 0.15, 0.75)))
            # The tongue lies on the floor of the mouth. Towards the chin the
            # face goes back, and the tongue has to stay behind it.
            low = y - 0.52 * h
            t.egg((w * 0.55, min(0.017, 0.40 * h), 0.022), "tongue", (0, low, self.face_at(low) - 0.025))

    def teeth(self, t, w, y, z):
        t.egg((w * 0.72, 0.016, 0.03), "teeth", (0, y, z - 0.046))

    def eyes(self):
        b, p, new = self.body, self.pose, self.new
        ex, ey, r = b.eyes
        z = self.skin_at(ex, ey) - r * 0.30
        gy, gx = self.eye_way
        for s in (1, -1):
            e = self.head.moved(s * ex, ey, z)
            # Both eyes meet a little in front.
            way = e.turned(gy - s * 2.5, gx)
            t = new(way)
            t.ball(r, "white")
            t.ball(r * 0.62, b.iris, (0, 0, r * 0.435))
            t.ball(r * 0.36, "pupil", (0, 0, r * 0.705))
            lid = p.lids if np.isscalar(p.lids) else p.lids[0 if s > 0 else 1]
            # The upper lid turns down over the ball, the lower one a little up.
            t = new(e.turned(0, -62 + 122 * lid, s * p.brows[1] * -9))
            t.ball(r * 1.075, b.skin)
            t.half(b.skin, k=0.006)
            t = new(e.turned(0, 42 - 30 * lid - 10 * max(p.smile, 0)))
            t.ball(r * 1.06, b.skin)
            t.half(b.skin, up=(0, -1, 0), k=0.006)

    def brows(self, mat, r=0.017, length=0.048, up=0.0):
        b, p = self.body, self.pose
        ex, ey, er = b.eyes
        t = self.new(self.head)
        y = ey + er * 1.45 + up + 0.026 * p.brows[0]
        tilt = 0.024 * p.brows[1]
        for s in (1, -1):
            a = (s * (ex - length * 0.95), y - tilt, 0)
            c = (s * (ex + length * 0.95), y - 0.012 + tilt * 0.6, 0)
            m = (s * ex, y + 0.014, 0)
            pts = [(q[0], q[1], self.skin_at(q[0], q[1]) + r * 0.55) for q in (a, c, m)]
            t.limb(pts[0], pts[2], r * 0.85, r, mat)
            t.limb(pts[2], pts[1], r, r * 0.55, mat, k=0.012)

    def face(self):
        t = self.new(self.head)
        self.skull(t)
        self.nose(t)
        self.ears(t)
        self.beard(t)
        self.lips(t)
        self.inner_mouth()
        self.eyes()
        self.hair()

    def beard(self, t):
        pass

    def hair(self):
        pass

    # ---------------------------------------------------------- clothes
    def arm(self, s, a, e, c, mat, r=(0.058, 0.05, 0.043), cuff=None):
        k = self.body.thick
        t = self.new()
        t.limb(a, e, r[0] * k, r[1] * k, mat)
        t.limb(e, c, r[1] * k, r[2] * k, mat, k=0.02)
        if cuff:
            d = unit(c - e)
            t.limb(c - d * 0.03, c + d * 0.006, r[2] * k + 0.006, r[2] * k + 0.005, cuff, k=0.004)

    def hand(self, place, s, fist, point, skin=None):
        """A palm, three fingers and a thumb."""
        h, skin = self.body.hand, skin or self.body.skin
        t = self.new(place)
        t.egg((0.036 * h, 0.042 * h, 0.020 * h), skin, (0, 0.036 * h, 0))
        for i, x in enumerate((0.024, 0.0, -0.023)):
            f = fist * (1 - point) if i == 0 else fist
            r, l1, l2 = 0.0125 * h, 0.030 * h, 0.032 * h
            p = np.array([x * h * s, 0.066 * h, 0.0])
            a1, a2 = math.radians(12 + 78 * f), math.radians(24 + 176 * f)
            spread = s * (0.10 - i * 0.10) * (1 - f)
            q = p + l1 * np.array([spread, math.cos(a1), -math.sin(a1)])
            o = q + l2 * np.array([spread, math.cos(a2), -math.sin(a2)])
            t.limb(p, q, r * 1.05, r, skin, k=0.012)
            t.limb(q, o, r, r * 0.88, skin, k=0.006)
        # thumb
        p = np.array([s * 0.030 * h, 0.020 * h, -0.004 * h])
        q = p + np.array([s * 0.026, 0.020, -0.010 - 0.012 * fist]) * h
        o = q + np.array([s * (0.012 - 0.022 * fist), 0.024, -0.008 - 0.014 * fist]) * h
        t.limb(p, q, 0.0155 * h, 0.0135 * h, skin, k=0.014)
        t.limb(q, o, 0.0135 * h, 0.0115 * h, skin, k=0.006)

    def hands(self, skin=None):
        p = self.pose
        for (s, a, e, c, place), fist, point in zip(self.arms, (p.left_fist, p.right_fist), (p.left_point, p.right_point)):
            self.hand(place, s, fist, point, skin)

    def leg(self, a, k, f, mat, r=(0.088, 0.070, 0.060)):
        w = self.body.thick
        t = self.new()
        t.limb(a, k, r[0] * w, r[1] * w, mat)
        t.limb(k, f - np.array([0, 0.02, 0]), r[1] * w, r[2] * w, mat, k=0.02)

    def shoe(self, foot, mat, sole="sole", size=1.0):
        h = self.body.foot
        t = self.new(foot)
        t.egg((0.056 * size, 0.046 * size, 0.088 * size), mat, (0, -h + 0.050 * size, 0.045 * size))
        t.egg((0.050 * size, 0.055 * size, 0.055 * size), mat, (0, -h + 0.058 * size, -0.01), k=0.03)
        t.half(mat, (0, -h + 0.016, 0))
        t = self.new(foot)
        t.egg((0.060 * size, 0.05, 0.096 * size), sole, (0, -h + 0.012, 0.034 * size))
        t.half(sole, (0, -h + 0.0, 0))
        t.half(sole, (0, -h + 0.022, 0), up=(0, -1, 0))

    def dress(self):
        pass


def hand_frame(way, back, s):
    """y along the fingers, -z towards the palm."""
    y = unit(way)
    x = np.cross(y, back)
    if np.linalg.norm(x) < 1e-4:
        x = np.cross(y, (0.3, 0.2, 1))
    x = unit(x)
    return np.stack([x, y, np.cross(x, y)], 1)


class Broemmel(Puppet):
    body = Body(hip=0.62, thigh=0.29, shin=0.28, waist=0.24, chest=0.25, shoulders=0.195, thick=1.08,
                head=(0.18, 0.205, 0.178), skin="skin_b", iris="iris_blue", eyes=(0.062, 0.030, 0.046), mouth=-0.118)
    hat = 0                                  # how many hats of foil
    stethoscope = False

    def nose(self, t):
        t.egg((0.050, 0.046, 0.055), "nose_b", (0, -0.030, self.skin_at(0, -0.030) + 0.022), k=0.014)

    def beard(self, t):
        pass

    def hair(self):
        b, p, new = self.body, self.pose, self.new
        self.brows("hair_b", 0.019, 0.046, up=0.012)
        # A wreath of hair around the bald head.
        t = new(self.head)
        for s in (1, -1):
            t.egg((0.040, 0.066, 0.075), "hair_b", (s * 0.158, 0.035, -0.052), rot=turn(s * 14, -12), k=0.03)
            t.egg((0.060, 0.070, 0.050), "hair_b", (s * 0.088, 0.000, -0.145), rot=turn(s * -24), k=0.04)
        t.egg((0.07, 0.07, 0.045), "hair_b", (0, -0.008, -0.158), k=0.04)
        # Three hairs on top, combed across.
        t = new(self.head)
        for i, z in enumerate((0.03, 0.0, -0.03)):
            t.wire((-0.075, 0.190, z), (0.0, 0.245 - 0.01 * i, z + 0.01), (0.085, 0.182, z + 0.015), 0.0042, "hair_b", 0.002)
        # The moustache moves with the upper lip.
        t = new(self.head)
        y = b.mouth + 0.040 + 0.006 * p.open
        z = self.skin_at(0.02, y) + 0.030
        lift = 0.018 * p.smile - 0.004
        for s in (1, -1):
            t.limb((s * 0.016, y, z), (s * 0.058, y - 0.006 + lift * 0.4, z - 0.010), 0.023, 0.022, "moustache_b", k=0.012)
            t.limb((s * 0.058, y - 0.006 + lift * 0.4, z - 0.010), (s * 0.104, y - 0.012 + lift, z - 0.045), 0.022, 0.006,
                   "moustache_b", k=0.014)
        self.glasses()
        for i in range(self.hat):
            self.foil(i)

    def glasses(self):
        ex, ey, r = self.body.eyes
        z = self.skin_at(ex, ey) + r * 0.72
        t = self.new(self.head)
        t.ring(r * 1.30, 0.0062, "horn", (ex + 0.003, ey - 0.002, z), axis=(0.10, 0.02, 1), twin=True)
        t.arc(0.018, 0.0055, 75, "horn", (0, ey + 0.000, z + 0.005))
        t.limb((ex + r * 1.25, ey + 0.012, z - 0.006), (self.body.head[0] + 0.010, ey + 0.014, -0.01), 0.0055, 0.0055, "horn", twin=True)

    def foil(self, i):
        """A hat folded from household foil."""
        h = self.head.moved(0.004 * i, 0.142 + 0.035 * i, -0.016).turned(20 * i, -7 + 5 * i, 4 - 9 * i)
        t = self.new(h)
        k = 1 - 0.06 * i
        t.cone(0.190 * k, 0.035, 0.20, "foil", (0, 0.10, 0), round=0.012, shell=0.004)
        t.ring(0.190 * k, 0.012, "foil", (0, 0.008, 0), k=0.01)
        t.cone(0.045, 0.004, 0.06, "foil", (0.006, 0.225, 0), rot=turn(0, 0, -14), round=0.003, k=0.02)

    def dress(self):
        b, p, new = self.body, self.pose, self.new
        t = new(self.waist)
        # A round belly in a cardigan.
        t.egg((0.215, 0.215, 0.195), "cardigan", (0, -0.090, 0.030))
        t.egg((0.185, 0.19, 0.150), "cardigan", (0, 0.075, -0.004), k=0.12)
        t.limb((-0.15, 0.185, -0.01), (0.15, 0.185, -0.01), 0.055, 0.055, "cardigan", k=0.06)
        t.egg((0.10, 0.20, 0.10), "cardigan", (0, 0.185, 0.145), rot=turn(0, -18), op=CUT, k=0.02)
        t = new(self.waist)
        t.ring(0.197, 0.020, "cardigan_rib", (0, -0.245, 0.022), k=0.02)
        # Shirt and tie in the opening.
        t = new(self.waist)
        t.egg((0.150, 0.18, 0.130), "shirt_b", (0, 0.085, 0.002))
        t.limb((0, 0.20, 0.0), (0, 0.262, 0.004), 0.074, 0.064, "shirt_b", k=0.04)
        t = new(self.waist)
        for s in (1, -1):
            t.box((0.062, 0.036, 0.010), "shirt_b", (s * 0.038, 0.238, 0.078), rot=turn(s * 26, -30, s * -32), round=0.004)
        t = new(self.waist)
        t.egg((0.019, 0.016, 0.014), "tie_b", (0, 0.212, 0.104))
        t.egg((0.026, 0.080, 0.012), "tie_b", (0, 0.134, 0.134), rot=turn(0, -12), k=0.01)
        # Buttons down the belly.
        t = new(self.waist)
        for y in (0.005, -0.065, -0.135):
            z = 0.030 + 0.195 * math.sqrt(max(1 - ((y + 0.09) / 0.215) ** 2, 0)) + 0.002
            t.drum(0.013, 0.008, "button", (0.0, y, z), axis=(0, (y + 0.09) * 1.5, 1), round=0.003)
        t = new(self.hips)
        t.egg((0.172, 0.11, 0.150), "trousers_b", (0, 0.015, 0.008))
        for (s, a, e, c, hand) in self.arms:
            self.arm(s, a, e, c, "cardigan", cuff="cardigan_rib")
        for (s, a, k, f, foot) in self.legs:
            self.leg(a, k, f, "trousers_b")
            self.shoe(foot, "slippers")
        self.hands()


# ------------------------------------------------------------------- Ruth
hair("curls", "#f6f3ee", "#d9d3ca", scale=0.02, bump=0.004)
stuff("leather", a="#2b1d18", rough=0.36, f0=0.055, sheen=0.1, clay=0.0022)
stuff("zip", a="#c9b27a", rough=0.3, metal=1.0)
wool("turtle", "#e8b81f", scale=0.017)
felt("jeans", "#2f4b70", "#243a58", sheen=0.5)
stuff("boots", a="#4a2b1b", rough=0.4, f0=0.05, clay=0.0018)
stuff("red_frame", a="#c3161c", rough=0.16, f0=0.05)
stuff("gold", a="#e0aa3e", rough=0.25, metal=1.0)


def spread(n):
    """Points all over a ball."""
    for i in range(n):
        y = 1 - 2 * (i + 0.5) / n
        r, a = math.sqrt(1 - y * y), i * 2.399963
        yield r * math.sin(a), y, r * math.cos(a)


class Ruth(Puppet):
    body = Body(hip=0.60, thigh=0.275, shin=0.27, waist=0.19, chest=0.22, neck=0.05, shoulders=0.155, upper=0.215,
                lower=0.205, head=(0.150, 0.172, 0.150), skin="skin_r", iris="iris_brown", eyes=(0.053, 0.022, 0.040),
                mouth=-0.090, foot=0.07, hand=0.92, thick=0.86)

    def nose(self, t):
        t.egg((0.030, 0.036, 0.042), self.body.skin, (0, -0.022, self.skin_at(0, -0.022) + 0.016), k=0.016)

    def beard(self, t):
        # Laughter lines.
        for s in (1, -1):
            x, y = s * 0.072, self.body.mouth + 0.030
            t.arc(0.040, 0.0022, 55, self.body.skin, (x - s * 0.026, y - 0.006, self.skin_at(x, y) + 0.020),
                  rot=turn(s * 22, 0, s * -84), op=CUT, k=0.006)

    def hair(self):
        new, (a, b, c) = self.new, self.body.head
        self.brows("curls", 0.0105, 0.036, up=0.006)
        for part in range(3):
            t = new(self.head)
            for i, (x, y, z) in enumerate(spread(46)):
                # Not over the face, and not under the chin.
                if y < -0.35 or (z > 0.30 and y < 0.60) or (z > -0.05 and y < -0.02) or i % 3 != part:
                    continue
                r = 0.040 + 0.010 * ((i * 7) % 5) / 4
                t.ball(r, "curls", (x * a * 1.10, y * b * 1.08 + 0.012, z * c * 1.10 - 0.010), k=0.010)
        ex, ey, r = self.body.eyes
        z = self.skin_at(ex, ey) + r * 0.85
        t = new(self.head)
        t.ring(r * 1.22, 0.0058, "red_frame", (ex + 0.002, ey - 0.008, z), axis=(0.10, 0.05, 1), twin=True)
        t.arc(0.014, 0.005, 75, "red_frame", (0, ey - 0.006, z + 0.004))
        t.limb((ex + r * 1.2, ey + 0.004, z - 0.006), (a + 0.006, ey + 0.010, -0.01), 0.005, 0.005, "red_frame", twin=True)
        t = new(self.head)
        t.ball(0.009, "gold", (a + 0.016, -0.052, 0.004), twin=True)

    def dress(self):
        new = self.new
        t = new(self.waist)
        t.egg((0.150, 0.165, 0.118), "turtle", (0, 0.045, 0.004))
        t.egg((0.140, 0.10, 0.112), "turtle", (0, -0.115, 0.004), k=0.08)
        t.limb((0, 0.18, 0), (0, 0.232, 0.006), 0.062, 0.058, "turtle", k=0.03)
        t.ring(0.050, 0.019, "turtle", (0, 0.232, 0.006), k=0.01)
        # The jacket is open in front.
        t = new(self.waist)
        t.egg((0.172, 0.195, 0.140), "leather", (0, 0.030, 0.0))
        t.egg((0.168, 0.12, 0.136), "leather", (0, -0.110, 0.0), k=0.08)
        t.limb((-0.125, 0.160, -0.004), (0.125, 0.160, -0.004), 0.050, 0.050, "leather", k=0.05)
        t.box((0.115, 0.62, 0.30), "leather", (0, 0.0, 0.16), rot=turn(0, 0, 0), round=0.03, op=CUT, k=0.012)
        t.half("leather", (0, -0.20, 0), k=0.01)
        t.egg((0.09, 0.10, 0.09), "leather", (0, 0.245, 0.02), op=CUT, k=0.01)
        t = new(self.waist)
        for s in (1, -1):
            # Lapels and zippers.
            t.box((0.052, 0.115, 0.014), "leather", (s * 0.083, 0.120, 0.121), rot=turn(s * 34, -16, s * -16), round=0.006)
            t.limb((s * 0.063, 0.045, 0.130), (s * 0.062, -0.19, 0.122), 0.0045, 0.0045, "zip")
            t.box((0.050, 0.007, 0.008), "zip", (s * 0.104, -0.085, 0.111), rot=turn(s * 42, 0, s * 22), round=0.003)
        t = new(self.hips)
        t.egg((0.138, 0.095, 0.115), "jeans", (0, 0.0, 0.0))
        for (s, a, e, c, hand) in self.arms:
            self.arm(s, a, e, c, "leather", r=(0.054, 0.046, 0.040))
        for (s, a, k, f, foot) in self.legs:
            self.leg(a, k, f, "jeans")
            self.shoe(foot, "boots", size=0.92)
        self.hands()


# ------------------------------------------------------------ Tom and Emil
stuff("flannel", CHECK, "#a8231f", "#2a1512", rough=0.92, sheen=0.8, scale=0.075, extra=0.25)
hair("beard_t", "#6b3a1c", "#3f2110", scale=0.014, bump=0.007)
hair("hair_t", "#5e3319", "#38200f", scale=0.014, bump=0.007)
stuff("sneaker", a="#d8d3c6", rough=0.6)
stuff("sneaker_sole", a="#f3f0e8", rough=0.5)
stuff("belt", a="#3a2418", rough=0.4)
wool("sweater_e", "#8fc1d9", scale=0.018)
hair("hair_e", "#1d1512", "#0d0908", scale=0.02, bump=0.008)
stuff("apron", DOTS, "#f4eee0", "#d8404a", rough=0.85, sheen=0.4, scale=0.045)
felt("trousers_e", "#8a7a5c", "#75674c")


class Tom(Puppet):
    body = Body(hip=0.80, thigh=0.385, shin=0.37, waist=0.25, chest=0.28, neck=0.06, shoulders=0.235, upper=0.285,
                lower=0.27, head=(0.175, 0.195, 0.172), skin="skin_t", iris="iris_green", eyes=(0.058, 0.036, 0.042),
                mouth=-0.098, foot=0.08, hand=1.22, thick=1.22)

    bush = (0.160, 0.125, 0.135), (0, -0.125, 0.052)

    def front(self, x, y):
        return 0.040

    def beard(self, t):
        b = self.body
        t.egg(self.bush[0], "beard_t", self.bush[1], k=0.02)
        t.egg((0.120, 0.085, 0.090), "beard_t", (0, -0.215, 0.060), k=0.05)
        # Face above the beard, and the moustache.
        t.egg((0.052, 0.030, 0.030), b.skin, (0.085, -0.030, self.skin_at(0.085, -0.03) + 0.004), twin=True, k=0.02)
        y = b.mouth + 0.032
        t.limb((0.012, y, self.skin_at(0, y) + 0.040), (0.070, y - 0.016, self.skin_at(0.07, y) + 0.036), 0.020, 0.013,
               "beard_t", twin=True, k=0.008)

    def hair(self):
        new, (a, b, c) = self.new, self.body.head
        self.brows("hair_t", 0.0155, 0.042, up=0.004)
        t = new(self.head)
        t.egg((a * 1.07, b * 0.80, c * 1.06), "hair_t", (0, 0.062, -0.030))
        t.box((0.34, 0.30, 0.30), "hair_t", (0, -0.060, 0.150), rot=turn(0, -14), round=0.05, op=CUT, k=0.02)
        for i, (x, z, w) in enumerate(((-0.07, 0.10, -30), (0.0, 0.125, 5), (0.075, 0.095, 35), (-0.02, 0.05, -10), (0.05, 0.02, 20))):
            t.egg((0.048, 0.036, 0.062), "hair_t", (x, 0.175 - 0.006 * i, z), rot=turn(w, -24), k=0.03)

    def dress(self):
        new = self.new
        t = new(self.waist)
        t.egg((0.225, 0.225, 0.172), "flannel", (0, 0.055, 0.006))
        t.egg((0.205, 0.17, 0.170), "flannel", (0, -0.135, 0.016), k=0.12)
        t.limb((-0.185, 0.205, -0.01), (0.185, 0.205, -0.01), 0.070, 0.070, "flannel", k=0.07)
        t = new(self.waist)
        for s in (1, -1):
            t.box((0.085, 0.045, 0.014), "flannel", (s * 0.052, 0.262, 0.086), rot=turn(s * 26, -34, s * -30), round=0.006)
        t = new(self.waist)
        for y in (0.16, 0.06, -0.04, -0.14):
            z = 0.006 + 0.172 * math.sqrt(max(1 - ((y - 0.055) / 0.225) ** 2, 0.1))
            t.drum(0.010, 0.006, "button", (0, y, max(z, 0.016 + 0.17 * math.sqrt(max(1 - ((y + 0.135) / 0.17) ** 2, 0))) + 0.002),
                   axis=(0, 0.1, 1), round=0.002)
        t = new(self.hips)
        t.egg((0.190, 0.115, 0.150), "jeans", (0, 0.0, 0.005))
        t.drum(0.192, 0.040, "belt", (0, 0.066, 0.006), round=0.01)
        for (s, a, e, c, hand) in self.arms:
            self.arm(s, a, e, c, "flannel", r=(0.062, 0.054, 0.046))
        for (s, a, k, f, foot) in self.legs:
            self.leg(a, k, f, "jeans", r=(0.084, 0.068, 0.058))
            self.shoe(foot, "boots", size=1.2)
        self.hands()


class Emil(Puppet):
    body = Body(hip=0.76, thigh=0.365, shin=0.355, waist=0.22, chest=0.25, neck=0.075, shoulders=0.178, upper=0.265,
                lower=0.255, head=(0.155, 0.192, 0.158), skin="skin_e", iris="iris_dark", eyes=(0.053, 0.034, 0.042),
                mouth=-0.098, foot=0.078, hand=1.05, thick=0.90)
    apron = True

    def nose(self, t):
        t.egg((0.030, 0.050, 0.044), self.body.skin, (0, -0.018, self.skin_at(0, -0.018) + 0.018), k=0.018)

    def hair(self):
        new, (a, b, c) = self.new, self.body.head
        self.brows("hair_e", 0.0125, 0.040, up=0.004)
        for part in range(2):
            t = new(self.head)
            for i, (x, y, z) in enumerate(spread(38)):
                if y < 0.05 or (z > 0.35 and y < 0.66) or (z > 0.0 and y < 0.30) or i % 2 != part:
                    if not (z < -0.25 and y > -0.42) or i % 2 != part:
                        continue
                t.ball(0.043, "hair_e", (x * a * 1.05, y * b * 1.05 + 0.010, z * c * 1.05 - 0.008), k=0.016)
        # A little beard at the chin.
        t = new(self.head)
        w, h, y, z = self.mouth_size
        y = min(self.body.mouth - 0.060, y - h - 0.026)
        t.egg((0.030, 0.022, 0.018), "hair_e", (0, y, self.face_at(y) + 0.004))

    def dress(self):
        new = self.new
        t = new(self.waist)
        t.egg((0.168, 0.20, 0.122), "sweater_e", (0, 0.050, 0.0))
        t.egg((0.148, 0.14, 0.118), "sweater_e", (0, -0.125, 0.0), k=0.10)
        t.limb((-0.14, 0.185, -0.006), (0.14, 0.185, -0.006), 0.052, 0.052, "sweater_e", k=0.06)
        t.ring(0.056, 0.017, "sweater_e", (0, 0.236, 0.004), k=0.02)
        t = new(self.neck)
        t.limb((0, -0.04, 0), (0, 0.09, 0.008), 0.052, 0.050, self.body.skin)
        if self.apron:
            t = new(self.waist)
            t.egg((0.176, 0.21, 0.131), "apron", (0, 0.045, 0.002))
            t.egg((0.158, 0.15, 0.128), "apron", (0, -0.125, 0.0), k=0.10)
            t.half("apron", (0, -0.115, 0), k=0.01)
            t.box((0.5, 0.9, 0.30), "apron", (0, -0.1, -0.122), op=CUT)
            t.box((0.5, 0.2, 0.5), "apron", (0, 0.245, 0.05), op=CUT, k=0.01)
            t.box((0.12, 0.30, 0.5), "apron", (0.176, 0.155, 0.05), op=CUT, twin=True, round=0.05, k=0.02)
            t = new(self.waist)
            t.limb((0.088, 0.135, 0.105), (0.055, 0.262, 0.028), 0.009, 0.009, "apron", twin=True)
            t.ring(0.150, 0.010, "apron", (0, -0.085, 0.0), k=0.01)
            t = new(self.hips)
            t.cone(0.185, 0.150, 0.40, "apron", (0, -0.055, 0.0), shell=0.005)
            t.box((0.6, 0.6, 0.4), "apron", (0, -0.05, -0.185), op=CUT, k=0.01)
        t = new(self.hips)
        t.egg((0.142, 0.10, 0.115), "trousers_e", (0, 0.0, 0.0))
        for (s, a, e, c, hand) in self.arms:
            self.arm(s, a, e, c, "sweater_e", r=(0.052, 0.045, 0.040))
        for (s, a, k, f, foot) in self.legs:
            self.leg(a, k, f, "trousers_e", r=(0.078, 0.064, 0.056))
            self.shoe(foot, "sneaker", "sneaker_sole", size=1.05)
        self.hands()


# -------------------------------------------------------------------- Mia
felt("dino", "#3f9a45", "#2f7d38", scale=0.010, sheen=1.6)
felt("dino_belly", "#e9d36a", "#dcc258", scale=0.010, sheen=1.4)
felt("dino_spike", "#f08a2c", "#dd741d", scale=0.010, sheen=1.4)
felt("dino_tooth", "#f7f2e6", "#ece5d4", scale=0.010, sheen=1.0)
hair("hair_m", "#5a3418", "#3b2110", scale=0.012, bump=0.005)


class Mia(Puppet):
    body = Body(hip=0.36, thigh=0.17, shin=0.165, waist=0.135, chest=0.155, neck=0.02, shoulders=0.115, upper=0.15,
                lower=0.14, head=(0.152, 0.150, 0.146), skin="skin_m", iris="iris_brown", eyes=(0.054, 0.006, 0.044),
                mouth=-0.078, foot=0.06, hand=0.72, thick=0.86)
    wag = 0.0

    def nose(self, t):
        t.egg((0.021, 0.019, 0.021), self.body.skin, (0, -0.030, self.skin_at(0, -0.03) + 0.010), k=0.012)

    def ears(self, t):
        pass

    def teeth(self, t, w, y, z):
        # One of the front teeth is missing.
        t.box((w * 0.50, 0.020, 0.014), "teeth", (-w * 0.28, y, z - 0.026), round=0.005)
        t.box((w * 0.24, 0.020, 0.014), "teeth", (w * 0.56, y, z - 0.030), round=0.005)

    def hair(self):
        new = self.new
        self.brows("hair_m", 0.0095, 0.034, up=0.002)
        t = new(self.head)
        # A fringe under the hood.
        for x, w in ((-0.082, 24), (-0.045, 12), (-0.008, 3), (0.030, -9), (0.068, -22)):
            z = self.skin_at(x, 0.098)
            t.egg((0.027, 0.040, 0.017), "hair_m", (x, 0.100, z + 0.006), rot=turn(0, 18, w), k=0.008)
        # The hood has eyes, teeth and spikes of its own.
        t = new(self.head)
        t.egg((0.196, 0.205, 0.190), "dino", (0, 0.020, -0.022))
        t.egg((0.120, 0.075, 0.120), "dino", (0, 0.165, 0.085), k=0.06)
        t.egg((0.137, 0.138, 0.20), "dino", (0, -0.014, 0.155), op=CUT, k=0.02)
        t.ball(0.168, "dino", (0, -0.005, 0.0), op=CUT)
        t = new(self.head)
        for i in range(7):
            a = math.radians(-54 + 18 * i)
            x, y = 0.128 * math.sin(a), 0.128 * math.cos(a)
            t.cone(0.013, 0.002, 0.032, "dino_tooth", (x, y - 0.012, 0.166 - 0.030 * abs(x) / 0.128), rot=turn(0, 0, 180), round=0.002)
        for s in (1, -1):
            e = self.head.moved(s * 0.068, 0.222, 0.078)
            t = new(e.turned(s * 8, -4))
            t.ball(0.034, "white")
            t.egg((0.010, 0.019, 0.010), "pupil", (0, 0, 0.0275))
            t = new(e.turned(0, -28, s * -14))
            t.ball(0.0375, "dino")
            t.half("dino", k=0.006)
        self.spikes(self.head, [(0, 0.240 - 0.035 * i * i * 0.34, -0.03 - 0.068 * i, 20 + 32 * i, 0.046 - 0.004 * i) for i in range(4)])

    def spikes(self, place, rows):
        t = self.new(place)
        for x, y, z, tilt, size in rows:
            t.cone(size, 0.006, size * 1.9, "dino_spike", (x, y, z), rot=turn(0, -tilt), round=0.004)
        # Flat, as if cut from felt.
        t.box((0.030, 2, 2), "dino_spike", op=COMMON, round=0.006, k=0.006)

    def dress(self):
        new = self.new
        t = new(self.waist)
        t.egg((0.140, 0.150, 0.125), "dino", (0, -0.030, 0.0))
        t.egg((0.120, 0.12, 0.10), "dino", (0, 0.075, 0.0), k=0.08)
        t = new(self.waist)
        t.egg((0.102, 0.148, 0.060), "dino_belly", (0, -0.030, 0.078))
        t = new(self.hips)
        t.egg((0.130, 0.10, 0.118), "dino", (0, 0.0, 0.0))
        # The tail drags behind.
        t = new(self.root.moved(0, 0, 0))
        w = self.wag
        h = self.body.hip if self.pose.hip is None else self.pose.hip
        t.wire((0, h - 0.02, -0.08), (w * 0.10, 0.05, -0.22), (w * 0.26, 0.055, -0.44), 0.085, "dino", 0.022)
        self.spikes(self.waist, [(0, 0.080 - 0.085 * i, -0.105 - 0.012 * i, 82, 0.040) for i in range(3)])
        for (s, a, e, c, hand) in self.arms:
            self.arm(s, a, e, c, "dino", r=(0.046, 0.043, 0.042))
        for (s, a, k, f, foot) in self.legs:
            self.leg(a, k, f, "dino", r=(0.070, 0.064, 0.062))
            self.shoe(foot, "dino", "dino_belly", size=0.86)
            t = new(foot)
            for x in (-0.028, 0.0, 0.028):
                t.egg((0.010, 0.010, 0.016), "dino_tooth", (x, -0.030, 0.112 - 9 * x * x))
        self.hands()


# ----------------------------------------------------------------- the cat
hair("fur", "#d9812f", "#a8541a", scale=0.016, bump=0.004)
hair("fur_light", "#f3dcb8", "#e2c194", scale=0.016, bump=0.004)
stuff("cat_eye", a="#d8c22c", rough=0.08, f0=0.06)
stuff("cat_nose", a="#c9696b", rough=0.4)
stuff("whisker", a="#f5f0e6", rough=0.5)


class Cat:
    """Kommissar, who has seen it all."""
    group, tone = 0, 1.0

    def build(self, pic, at=(0, 0, 0), yaw=0.0, head=(0, 0, 0), gaze=(0, 0), lids=0.45, open=0.0, tail=0.0, ears=0.0,
              paw=None, seen=True):
        root = Place(at, turn(yaw))
        new = lambda place=None: pic.thing(place, tone=self.tone, group=self.group, seen=seen)
        t = new(root)
        t.egg((0.150, 0.165, 0.160), "fur", (0, 0.140, -0.060))
        t.egg((0.112, 0.155, 0.110), "fur", (0, 0.235, 0.015), k=0.09)
        t.egg((0.070, 0.105, 0.050), "fur_light", (0, 0.220, 0.092), k=0.03)
        t.egg((0.062, 0.050, 0.105), "fur", (0.118, 0.050, 0.020), twin=True, k=0.03)
        t.half("fur")
        t = new(root)
        for s in (1, -1):
            a, b = np.array((s * 0.052, 0.20, 0.070)), np.array((s * 0.050, 0.035, 0.118))
            if paw is not None and s > 0:
                b = np.array(paw, float)
            t.limb(a, b, 0.046, 0.030, "fur", k=0.02)
            t.egg((0.036, 0.026, 0.046), "fur_light", b + np.array((0, -0.012, 0.016)), k=0.015)
        t = new(root)
        t.wire((0.05, 0.05, -0.19), (0.34, 0.03, -0.20), (0.26 + 0.10 * tail, 0.045 + 0.06 * abs(tail), 0.07), 0.034, "fur", 0.026)
        h = root * Place((0, 0.385, 0.035), turn(head[0], head[1], head[2])) * Place((0, 0.045, 0.02))
        t = new(h)
        t.egg((0.128, 0.104, 0.108), "fur")
        t.egg((0.050, 0.040, 0.046), "fur", (0.086, -0.036, 0.040), twin=True, k=0.04)
        t.egg((0.034, 0.027, 0.030), "fur_light", (0.026, -0.036, 0.098), twin=True, k=0.008)
        if open > 0.02:
            t.egg((0.030 + 0.012 * open, 0.006 + 0.044 * open, 0.050), "mouth", (0, -0.066 - 0.018 * open, 0.088), op=CUT, k=0.008)
            t.egg((0.030, 0.020, 0.030), "fur_light", (0, -0.078 - 0.072 * open, 0.066 - 0.012 * open), k=0.02)
        for s in (1, -1):
            e = h * Place((s * 0.078, 0.082, -0.005), turn(s * 12, -8, s * (-20 - 24 * ears)))
            t = new(e)
            t.cone(0.046, 0.006, 0.085, "fur", (0, 0.025, 0), round=0.006)
            t.egg((0.026, 0.040, 0.020), "cat_nose", (0, 0.018, 0.034), op=CUT, k=0.006)
        if open > 0.3:
            t = new(h)
            t.egg((0.018, 0.010, 0.032), "tongue", (0, -0.080 - 0.052 * open, 0.094))
            t.cone(0.006, 0.001, 0.020, "teeth", (0.020, -0.052, 0.112), rot=turn(0, 0, 180), twin=True)
        t = new(h)
        t.egg((0.013, 0.009, 0.010), "cat_nose", (0, -0.018, 0.126))
        t = new(h)
        for s in (1, -1):
            for k in (-1, 0, 1):
                t.wire((s * 0.040, -0.036 + 0.008 * k, 0.118), (s * 0.110, -0.030 + 0.022 * k, 0.122),
                       (s * 0.172, -0.046 + 0.030 * k, 0.088), 0.0016, "whisker", 0.0007)
        for s in (1, -1):
            e = h.moved(s * 0.050, 0.020, 0.078)
            t = new(e.turned(gaze[0], gaze[1]))
            t.ball(0.031, "cat_eye")
            t.egg((0.0068, 0.0185, 0.010), "pupil", (0, 0, 0.0245))
            t = new(e.turned(0, -62 + 122 * lids, s * -10))
            t.ball(0.0338, "fur")
            t.half("fur", k=0.004)
            t = new(e.turned(0, 40 - 26 * lids))
            t.ball(0.0332, "fur")
            t.half("fur", up=(0, -1, 0), k=0.004)
        return self


# ------------------------------------------------------- the three visitors
felt("hoodie_a", "#26282d", "#1c1e22", sheen=0.6)
felt("hoodie_w", "#3c4438", "#2f362c", sheen=0.6)
felt("hoodie_f", "#5d6675", "#4b5361", sheen=0.7)
felt("dark_jeans", "#20242e", "#181b23", sheen=0.5)
stuff("shades", a="#050506", rough=0.06, f0=0.09)
stuff("cord", a="#d7d2c4", rough=0.8)
hair("hair_f", "#b06a2c", "#8a4d1c", scale=0.014)
hair("stubble", "#4a3a30", "#3a2c24", scale=0.012, bump=0.003)
stuff("helmet", a="#d8dbe0", rough=0.3, f0=0.05)


class Visitor(Puppet):
    """Three men with hoods: the eagle, the knight, and the driver."""

    jaw = 0.82                                          # a hood is under the chin

    def __init__(self, who, hood=True):
        self.who, self.hood = who, hood
        self.cloth = {"adler": "hoodie_a", "ritter": "hoodie_w", "fahrer": "hoodie_f"}[who]
        self.body = {
            "adler": Body(hip=0.76, thigh=0.365, shin=0.355, waist=0.25, chest=0.27, shoulders=0.225, upper=0.27, lower=0.255,
                          head=(0.172, 0.195, 0.170), skin="skin_h", iris="iris_grey", eyes=(0.055, 0.022, 0.038), thick=1.2, hand=1.12),
            "ritter": Body(mouth=-0.096, hip=0.84, thigh=0.405, shin=0.385, waist=0.23, chest=0.25, neck=0.08, shoulders=0.175, upper=0.28,
                           lower=0.27, head=(0.142, 0.200, 0.150), skin="skin_h", iris="iris_grey", eyes=(0.048, 0.030, 0.038),
                           thick=0.86, hand=1.0),
            "fahrer": Body(mouth=-0.094, hip=0.72, thigh=0.345, shin=0.335, waist=0.21, chest=0.23, shoulders=0.160, upper=0.25, lower=0.24,
                           head=(0.152, 0.180, 0.152), skin="skin_h", iris="iris_green", eyes=(0.054, 0.018, 0.045), thick=0.82, hand=0.95),
        }[who]
        if who == "adler":
            self.bush = (0.128, 0.078, 0.110), (0, -0.118, 0.045)

    def ears(self, t):
        b = self.body
        if self.who == "fahrer" and not self.hood:
            # Ears that stand out, and glow.
            t.egg((0.022, 0.058, 0.042), "ears_red", (b.head[0] + 0.016, -0.005, -0.006), rot=turn(42), twin=True, k=0.010)
            t.egg((0.014, 0.036, 0.024), "ears_red", (b.head[0] + 0.034, -0.003, 0.006), rot=turn(42), twin=True, op=CUT, k=0.01)
        elif not self.hood:
            super().ears(t)

    def nose(self, t):
        b = self.body
        size = {"adler": (0.046, 0.034, 0.036), "ritter": (0.030, 0.027, 0.030), "fahrer": (0.027, 0.027, 0.030)}[self.who]
        t.egg(size, b.skin, (0, -0.022, self.skin_at(0, -0.022) + 0.014), k=0.016)

    def beard(self, t):
        if self.bush:
            t.egg(self.bush[0], "stubble", self.bush[1], k=0.03)

    def hair(self):
        b, new = self.body, self.new
        a, c, d = b.head
        mat = "hair_f" if self.who == "fahrer" else "stubble"
        self.brows(mat, 0.012, 0.038, up=0.002)
        if self.who == "adler":
            # Sunglasses, at night.
            ex, ey, r = b.eyes
            z = self.skin_at(ex, ey) + r * 0.75
            t = new(self.head)
            t.box((0.088, 0.052, 0.012), "shades", (ex, ey - 0.004, z), rot=turn(14), round=0.006, twin=True)
            t.box((0.05, 0.010, 0.010), "shades", (0, ey + 0.014, z + 0.008), round=0.004)
            t.limb((ex + 0.042, ey + 0.012, z - 0.016), (a + 0.004, ey + 0.012, -0.01), 0.005, 0.005, "shades", twin=True)
        if self.hood:
            t = new(self.head)
            t.egg((a + 0.040, c + 0.036, d + 0.038), self.cloth, (0, 0.010, -0.028))
            t.egg((a + 0.018, c + 0.012, d + 0.020), self.cloth, (0, 0.0, -0.006), op=CUT)
            t.egg((a * 0.86, c * 0.98, 0.20), self.cloth, (0, -0.018, 0.165), op=CUT, k=0.03)
            t.ring(0.115, 0.045, self.cloth, (0, -c - 0.010, -0.010), k=0.05)
        else:
            t = new(self.head)
            t.egg((a * 1.05, c * 0.72, d * 1.05), mat, (0, 0.070, -0.026))
            t.box((0.34, 0.30, 0.30), mat, (0, -0.055, 0.145), rot=turn(0, -10), round=0.05, op=CUT, k=0.02)
            for x, z, w in ((-0.05, 0.085, -20), (0.0, 0.105, 0), (0.05, 0.08, 24), (0.0, 0.02, 12)):
                t.cone(0.030, 0.006, 0.075, mat, (x, 0.170, z), rot=turn(w, 34, -w * 0.5), round=0.004, k=0.03)

    def dress(self):
        new, c = self.new, self.cloth
        k = self.body.thick
        t = new(self.waist)
        t.egg((0.185 * k, 0.205, 0.140 * k), c, (0, 0.045, 0.0))
        t.egg((0.172 * k, 0.15, 0.140 * k), c, (0, -0.130, 0.006), k=0.10)
        t.limb((-self.body.shoulders * 0.78, 0.185, -0.006), (self.body.shoulders * 0.78, 0.185, -0.006), 0.058, 0.058, c, k=0.06)
        t = new(self.waist)
        t.ring(0.158 * k, 0.020, c, (0, -0.215, 0.004), k=0.01)
        t.box((0.19, 0.105, 0.06), c, (0, -0.110, 0.125 * k), rot=turn(0, 4), round=0.028)
        if not self.hood:
            t = new(self.neck)
            t.ring(0.092, 0.042, c, (0, -0.015, -0.050), rot=turn(0, 22))
        t = new(self.waist)
        for s in (1, -1):
            t.wire((s * 0.030, 0.205, 0.095 * k), (s * 0.036, 0.14, 0.160 * k), (s * 0.034 + 0.008, 0.055, 0.150 * k), 0.0048, "cord")
        t = new(self.hips)
        t.egg((0.155 * k, 0.10, 0.125 * k), "dark_jeans")
        for (s, a, e, w, hand) in self.arms:
            self.arm(s, a, e, w, c, r=(0.056, 0.050, 0.045), cuff=c)
        for (s, a, q, f, foot) in self.legs:
            self.leg(a, q, f, "dark_jeans", r=(0.080, 0.066, 0.058))
            self.shoe(foot, "sneaker" if self.who == "fahrer" else "boots", "sneaker_sole" if self.who == "fahrer" else "sole", size=1.08)
        self.hands()


# ------------------------------------------------------------ the neighbours
wool("knit_green", "#3f9a58", scale=0.018)
wool("knit_teal", "#2fa7a6", "#e9efe2", scale=0.018, extra=5)
wool("knit_red", "#cf2f34", scale=0.018)
felt("robe", "#41408f", "#383780", sheen=1.5)
stuff("scrubs", a="#8a4fb5", rough=0.85, sheen=0.5, clay=0.0012)
hair("hair_black", "#1c1716", "#0e0b0a", scale=0.016)
hair("hair_grey", "#a9a7a3", "#84817d", scale=0.014)
hair("hair_red", "#c2453a", "#97291f", scale=0.014)
hair("hair_long", "#3a2318", "#24140d", scale=0.018)
stuff("curler", a="#e86fa4", rough=0.45)
stuff("phones", a="#2b2b30", rough=0.3, f0=0.05)
stuff("baby", a="#f2e7cf", rough=0.9, sheen=0.9)


class Neighbour(Puppet):
    """People who look out of their windows."""
    body = Body(hip=0.74, thigh=0.355, shin=0.345, waist=0.22, chest=0.25, neck=0.06, shoulders=0.175, upper=0.26, lower=0.25,
                head=(0.155, 0.185, 0.156), eyes=(0.054, 0.028, 0.042), thick=0.95)

    def __init__(self, cloth, hair, skin="skin_y", style="short", moustache=False, iris="iris_brown", **o):
        super().__init__(skin=skin, iris=iris, **o)
        self.cloth, self.hair_mat, self.style, self.moustache = cloth, hair, style, moustache

    def nose(self, t):
        t.egg((0.030, 0.040, 0.042), self.body.skin, (0, -0.018, self.skin_at(0, -0.018) + 0.014), k=0.016)

    def hair(self):
        new, m, (a, b, c) = self.new, self.hair_mat, self.body.head
        self.brows(m, 0.011, 0.038)
        t = new(self.head)
        t.egg((a * 1.06, b * 0.86, c * 1.07), m, (0, 0.046, -0.026))
        t.box((0.36, 0.30, 0.30), m, (0, -0.060, 0.142), rot=turn(0, -12), round=0.06, op=CUT, k=0.02)
        if self.style == "long":
            for s in (1, -1):
                t.limb((s * 0.13, 0.06, -0.03), (s * 0.145, -0.22, -0.02), 0.060, 0.042, m, k=0.05)
            t.limb((0, 0.02, -0.10), (0, -0.26, -0.07), 0.10, 0.075, m, k=0.06)
        elif self.style == "bun":
            t.ball(0.078, m, (0, 0.215, -0.060), k=0.02)
        elif self.style == "phones":
            for x, z, w in ((-0.05, 0.08, -25), (0.02, 0.10, 4), (0.07, 0.07, 30)):
                t.egg((0.045, 0.030, 0.060), m, (x, 0.165, z), rot=turn(w, -20), k=0.03)
            t = new(self.head)
            t.arc(a * 1.20, 0.013, 92, "phones", (0, 0.030, -0.02))
            t.drum(0.052, 0.045, "phones", (a * 1.16, 0.0, -0.02), axis=(1, 0, 0), round=0.014, twin=True)
        elif self.style == "curlers":
            t = new(self.head)
            for i, (x, y, z) in enumerate(((0, .205, .07), (0, .225, -.02), (0, .18, -.11), (.085, .175, .05), (-.085, .175, .05),
                                           (.09, .185, -.04), (-.09, .185, -.04), (.135, .10, .02), (-.135, .10, .02))):
                t.drum(0.030, 0.085 if x == 0 else 0.065, "curler", (x, y, z), axis=(1, -x * 5, 0), round=0.008, shell=0.004)
        if self.moustache:
            t = new(self.head)
            y = self.body.mouth + 0.032
            t.limb((0.010, y, self.skin_at(0, y) + 0.022), (0.060, y - 0.012, self.skin_at(0.06, y) + 0.016), 0.016, 0.008, m, twin=True, k=0.008)

    def dress(self):
        new, c = self.new, self.cloth
        k = self.body.thick
        t = new(self.waist)
        t.egg((0.178 * k, 0.20, 0.130 * k), c, (0, 0.045, 0.0))
        t.egg((0.165 * k, 0.16, 0.134 * k), c, (0, -0.120, 0.006), k=0.10)
        t.limb((-0.135, 0.182, -0.006), (0.135, 0.182, -0.006), 0.054, 0.054, c, k=0.06)
        t = new(self.neck)
        t.limb((0, -0.05, 0), (0, 0.07, 0.008), 0.056, 0.052, self.body.skin)
        t = new(self.hips)
        t.egg((0.150 * k, 0.10, 0.120 * k), "dark_jeans")
        for (s, a, e, w, hand) in self.arms:
            self.arm(s, a, e, w, c, r=(0.053, 0.046, 0.041))
        for (s, a, q, f, foot) in self.legs:
            self.leg(a, q, f, "dark_jeans", r=(0.078, 0.064, 0.056))
        self.hands()


hair("dackel", "#6a3a1e", "#4a2612", scale=0.02, bump=0.002)


class Dachshund:
    def build(self, pic, at=(0, 0, 0), yaw=0.0, head=(0, 0, 0), ears=0.0, open=0.0):
        root = Place(at, turn(yaw))
        t = pic.thing(root)
        t.limb((0, 0.14, -0.30), (0, 0.17, 0.02), 0.078, 0.084, "dackel")
        t.limb((0, 0.17, 0.02), (0, 0.285, 0.070), 0.080, 0.058, "dackel", k=0.05)
        for z in (-0.28, 0.02):
            t.limb((0.045, 0.12, z), (0.052, 0.022, z + 0.012), 0.034, 0.026, "dackel", twin=True, k=0.02)
        h = root * Place((0, 0.325, 0.075), turn(*head))
        t = pic.thing(h)
        t.egg((0.068, 0.062, 0.075), "dackel")
        t.limb((0, -0.006, 0.035), (0, -0.026, 0.135), 0.044, 0.026, "dackel", k=0.03)
        t.egg((0.014, 0.011, 0.012), "pupil", (0, -0.012, 0.160))
        if open > 0.05:
            t.egg((0.018, 0.010 + 0.02 * open, 0.05), "mouth", (0, -0.050, 0.120), op=CUT, k=0.004)
        for s in (1, -1):
            e = pic.thing(h * Place((s * 0.060, 0.030, -0.005), turn(0, 0, s * (8 + 50 * ears))))
            e.egg((0.014, 0.072, 0.040), "dackel", (0, -0.060, 0))
            e = pic.thing(h.moved(s * 0.033, 0.020, 0.052))
            e.ball(0.0145, "white")
            e.ball(0.0115, "pupil", (0, 0.001, 0.0055))
        return self
