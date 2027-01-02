"""Professor E. Mitter, his guitar, and his class."""

import math
import random

from kit import *
from puppets import Body, Puppet, felt, hair, wool, SKIN

# ------------------------------------------------------------- materials
stuff("skin_p", a="#e0a587", **SKIN)
hair("mane", "#d9d6cf", "#9b978f", scale=0.012, bump=0.006)
stuff("tweed", CHECK, "#7a5a3c", "#5d4630", rough=0.95, sheen=0.9, scale=0.030, extra=0.55, bump=0.0006)
stuff("tweed_dark", CHECK, "#5d4630", "#493726", rough=0.95, sheen=0.9, scale=0.030, extra=0.55)
stuff("patch", a="#4a2c19", rough=0.55, sheen=0.3, clay=0.0014)
stuff("shirt_p", a="#17171b", rough=0.9, sheen=0.5, clay=0.0006)
stuff("print", a="#f2efe6", rough=0.8)
felt("jeans_p", "#33506f", "#28405b", sheen=0.5)
stuff("canvas", a="#c8202a", rough=0.75, sheen=0.3)
stuff("rubber", a="#f1ece0", rough=0.5)
stuff("gold_wire", a="#d9a441", rough=0.22, metal=1.0)
# The guitar
stuff("lacquer", a="#c4161c", rough=0.10, f0=0.06)
stuff("lacquer_top", a="#c4161c", rough=0.10, f0=0.06)  # both faces of the body: another film prints something on them
stuff("plate", a="#f3efe4", rough=0.22, f0=0.05)
stuff("maple", WOOD, "#d9a860", "#c08a45", rough=0.28, scale=0.05, bump=0.0, extra=0)
stuff("rosewood", WOOD, "#3a2016", "#26140d", rough=0.4, scale=0.03, bump=0.0, extra=0)
stuff("chrome", a="#d8dade", rough=0.12, metal=1.0)
stuff("nickel", a="#b9b6ae", rough=0.24, metal=1.0)
stuff("coil", a="#17171a", rough=0.35, f0=0.05)
stuff("strap", STRIPES, "#1c1c20", "#e0b020", rough=0.8, scale=0.030)
stuff("plectrum", a="#ff8a1c", rough=0.3)
stuff("led_off", a="#5a1210", rough=0.2)
stuff("led_on", a="#ff3a22", glow=9.0)
stuff("led_green", a="#35ff6a", glow=7.0)
stuff("led_blue", a="#48a0ff", glow=8.0)

# Measures along the strings, in meters from the middle of the body.
BRIDGE, NUT = -0.105, 0.475
DOTS_AT = (3, 5, 7, 9, 12, 15, 17)


def fret(n):
    """Where the fret `n` is: twelve of them halve the string."""
    return BRIDGE + (NUT - BRIDGE) * 2 ** (-n / 12)


def guitar(pic, g, lit=None, glow="led_on", tone=1.0):
    """An electric guitar: x goes along the strings to the head, z to those
    who listen. `lit`: the fret where the professor is, its lamp is on."""
    new = lambda p=None: pic.thing(g if p is None else g * p, tone=tone)
    z = (0, 0, 1)
    t = new()
    t.drum(0.158, 0.05, "lacquer", (-0.135, -0.004, 0), axis=z, round=0.012)
    t.drum(0.118, 0.05, "lacquer", (0.060, 0.004, 0), axis=z, round=0.012, k=0.10)
    t.limb((0.06, 0.070, 0), (0.205, 0.112, 0), 0.046, 0.024, "lacquer", k=0.03)
    t.limb((0.06, -0.066, 0), (0.172, -0.108, 0), 0.046, 0.022, "lacquer", k=0.03)
    t.drum(0.052, 0.12, "lacquer", (0.196, 0.040, 0), axis=z, op=CUT, k=0.012)
    t.drum(0.060, 0.12, "lacquer", (0.172, -0.048, 0), axis=z, op=CUT, k=0.012)
    t.drum(0.060, 0.12, "lacquer", (-0.018, 0.166, 0), axis=z, op=CUT, k=0.03)
    t.drum(0.060, 0.12, "lacquer", (-0.040, -0.172, 0), axis=z, op=CUT, k=0.03)
    t.box((1, 1, 0.046), "lacquer_top", op=COMMON, round=0.016, k=0.012)
    # The plate with pickups, knobs and bridge.
    t = new()
    t.drum(0.088, 0.02, "plate", (0.022, -0.020, 0.023), axis=z, round=0.002)
    t.drum(0.075, 0.02, "plate", (-0.085, -0.075, 0.023), axis=z, round=0.002, k=0.03)
    t.limb((0.03, 0.02, 0.023), (0.140, 0.082, 0.023), 0.042, 0.018, "plate", k=0.02)
    t.drum(0.045, 0.12, "plate", (0.196, 0.040, 0), axis=z, op=CUT, k=0.006)
    t.box((1, 1, 0.005), "plate", (0, 0, 0.0245), op=COMMON, round=0.002)
    t = new()
    for x, a in ((-0.072, 12), (-0.008, 0), (0.056, 0)):
        t.box((0.024, 0.082, 0.014), "coil", (x, 0, 0.030), rot=turn(0, 0, a), round=0.006)
    t = new()
    for x, a in ((-0.072, 12), (-0.008, 0), (0.056, 0)):
        r = turn(0, 0, a)
        for i in range(6):
            p = r @ np.array([0, -0.027 + 0.0108 * i, 0])
            t.drum(0.0032, 0.016, "chrome", (x + p[0], p[1], 0.031), axis=z)
    t = new()
    t.box((0.036, 0.088, 0.012), "chrome", (BRIDGE - 0.012, 0, 0.029), round=0.003)
    for i in range(6):
        t.box((0.020, 0.010, 0.010), "nickel", (BRIDGE - 0.006, -0.027 + 0.0108 * i, 0.038), round=0.002)
    t.limb((BRIDGE - 0.01, -0.045, 0.036), (-0.045, -0.085, 0.066), 0.0032, 0.0032, "chrome")
    t = new()
    for x, y in ((-0.118, -0.080), (-0.085, -0.103), (-0.046, -0.112)):
        t.cone(0.017, 0.013, 0.020, "plate", (x, y, 0.036), axis=z, round=0.003)
        t.box((0.002, 0.012, 0.004), "coil", (x, y + 0.006, 0.0465))
    # Neck, frets, lamps.
    t = new()
    t.limb((0.10, 0, 0.006), (NUT, 0, 0.006), 0.0235, 0.0205, "maple")
    t.half("maple", (0, 0, 0.0235), up=(0, 0, -1), k=0.002)
    t = new()
    t.box((NUT - 0.082, 0.052, 0.007), "rosewood", ((NUT + 0.082) / 2, 0, 0.0265), round=0.002)
    t = new()
    for n in range(1, 21):
        t.box((0.0026, 0.051, 0.0035), "nickel", (fret(n), 0, 0.0305), round=0.001)
    t.box((0.005, 0.050, 0.006), "plate", (NUT, 0, 0.0315))
    on = None if lit is None else min(DOTS_AT, key=lambda n: abs(n - lit - 0.5))
    for n in DOTS_AT:
        x = (fret(n) + fret(n - 1)) / 2
        t = new()
        for y in ((-0.012, 0.012) if n == 12 else (0,)):
            t.drum(0.0062, 0.0030, glow if n == on else "led_off", (x, y, 0.0295), axis=z, round=0.001)
        if n == on:
            pic.lamp(tuple(g.at(x, 0, 0.085)), (0.008, 0.0018, 0.0012) if glow == "led_on" else (0.0016, 0.007, 0.003), 0.02)
    # Head with six pegs.
    t = new(Place((NUT, 0, 0.004), turn(8)))
    t.box((0.045, 0.050, 0.016), "maple", (0.018, 0, 0), round=0.006)
    t.limb((0.030, -0.006, 0), (0.135, 0.022, 0), 0.034, 0.030, "maple", k=0.02)
    t.drum(0.030, 0.10, "maple", (0.158, -0.018, 0), axis=z, op=CUT, k=0.01)
    t.box((1, 1, 0.016), "maple", op=COMMON, round=0.006)
    t = new(Place((NUT, 0, 0.004), turn(8)))
    for i in range(6):
        x, y = 0.036 + 0.019 * i, 0.030 + 0.0045 * i
        t.drum(0.0055, 0.014, "chrome", (x, y - 0.014, 0.012), axis=z)
        t.limb((x, y, 0), (x, y + 0.020, 0), 0.0035, 0.0035, "chrome")
        t.egg((0.0075, 0.009, 0.0045), "chrome", (x, y + 0.026, 0))
    t = new()
    for i in range(6):
        y = -0.027 + 0.0108 * i
        t.limb((BRIDGE, y, 0.0435), (NUT, y * 0.72, 0.0350), 0.0011 - 0.00008 * (5 - i), 0.0011 - 0.00008 * (5 - i), "nickel")


class Professor(Puppet):
    """Fifty-five, tweed in front and rock behind. What his hands do on the
    guitar is measured on the guitar, so they stay there however he moves."""
    body = Body(hip=0.74, thigh=0.355, shin=0.345, waist=0.235, chest=0.262, neck=0.065, shoulders=0.192, upper=0.272, lower=0.262,
                head=(0.163, 0.200, 0.166), skin="skin_p", iris="iris_blue", eyes=(0.057, 0.036, 0.043), mouth=-0.100, foot=0.078, hand=1.10, thick=0.96)
    # What the director sets
    axe = True                                  # he wears the guitar
    play = 1.0                                  # 1: both hands on it, 0: both free
    hold = 1.0                                  # the left hand alone
    pick = 1.0                                  # the right hand alone
    neck_at = 5.0                               # fret
    strum = 0.0                                 # right hand: -1 above, 1 below the strings
    sling = (-0.055, -0.045, 0.222, 20.0, -6.0)     # where the guitar hangs: x, y, z, neck up, neck forward
    wild = 0.0                                  # the hair: 0 tied, 1 free
    blow = (0.0, 0.0, 0.0)                      # where it flies
    light = "led_on"

    def build(self, pic, pose, seen=True):
        b, p = self.body, pose
        root = Place(p.at, turn(p.yaw))
        hips = root * Place((0, b.hip if p.hip is None else p.hip, 0), turn(p.twist * 0.2, p.lean * 0.35, p.side * 0.35))
        waist = hips.moved(0, b.waist, 0).turned(p.twist * 0.8, p.lean * 0.65, p.side * 0.65)
        x, y, z, up, out = self.sling
        self.guitar = g = waist * Place((x, y, z), turn(out, 0, up))
        self.seen = pic                                 # in which picture it hangs there
        if self.axe > 0.5:
            r = root.r.T @ g.r
            right = self.play * self.pick
            left = self.play * self.hold
            if right > 0:
                s = self.strum
                q = root.inside(g.at(-0.030 + 0.006 * s, 0.088 - 0.046 * s, 0.072))
                p = self.blend(p, "right", right, q, r @ unit((0.52 - 0.10 * s, -0.85, -0.10)), r @ np.array([0.25, 0.35, 1.0]), 0.86, (-1.0, 0.1, -0.35))
            if left > 0:
                # High up the arm has to go around the lower horn.
                h = smooth(self.neck_at, 6.5, 9)
                q = root.inside(g.at(fret(self.neck_at) - 0.012, -0.098, 0.052 + 0.018 * h))
                p = self.blend(p, "left", left, q, r @ unit((-0.10, 1.0, -0.12)), r @ np.array([0.05, 0.10, 1.0]), 0.34, mix(np.array([0.45, -1.0, 0.25]), np.array([0.6, -0.6, 0.55]), h))
        return super().build(pic, p, seen)

    @staticmethod
    def blend(p, side, k, at, way, back, fist, elbow):
        """From where the hand is to the guitar."""
        def mix3(name, new):
            old = getattr(p, name)
            return tuple(new if old is None or k >= 1 else np.asarray(old, float) * (1 - k) + np.asarray(new, float) * k)
        return p.but(**{side: mix3(side, at), side + "_way": mix3(side + "_way", way), side + "_palm": mix3(side + "_palm", back),
                        side + "_fist": mix(getattr(p, side + "_fist"), fist, k), side + "_point": getattr(p, side + "_point") * (1 - k), side + "_elbow": mix3(side + "_elbow", elbow)})

    def nose(self, t):
        t.egg((0.032, 0.046, 0.046), self.body.skin, (0, -0.016, self.skin_at(0, -0.016) + 0.018), k=0.016)

    def lips(self, t):
        # A goatee; the lips stay free, as he has to sing, and it goes down
        # with the jaw. It comes after the mouth, which would cut into it.
        super().lips(t)
        w, h, y, z = self.mouth_size
        y = min(self.body.mouth - 0.062, y - h - 0.036)
        t.egg((0.046, 0.034, 0.032), "mane", (0, y, self.skin_at(0, self.body.mouth - 0.05) + 0.004), k=0.012)
        t.cone(0.030, 0.008, 0.050, "mane", (0, y - 0.034, self.skin_at(0, self.body.mouth - 0.05) + 0.006), rot=turn(0, 172), round=0.004, k=0.02)

    def hair(self):
        new, (a, b, c) = self.new, self.body.head
        self.brows("mane", 0.0155, 0.044, up=0.004)
        w, (bx, by, bz) = self.wild, self.blow
        t = new(self.head)
        t.egg((a * 1.07, b * 0.84, c * 1.08), "mane", (0, 0.052, -0.026))
        t.box((0.36, 0.30, 0.30), "mane", (0, -0.060, 0.152), rot=turn(0, -18), round=0.06, op=CUT, k=0.02)
        # Strands: tied they meet at the nape, free they fly. Above they run
        # into each other, only the tips are apart.
        tie = np.array([0.0, -0.105, -0.200])
        for part, (n, out, long, thick) in enumerate(((17, 0.0, 0.0, 0.050), (14, 0.030, -0.055, 0.046))):
            t = new(self.head)
            for i in range(n):
                u = i / (n - 1) * 2 - 1                 # from ear to ear around the back
                ang = math.radians(u * (132 - 8 * part))
                s, k = math.sin(ang), -math.cos(ang)
                r = random.Random(i + 40 * part)
                wave = 0.022 * math.sin(i * 2.4 + part)
                start = np.array([a * 0.94 * s, 0.085 + 0.030 * (1 - abs(u)), c * 0.96 * k - 0.016])
                far = 0.212 + out + 0.022 * r.random()
                mid = mix(np.array([a * 1.02 * s, -0.045, c * 1.05 * k - 0.05]), np.array([(far + wave) * s + bx * 0.4, -0.045 + 0.4 * by, far * k * 0.88 - 0.02 + bz * 0.4]), w)
                end = mix(tie, np.array([(far + 0.012 - wave) * s + bx, -0.250 - long - 0.035 * r.random() + by, (far - 0.010) * k * 0.86 - 0.03 + bz]), w)
                t.wire(start, mid, end, thick, "mane", mix(0.030, 0.020, w), k=0.034)
        t = new(self.head)
        # The tail, which gets thinner as the hair comes free.
        if w < 0.95:
            t.wire(tie, tie + (0.02, -0.06, -0.085), tie + (0.03 + bx, -0.225 + by, -0.055 + bz), 0.036 * (1 - w) + 0.004, "mane", 0.012 * (1 - w) + 0.002)
            t = new(self.head)
            t.ring(0.030 * (1 - w) + 0.006, 0.009, "canvas", tie + (0.003, -0.012, -0.014), axis=(0.1, -0.5, -0.8))
        if w > 0.05:
            # Two strands fall into the forehead.
            t = new(self.head)
            for s, x in ((1, 0.050), (-1, 0.030)):
                t.wire((s * 0.02, 0.196, 0.055), (s * (x + 0.045 * w), 0.205, 0.165), (s * (x + 0.085) + bx * 0.5, 0.205 - 0.125 * w + by * 0.5, 0.168 + bz * 0.4), 0.022, "mane", 0.007, k=0.01)
        ex, ey, r = self.body.eyes
        z = self.skin_at(ex, ey) + r * 0.80
        t = new(self.head)
        t.ring(r * 1.17, 0.0042, "gold_wire", (ex + 0.003, ey - 0.003, z), axis=(0.10, 0.03, 1), twin=True)
        t.wire((-0.013, ey + 0.006, z + 0.004), (0, ey + 0.016, z + 0.010), (0.013, ey + 0.006, z + 0.004), 0.0036, "gold_wire", 0.0036)
        t.limb((ex + r * 1.16, ey + 0.010, z - 0.006), (a + 0.008, ey + 0.012, -0.01), 0.0036, 0.0036, "gold_wire", twin=True)

    def sign(self, t):
        """On his shirt: a bipolar transistor."""
        t.ring(0.040, 0.0036, "print", axis=(0, 0, 1))
        for p, q in (((-0.062, 0, 0), (-0.014, 0, 0)), ((-0.014, -0.022, 0), (-0.014, 0.022, 0)), ((-0.014, 0.010, 0), (0.018, 0.030, 0)), ((0.018, 0.030, 0), (0.018, 0.058, 0)),
                     ((-0.014, -0.010, 0), (0.018, -0.030, 0)), ((0.018, -0.030, 0), (0.018, -0.058, 0))):
            t.limb(p, q, 0.0036, 0.0036, "print")
        t.cone(0.0095, 0.001, 0.016, "print", (0.009, -0.0245, 0.001), rot=along((0.85, -0.53, 0)))

    def dress(self):
        b, new = self.body, self.new
        # A black shirt with the sign of what he loves.
        t = new(self.waist)
        t.egg((0.158, 0.205, 0.118), "shirt_p", (0, 0.045, 0.006))
        t.egg((0.148, 0.15, 0.116), "shirt_p", (0, -0.120, 0.006), k=0.09)
        t.ring(0.060, 0.013, "shirt_p", (0, 0.232, 0.010), k=0.012)
        self.sign(new(self.waist * Place((0.0, 0.135, 0.121), turn(0, -9))))
        t = new(self.neck)
        t.limb((0, -0.05, 0), (0, 0.08, 0.008), 0.058, 0.053, b.skin)
        # Tweed, open in front.
        t = new(self.waist)
        t.egg((0.186, 0.225, 0.143), "tweed", (0, 0.030, -0.004))
        t.egg((0.176, 0.17, 0.142), "tweed", (0, -0.135, -0.004), k=0.09)
        t.limb((-0.150, 0.190, -0.008), (0.150, 0.190, -0.008), 0.054, 0.054, "tweed", k=0.05)
        t.box((0.150, 0.72, 0.30), "tweed", (0, -0.02, 0.172), round=0.03, op=CUT, k=0.012)
        t.egg((0.088, 0.10, 0.09), "tweed", (0, 0.258, 0.030), op=CUT, k=0.01)
        t.half("tweed", (0, -0.275, 0), k=0.01)
        t = new(self.waist)
        for s in (1, -1):
            t.limb((s * 0.100, 0.205, 0.100), (s * 0.082, 0.030, 0.142), 0.024, 0.012, "tweed_dark", k=0.004)
            t.limb((s * 0.100, 0.205, 0.100), (s * 0.128, 0.120, 0.126), 0.022, 0.014, "tweed_dark", k=0.02)
        t = new(self.hips)
        t.egg((0.146, 0.100, 0.118), "jeans_p", (0, 0.0, 0.0))
        t.drum(0.150, 0.030, "belt", (0, 0.058, 0.0), round=0.008)
        for s, a, e, c, hand in self.arms:
            self.arm(s, a, e, c, "tweed", r=(0.059, 0.051, 0.045))
            out = unit(unit(e - a) - unit(c - e))
            t = new()
            t.egg((0.040, 0.052, 0.024), "patch", e + out * 0.034, rot=along(unit(c - a), out))
        for s, a, k, f, foot in self.legs:
            self.leg(a, k, f, "jeans_p", r=(0.080, 0.065, 0.056))
            self.shoe(foot, "canvas", "rubber", size=1.06)
            t = new(foot)
            t.egg((0.030, 0.022, 0.028), "rubber", (0, -b.foot + 0.034, 0.118))
        self.hands()
        if self.axe > 0.5:
            self.wear()

    def wear(self):
        g, new = self.guitar, self.new
        guitar(self.pic, g, self.neck_at if self.play * self.hold > 0.5 else None, self.light, self.tone)
        # The strap goes over the left shoulder.
        horn, end = self.waist.inside(g.at(0.200, 0.112, 0)), self.waist.inside(g.at(-0.292, -0.004, 0))
        t = new(self.waist)
        t.wire(horn, (0.150, 0.215, 0.165), (0.112, 0.262, 0.010), 0.0125, "strap")
        t.wire((0.112, 0.262, 0.010), (0.075, 0.285, -0.200), (-0.060, 0.050, -0.165), 0.0125, "strap")
        t.wire((-0.060, 0.050, -0.165), (-0.260, -0.140, -0.130), end, 0.0125, "strap")
        if self.play * self.pick > 0.5:
            h = self.arms[1][4]
            t = new(h)
            t.cone(0.002, 0.014, 0.026, "plectrum", (-0.030, 0.094, -0.034), rot=turn(0, 160, 20), round=0.002)


# ------------------------------------------------------------- the class
wool("knit_mustard", "#d99a1c", scale=0.018)
wool("knit_navy", "#26406e", "#e7e2d3", scale=0.018, extra=7)
wool("knit_rose", "#d86a86", scale=0.018)
wool("knit_mint", "#7cc9a6", scale=0.018)
felt("hood_violet", "#6a4aa0", "#5a3d8c", sheen=0.9)
felt("hood_olive", "#6d7a3a", "#5c6830", sheen=0.9)
felt("hood_sky", "#3f8fc4", "#347aaa", sheen=0.9)
felt("hood_coral", "#e2603f", "#c95134", sheen=0.9)
hair("hair_blond", "#d9b166", "#b88d45", scale=0.014)
hair("hair_brown", "#6a4226", "#482a17", scale=0.014)
hair("hair_copper", "#b6552a", "#8d3d1b", scale=0.014)
hair("hair_teal", "#2aa0a0", "#1d7a7c", scale=0.014)
stuff("spectacles", a="#1a1a1e", rough=0.15, f0=0.06)
stuff("phone", a="#111114", rough=0.12, f0=0.06)
stuff("phone_light", a="#ffffff", glow=26.0)


class Student(Puppet):
    body = Body(hip=0.70, thigh=0.335, shin=0.325, waist=0.21, chest=0.235, neck=0.058, shoulders=0.166, upper=0.250, lower=0.240,
                head=(0.152, 0.180, 0.152), eyes=(0.053, 0.026, 0.042), mouth=-0.090, thick=0.92)

    def __init__(self, cloth, hair, skin="skin_s", style="short", iris="iris_brown", glasses=False, hood=False, beard=False, phone=False, **o):
        super().__init__(skin=skin, iris=iris, **o)
        self.cloth, self.mane, self.style, self.glasses, self.hood = cloth, hair, style, glasses, hood
        if beard:
            self.bush = (0.126, 0.085, 0.108), (0, -0.112, 0.045)
        self.phone = 0.0
        self.blow = (0.0, 0.0, 0.0)

    def nose(self, t):
        t.egg((0.027, 0.033, 0.036), self.body.skin, (0, -0.018, self.skin_at(0, -0.018) + 0.013), k=0.015)

    def beard(self, t):
        if self.bush:
            t.egg(self.bush[0], self.mane, self.bush[1], k=0.03)
            # The upper lip is free.
            t.egg((0.046, 0.022, 0.022), self.body.skin, (0, self.body.mouth + 0.018, self.skin_at(0, self.body.mouth + 0.018) + 0.008), k=0.012)

    def front(self, x, y):
        return 0.022 if self.bush else 0.018

    def hair(self):
        new, m, (a, b, c) = self.new, self.mane, self.body.head
        bx, by, bz = self.blow
        self.brows(m, 0.0105, 0.036)
        t = new(self.head)
        t.egg((a * 1.07, b * 0.87, c * 1.07), m, (0, 0.046, -0.024))
        t.box((0.36, 0.30, 0.30), m, (0, -0.062, 0.140), rot=turn(0, -10), round=0.06, op=CUT, k=0.02)
        if self.style == "long":
            for s in (1, -1):
                t.wire((s * 0.125, 0.07, -0.03), (s * 0.170, -0.06, -0.03), (s * 0.140 + bx, -0.255 + by, -0.01 + bz), 0.058, m, 0.034, k=0.04)
            t.wire((0, 0.06, -0.10), (0, -0.08, -0.19), (bx, -0.27 + by, -0.10 + bz), 0.11, m, 0.07, k=0.05)
        elif self.style == "tail":
            t.ball(0.045, m, (0, 0.120, -0.165), k=0.02)
            t.wire((0, 0.120, -0.165), (bx * 0.5, 0.130, -0.290), (bx, -0.080 + by, -0.270 + bz), 0.044, m, 0.014, k=0.02)
        elif self.style == "bun":
            t.ball(0.072, m, (0, 0.205, -0.055), k=0.02)
        elif self.style == "curly":
            for i in range(26):
                y = 1 - 2 * (i + 0.5) / 34
                r, q = math.sqrt(max(1 - y * y, 0)), i * 2.399963
                x, z = r * math.sin(q), r * math.cos(q)
                if z > 0.45 and y < 0.55 or y < -0.25:
                    continue
                t.ball(0.045, m, (x * a * 1.08, y * b + 0.030, z * c * 1.05 - 0.012), k=0.014)
        elif self.style == "crest":
            for i in range(7):
                q = math.radians(62 - 26 * i)
                t.cone(0.034, 0.008, 0.115, m, (0, 0.040 + 0.225 * math.cos(q), -0.020 + 0.205 * math.sin(q)), rot=turn(0, math.degrees(q)), round=0.006, k=0.02)
        else:
            for x, z, w in ((-0.055, 0.085, -28), (0.005, 0.105, 4), (0.065, 0.080, 30), (0.0, 0.02, 12)):
                t.egg((0.046, 0.032, 0.060), m, (x, 0.160, z), rot=turn(w, -22), k=0.03)
        if self.glasses:
            ex, ey, r = self.body.eyes
            z = self.skin_at(ex, ey) + r * 0.78
            t = new(self.head)
            t.ring(r * 1.10, 0.0048, "spectacles", (ex + 0.003, ey - 0.003, z), axis=(0.10, 0.03, 1), twin=True)
            t.wire((-0.011, ey + 0.004, z + 0.003), (0, ey + 0.013, z + 0.009), (0.011, ey + 0.004, z + 0.003), 0.0042, "spectacles", 0.0042)
            t.limb((ex + r * 1.10, ey + 0.008, z - 0.006), (a + 0.006, ey + 0.010, -0.01), 0.0045, 0.0045, "spectacles", twin=True)

    def dress(self):
        new, c, k = self.new, self.cloth, self.body.thick
        t = new(self.waist)
        t.egg((0.172 * k, 0.19, 0.128 * k), c, (0, 0.040, 0.0))
        t.egg((0.160 * k, 0.15, 0.130 * k), c, (0, -0.115, 0.004), k=0.10)
        t.limb((-0.128, 0.172, -0.006), (0.128, 0.172, -0.006), 0.052, 0.052, c, k=0.06)
        t = new(self.neck)
        t.limb((0, -0.05, 0), (0, 0.07, 0.008), 0.054, 0.050, self.body.skin)
        if self.hood:
            t = new(self.neck)
            t.ring(0.092, 0.038, c, (0, -0.012, -0.045), rot=turn(0, 20))
            t = new(self.waist)
            for s in (1, -1):
                t.wire((s * 0.028, 0.190, 0.092 * k), (s * 0.034, 0.13, 0.148 * k), (s * 0.036, 0.055, 0.140 * k), 0.0045, "cord")
        t = new(self.hips)
        t.egg((0.146 * k, 0.10, 0.118 * k), "dark_jeans")
        for s, a, e, w, hand in self.arms:
            self.arm(s, a, e, w, c, r=(0.051, 0.045, 0.040))
        for s, a, q, f, foot in self.legs:
            self.leg(a, q, f, "dark_jeans", r=(0.076, 0.062, 0.054))
            self.shoe(foot, "sneaker", "sneaker_sole", size=0.98)
        self.hands()
        if self.phone > 0.01:
            h = self.arms[0][4]
            t = new(h)
            t.box((0.062, 0.120, 0.010), "phone", (0, 0.105, -0.030), round=0.005)
            t = new(h)
            t.ball(0.015, "phone_light", (0.012, 0.142, -0.024))
            k = 0.10 * self.phone
            self.pic.lamp(tuple(h.at(0.016, 0.145, 0.02)), (k, k, 1.1 * k), 0.02)


CLASS = [
    ("lena", dict(cloth="knit_mustard", hair="hair_brown", skin="skin_y", style="long", iris="iris_dark")),
    ("jonas", dict(cloth="hood_sky", hair="hair_blond", skin="skin_s", style="short", iris="iris_blue", hood=True)),
    ("aylin", dict(cloth="knit_rose", hair="hair_black", skin="skin_y", style="bun", iris="iris_brown", glasses=True)),
    ("kwame", dict(cloth="hood_coral", hair="hair_black", skin="skin_x", style="curly", iris="iris_dark", hood=True)),
    ("minh", dict(cloth="knit_navy", hair="hair_black", skin="skin_v", style="short", iris="iris_dark", glasses=True)),
    ("paul", dict(cloth="hood_olive", hair="hair_copper", skin="skin_s", style="curly", iris="iris_green", hood=True, beard=True)),
    ("sofia", dict(cloth="knit_mint", hair="hair_copper", skin="skin_s", style="tail", iris="iris_green")),
    ("nele", dict(cloth="hood_violet", hair="hair_teal", skin="skin_s", style="crest", iris="iris_grey", hood=True)),
    ("omar", dict(cloth="knit_teal", hair="hair_black", skin="skin_y", style="short", iris="iris_dark", beard=True)),
    ("ida", dict(cloth="knit_red", hair="hair_blond", skin="skin_s", style="tail", iris="iris_blue", glasses=True)),
    ("tim", dict(cloth="hood_sky", hair="hair_brown", skin="skin_s", style="curly", iris="iris_brown", hood=True, glasses=True)),
    ("amina", dict(cloth="knit_rose", hair="hair_black", skin="skin_x", style="long", iris="iris_dark")),
]
