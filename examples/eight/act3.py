"""Act three: someone has to begin."""

import maps
import props
import script
from play import *

STEP = (0.0, 0.42, 0.22)                    # in front of the door
EAGLE, KNIGHT, DRIVER = (0.05, 0, 3.0), (-0.95, 0, 3.25), (0.98, 0, 3.45)
KERB = Place((1.25, 0, 6.35), turn(90))     # where the yellow car stands


# ------------------------------------------------------- 9. the front door
def porch(pic, lamp):
    """The entrance alone, close up."""
    w = pic.thing(Place((0, 3.2, -0.15)))
    w.box((6, 6.4, 0.30), "bricks")
    w.box((1.16, 2.50, 1.0), "stone", (0, 1.67 - 3.2, 0), op=CUT)
    box(pic, (-3, 3.11, -0.1), (3, 3.25, 0.07), "stone", round=0.02)
    entrance(pic, lamp, bulb=False)


def circle(pic, k=1.0):
    """Where the lamp shines there is color."""
    if k > 0.01:
        pic.color((0, 1.75, 0.35), 0.35 + 1.55 * k, 0.7, k)


def drive(u):
    """The car on its way to the kerb, `u` = 0..1."""
    r, x0 = 2.2, 10.5
    line, bow, last = x0 - KERB.t[0] - r, r * math.pi / 2, 0.45
    l = u * (line + bow + last)
    z0 = KERB.t[2] + last
    if l < line:
        return Place((x0 - l, 0, z0 + r), turn(180))
    if l < line + bow:
        a = (l - line) / r
        return Place((KERB.t[0] + r - r * math.sin(a), 0, z0 + r * math.cos(a)), turn(180 - math.degrees(a)))
    return Place((KERB.t[0], 0, z0 - (l - line - bow)), turn(90))


def visitors(s):
    """They look more dangerous than they are, and more harmless."""
    out = []
    for name, at, yaw, group, o in (
            ("adler", EAGLE, 180, 2, dict(smile=-0.5, brows=(0, 0.6), lids=0.2, right=(-0.29, 0.90, 0.10), right_fist=0.65, right_way=(0, -1, 0.2))),
            ("ritter", KNIGHT, 163, 2, dict(smile=-0.3, brows=(0.2, 0.2), lids=0.3, left=(0.13, 1.00, 0.27), right=(-0.13, 1.00, 0.27), left_palm=(0.2, -1, 0), right_palm=(-0.2, -1, 0),
                                            left_way=(-0.5, 0.1, 1), right_way=(0.5, 0.1, 1), left_fist=0.4, right_fist=0.4)),
            ("fahrer", DRIVER, 197, 3, dict(smile=-0.1, brows=(0.6, -0.7), lids=0.12, left=(0.085, 0.84, 0.18), right=(-0.085, 0.84, 0.18), left_way=(-1, -0.2, 0.3), right_way=(1, -0.2, 0.3),
                                            left_fist=0.5, right_fist=0.5))):
        v = Visitor(name)
        v.tone, v.group = 0.0, group
        out.append(s.actor(name, v, at, yaw, hood=1.0, **o))
    return out


def snow_(pic, t, wide=False):
    """In front of the house; `wide`: for a camera that sees all of it."""
    snowfall(pic, t, *((((-14, 0, 0.6), (14, 16, 9)), 1400) if wide else (((-6, 0, 0.7), (6, 8, 9)), 300)))


def door_():
    s = Scene("door")

    def front(pic):
        facade(pic, {}, 1.0)
        props.opposite(pic)
        night(pic, 0.0)
        circle(pic)
    s.sets["front"] = front
    s.sets["porch"] = lambda pic: night(pic, 0.0)
    a, c = s.start, S("car")
    on = Track(0.0)
    on.to(a + 2.75, 1.0, 0.04)
    on.to(a + 2.84, 0.0, 0.04)
    on.to(a + 3.15, 1.0, 0.06)
    s.sound(a + 2.75, "buzz", 0.5).sound(a + 3.15, "lamp", 1.0)
    bulb = np.array([0.0, 3.40, 0.36])
    # On the ladder, next to the lantern.
    b = s.actor("broemmel", grey(), (-0.44, 1.87, 0.25), 30, lids=0.3, brows=(0.2, 0.6), smile=-0.35, see=tuple(bulb + (0, -0.09, 0)),
                left=("world", *(bulb + (-0.045, -0.155, 0.045))), left_way=(0.35, 0.9, -0.1), left_palm=(-0.2, 0.2, 1), left_fist=0.45,
                right=(-0.10, 1.10, 0.36), right_way=(0.35, 0.65, 0.8), right_palm=(0, 0.6, -1), right_fist=0.85)
    for i in range(5):
        q = a + 0.25 + 0.48 * i
        b.score(q, 0.24, left_palm=(0.95, 0.1, 0.35)).score(q + 0.27, 0.15, left_palm=(-0.35, 0.2, 1))
        s.sound(q, "squeak", 0.5)
    b.score(a + 3.15, 0.12, lids=0.85, head=(0, -5, 0)).score(a + 3.55, 0.4, lids=0.30, smile=0.15, brows=(0.6, -0.1), head=(0, 0, 5))
    b.hold(lambda pic, w, t: props.torch(pic, w.puppet, w.palm("right"), 0.8 if t < a + 3.3 else 0.0, bulb), a - 1, c)
    ad, ri, fa = visitors(s)
    b.put(c, STEP, 0).score(c, 0, see=(0.8, 1.2, 6.0), left=(0.075, 0.80, 0.27), right=(-0.075, 0.78, 0.27), left_way=(-1, 0.3, 0.3), right_way=(1, 0.2, 0.3), left_palm=(0, 0.3, 1),
                            right_palm=(0, 0.3, 1), left_fist=0.5, right_fist=0.5, lids=0.1, brows=(0.7, -0.7), smile=-0.3, head=(0, 0, 0))
    for v in (ad, ri, fa):
        v.place = ("front",)
        v.score(-1e8, 0, see=b)
        v.show(-1e9, False).show(c + 2.7)
    b.place = ("porch", "front")
    warm(s, b, -1e9, 1, lambda p: his_hands(p, (1,)))
    warm(s, b, a + 3.15, 0.7, lambda p: his_hands(p, (0,)))
    # They come.
    for v, x, z, d in ((ad, 0.10, 4.75, 0.0), (ri, -0.80, 4.85, 0.12), (fa, 0.86, 4.95, 0.25)):
        end = v.first.copy()
        v.first = np.array([x, 0, z])
        v.walk(c + 2.75 + d, c + 4.55 + d, (end[0], end[2]), step=0.45, yaw=v.first_yaw)
    s.sound(c, "car", 1.0, dur=2.5).sound(c + 2.25, "brake", 0.8).sound(c + 2.72, "cardoor", 0.9, pan=0.3).sound(c + 2.95, "cardoor", 0.8, pan=0.2).sound(c + 3.25, "cardoor", 0.7, pan=0.35)
    # A man alone under a lamp.
    t0 = S("b33")
    b.score(c + 2.6, 0.01, see=ad)
    b.score(t0 - 0.5, 0.25, head=(0, 5, 0)).score(t0 - 0.2, 0.3, head=(0, -3, 0), brows=(0.3, -0.5))
    s.sound(t0 - 0.45, "gulp", 0.6)
    b.score(t0, 0.3, left=(0.20, 0.92, 0.24), left_way=(0.6, 0.6, 0.8), left_palm=(0, -1, 0.3), left_fist=0.15).score(E("b33"), 0.4, left=(0.075, 0.80, 0.27), left_way=(-1, 0.3, 0.3), left_palm=(0, 0.3, 1), left_fist=0.5)
    b.also.append(tremble(c, S("b39"), 0.35))
    ad.score(M("a1", 0.0), 0.3, head=(0, -5, 0))
    ad.score(M("a1", 0.34), 0.3, left=(0.10, 1.12, 0.20), left_way=(-1, 0.2, 0.1), left_fist=0.9, left_point=0.0).score(M("a1", 0.62), 0.35, left=(0.42, 1.10, 0.02), left_way=(1, 0.3, -0.2), left_palm=(0, 0, 1))
    ad.score(E("a1", 0.2), 0.5, left=None, left_fist=0.25, head=(0, 0, 0))
    ri.score(M("a1", 0.70), 0.25, head=(0, 9, 0)).score(E("a1"), 0.3, head=(0, 0, 0))
    fa.score(S("f1", -0.15), 0.3, left=(0.25, 1.20, 0.20), left_way=(0.1, 1, 0.1), left_palm=(0, 0, -1), left_fist=0.05, smile=0.25, head=(0, 0, 8))
    for i in range(2):
        fa.score(S("f1", 0.25 + 0.3 * i), 0.13, left_way=(0.45, 1, 0.1)).score(S("f1", 0.40 + 0.3 * i), 0.13, left_way=(-0.25, 1, 0.1))
    fa.score(E("f1", 0.1), 0.4, left=(0.085, 0.84, 0.18), left_way=(-1, -0.2, 0.3), left_palm=(0, 0.3, 1), left_fist=0.5, smile=-0.1, head=(0, 5, 0))
    for v in (ad, ri):
        v.score(M("f1", 0.55), 0.3, see=fa).score(E("f1", 0.35), 0.35, see=b)
    ad.score(S("a2", 0.1), 0.35, left=(0.32, 1.02, 0.24), left_way=(0.6, 0.3, 0.8), left_palm=(0, -1, 0)).score(E("a2", 0.1), 0.5, left=None, left_palm=(1, 0, 0))
    b.score(S("b34", -0.35), 0.35, lean=-3, head=(0, -4, 0), brows=(0.1, 0.5), lids=0.3, smile=-0.25)
    b.score(M("b34", 0.55), 0.35, left=(0.10, 0.70, -0.16), right=(-0.10, 0.70, -0.16), left_way=(-1, -0.3, 0), right_way=(1, -0.3, 0), left_elbow=(1, 0, -0.5), right_elbow=(-1, 0, -0.5))
    ad.score(S("a3"), 0.2, brows=(0.9, 0.0), head=(0, -4, -6), lids=0.0).score(E("a3", 0.3), 0.3, brows=(0.1, 0.5), head=(0, 0, 0), lids=0.2)
    b.score(S("b35"), 0.3, right=(-0.34, 1.00, 0.26), right_way=(-0.5, 0.2, 1), right_palm=(0, -1, 0.1), right_fist=0.1, right_elbow=(-0.6, -0.5, -0.5))
    b.score(M("b35", 0.36), 0.3, left=(0.44, 1.13, 0.12), left_way=(1, 0.15, 0.2), left_palm=(0, 1, 0), left_fist=0.85, left_point=1, left_elbow=(0.6, -0.5, -0.5), right=(-0.12, 0.84, 0.26), right_way=(1, 0.1, 0.3))
    b.score(M("b35", 0.74), 0.3, left=(0.28, 1.00, 0.30), left_way=(0.3, 0.3, 1), left_palm=(0, -1, 0), left_fist=0.1, left_point=0, right=(-0.28, 1.00, 0.30), right_way=(-0.3, 0.3, 1))
    b.score(E("b35", 0.3), 0.4, left=(0.10, 0.84, 0.25), right=(-0.10, 0.82, 0.26), left_way=(-1, 0.2, 0.3), right_way=(1, 0.2, 0.3), left_palm=(0, 0.3, 1), right_palm=(0, 0.3, 1), left_fist=0.5, right_fist=0.5)
    fa.score(S("f2", -0.2), 0.25, head=(0, -5, 0), brows=(1.0, -0.3), lids=0.0, smile=0.5, lean=6).score(E("f2", 0.5), 0.3, head=(0, 8, 0), smile=-0.2, lean=0, brows=(0.6, -0.8))
    ad.score(E("f2", 0.05), 0.3, see=fa, brows=(0, 1.0)).score(S("a4", 0.1), 0.3, see=b)
    ri.score(E("f2", 0.15), 0.3, see=fa).score(S("a4", 0.4), 0.3, see=b)
    ad.score(S("a4"), 0.25, lean=10, brows=(0, 1.0), lids=0.1, right=(-0.34, 1.30, 0.24), right_way=(0, 1, 0.2), right_palm=(0, 0, -1), right_fist=0.8)
    for i in range(3):
        ad.score(M("a4", 0.45 + 0.18 * i), 0.12, right=(-0.32, 1.22, 0.34)).score(M("a4", 0.54 + 0.18 * i), 0.14, right=(-0.34, 1.30, 0.24))
    ad.score(E("a4", 0.4), 0.5, lean=2, right=(-0.29, 0.90, 0.10), right_way=(0, -1, 0.2), right_fist=0.65)
    b.score(S("a4", 0.2), 0.25, lean=-7, lids=0.0, brows=(0.9, -0.8))
    # The truth.
    b.score(S("b36", -0.3), 0.5, lean=0, see=(0.3, 0.9, 2.2), lids=0.45, head=(0, 5, 0), brows=(0.4, -0.7))
    b.score(M("b36", 0.16), 0.5, see=ad, lids=0.22, head=(0, 0, 0))
    b.score(M("b36", 0.62), 0.5, lean=4, brows=(0.7, -0.5), left=(0.20, 0.95, 0.30), left_way=(0.2, 0.3, 1), left_palm=(0, -1, 0), left_fist=0.15).score(E("b36", 0.4), 0.5, left=(0.06, 1.00, 0.24), left_way=(-1, 0.3, 0.1), left_palm=(0, 0, 1), lean=0)
    b.score(S("b37", -0.3), 0.6, see=(0.1, 1.35, 2.4), lids=0.35, smile=0.15, brows=(0.6, -1.0), head=(0, 3, 6))
    b.score(E("b37", 0.5), 0.4, see=ad, smile=-0.2, head=(0, 0, 0))
    ri.score(E("b37", 0.1), 0.5, see=ad, brows=(0.6, -0.3))
    fa.score(S("b37", 0.5), 0.6, head=(0, 8, 0), brows=(0.8, -1.0))
    g = S("a5", -0.55)
    ad.walk(g, g + 1.75, (0.04, 1.72), step=0.43, yaw=180)
    b.score(g + 0.3, 0.5, lids=0.0, brows=(1.0, -1.0), lean=-9, hip=0.58, left=(0.13, 0.98, 0.22), right=(-0.13, 0.98, 0.22), left_way=(-0.4, 1, 0.2), right_way=(0.4, 1, 0.2), left_palm=(0, 0, 1), right_palm=(0, 0, 1))
    b.score(S("b38", -0.25), 0.5, lean=-3, hip=0.61, brows=(0.6, -0.3), lids=0.12)
    b.score(E("b38", 0.3), 0.6, left=None, right=None, hip=0.62, lean=-1, head=(0, -3, 0), brows=(0.3, 0.1), lids=0.2, left_fist=0.8, right_fist=0.8, left_palm=(1, 0, 0), right_palm=(-1, 0, 0), left_way=(0, -1, 0.1), right_way=(0, -1, 0.1))
    b.score(S("b39", 0.05), 0.4, right=(-0.27, 1.42, 0.16), right_way=(-0.15, 1, -0.1), right_palm=(0, 0, -1), right_fist=0.85, right_point=1, see=(0.0, 1.9, 2.6))
    b.score(M("b39", 0.30), 0.4, right=(-0.24, 1.50, 0.10)).score(M("b39", 0.36), 0.4, see=ad)
    b.score(M("b39", 0.66), 0.45, right=(-0.03, 1.02, 0.235), right_way=(0.9, 0.35, 0.1), right_palm=(0, 0, 1), right_fist=0.1, right_point=0, lean=-3, head=(0, -5, 0), smile=0.05)
    warm(s, b, M("b39", 0.68), 1.2, his_chest)
    b.score(S("b40", -0.1), 0.35, right=(-0.16, 1.05, 0.42), right_way=(0.1, 0.1, 1), right_palm=(0, 1, 0), right_fist=0.85, right_point=1, smile=-0.3, brows=(0.0, 0.5), lids=0.25)
    b.score(M("b40", 0.50), 0.18, head=(-9, -3, 0)).score(M("b40", 0.66), 0.2, head=(9, -3, 0)).score(M("b40", 0.86), 0.2, head=(0, -4, 0))
    b.score(E("b40", 0.25), 0.5, right=None, right_point=0, right_way=(0, -1, 0.1), right_palm=(-1, 0, 0))
    ad.score(M("b40", 0.7), 0.5, brows=(0.3, 0.2), head=(0, 4, 0))

    def more(pic, t, place):
        if place == "porch":
            porch(pic, on.at(t))
            circle(pic, smooth(t, a + 3.15, a + 3.9))
            props.ladder(pic, Place((-0.44, 0.42, 0.25), turn(90)), 1.45, 5)
            props.light_bulb(pic, bulb, on.at(t), 1.35)
            snowfall(pic, t, ((-2, 1.8, 0.5), (2, 4.6, 2.4)), 90, (0.006, 0.012))
            return
        props.ladder(pic, Place((-0.66, 0.42, 0.21), turn(84)), 1.45, 5)
        u = clamp((t - c) / 2.5)
        p = drive(1 - (1 - u) ** 1.9)
        d = t - c - 2.35
        if 0 < d < 1.6:
            p = p.turned(0, 0, -2.6 * math.exp(-3 * d) * math.sin(9 * d + 0.5))
        props.car(pic, p, 1.0)
        snow_(pic, t)
        for v, k in ((ad, "right"), (ri, "right")):
            if v.visible(t) and v.puppet.pose is not None:
                props.stone(pic, v.puppet, v.palm(k))
    s.things.append(more)
    for v in (ad, ri, fa):
        v.puppet.pose = None
    # Cuts.
    s.shot(a, Camera((0.92, 3.00, 2.15), (-0.20, 3.20, 0.3), 42, focus=(-0.15, 3.25, 0.35), lens=0.008).to(a + 0.1, 4.2, eye=(0.72, 2.98, 1.95)), "porch")
    s.shot(c, Camera((-0.35, 1.72, 0.75), (0.75, 1.02, 8), 27, focus=(1.25, 0.6, 5), lens=0.003), "front", without=("broemmel",))
    s.shot(c + 2.62, Camera((0.28, 0.66, 1.35), (0.28, 1.24, 5), 25, focus=(0.1, 1.2, 3.4), lens=0.003).to(c + 2.7, 2.2, eye=(0.20, 0.72, 1.20)), "front", without=("broemmel",))
    his = lambda z, **o: Camera((0.44, 1.72, 2.25), (-0.04, 1.62, 0.22), z, focus=(0, 1.7, 0.3), lens=0.009, **o)
    three = lambda z=33: Camera((-0.30, 1.92, 0.72), (0.0, 1.44, 3.2), z, focus=(0, 1.5, 3.0), lens=0.007)
    eagle = lambda z=56: Camera((-0.22, 1.80, 1.15), (0.05, 1.56, 3.0), z, focus=(0.05, 1.6, 2.95), lens=0.010)
    boy = lambda z=60: Camera((0.30, 1.72, 1.35), (0.97, 1.36, 3.45), z, focus=(0.97, 1.4, 3.4), lens=0.010)
    s.shot(t0 - 0.55, his(40), "front")
    s.shot(S("a1", -0.15), three(), "front")
    s.shot(S("f1", -0.25), boy(50), "front")
    s.shot(S("a2", -0.2), eagle(50), "front")
    s.shot(S("b34", -0.4), his(54), "front")
    s.shot(S("a3", -0.15), eagle(62), "front")
    s.shot(S("b35", -0.2), his(42), "front")
    s.shot(S("f2", -0.25), three(38), "front")
    s.shot(S("a4", -0.1), eagle(56), "front")
    s.shot(S("b36", -0.35), his(52).to(S("b36"), E("b37") - S("b36"), eye=(0.26, 1.70, 1.72), zoom=58), "front")
    s.shot(g - 0.05, Camera((1.02, 2.10, 4.3), (0.0, 1.45, 0.5), 36, focus=(0, 1.6, 0.3), lens=0.004), "front", without=("fahrer",))
    s.shot(S("b38", -0.4), Camera((0.10, 2.10, 1.50), (0.0, 1.64, 0.2), 42, focus=(0, 1.7, 0.3), lens=0.009), "front")
    s.shot(S("b39", -0.3), Camera((0.36, 1.42, 1.62), (-0.04, 1.66, 0.22), 42, focus=(0, 1.7, 0.3), lens=0.008).to(S("b39"), E("b39") - S("b39"), eye=(0.30, 1.38, 1.42), zoom=45), "front")
    s.shot(S("b40", -0.25), his(60), "front")
    return s


# ---------------------------------------------------------- 10. the lights
def people(s, place="house"):
    """Everybody at their own window, looking out."""
    std = dict(smile=0.1, lids=0.2, see=(0.0, 1.5, 4.0))
    q = {}

    def add(name, puppet, at, yaw=0, **o):
        q[name] = a = s.actor(name, puppet, at, yaw, **{**std, **o})
        a.place = (place,)
    add("ruth", Ruth(), inside("ruth", 0.30, -0.50, 1.42, 1.04), -6)
    add("mia", Mia(), inside("mia", -0.02, -0.40, 1.02, 0.84))
    add("tom", Tom(), inside("mia", -0.44, -0.74, 1.80, 1.34), 12)
    add("emil", Emil(), inside("mia", 0.42, -0.74, 1.72, 1.24), -12)
    for name, x, over in (("paula", 0.0, 1.10), ("mr_yildiz", -0.30, 1.10), ("mrs_yildiz", 0.30, 1.04), ("tran", 0.05, 1.10), ("schulze", 0.16, 1.08), ("amara", 0.0, 1.10)):
        add(name, NEIGHBOURS[name](), inside("yildiz" if "yildiz" in name else name, x, -0.48, 1.68, over), -6 * np.sign(x))
    return q


def akimbo(a, t, dur=0.35):
    """Hands on the hips."""
    a.score(t, dur, left=(0.25, a.puppet.body.hip + 0.14, 0.05), right=(-0.25, a.puppet.body.hip + 0.14, 0.05), left_way=(-1, -0.3, 0.4), right_way=(1, -0.3, 0.4),
            left_palm=(0, 1, -0.5), right_palm=(0, 1, -0.5), left_elbow=(1, 0, -0.3), right_elbow=(-1, 0, -0.3), left_fist=0.5, right_fist=0.5)


def crossed(a, t, dur=0.45):
    """Arms across the chest."""
    b = a.puppet.body
    y = b.hip + b.waist + b.chest - 0.15
    a.score(t, dur, left=(-0.09, y + 0.03, 0.235), right=(0.09, y - 0.03, 0.205), left_way=(-1, 0.15, -0.1), right_way=(1, 0.15, -0.1), left_palm=(0, 0.3, 1), right_palm=(0, 0.3, 1),
            left_elbow=(1, -0.5, 0.35), right_elbow=(-1, -0.5, 0.35), left_fist=0.35, right_fist=0.35)


def lights_():
    s = Scene("lights")
    w = S("windows")
    on = {n: Track(0.0) for n in ("ruth", "mia", "paula", "yildiz", "tran", "schulze", "amara")}
    # A tune of eight notes goes round and round. Every window adds the next
    # of them, when its turn comes.
    T = {n: w + 0.75 + script.LOOP * (i + (i > 0) + i / 8) for i, n in enumerate(on)}
    for i, (n, t) in enumerate(T.items()):
        on[n].to(t, 1.0, 0.10)
        s.sound(t, "switch", 0.9).sound(t, "tone", 1.0, n=i)
    flood = Track(0.0)
    flood.to(w + 13.5, 1.0, 3.4)
    s.sets["house"] = lambda pic: None

    def back(pic):
        facade(pic, {}, 1.0)
        props.opposite(pic)
        night(pic, 1.0)
        for x, c in ((-2.4, (1.0, 0.42, 0.62)), (2.4, (1.0, 0.75, 0.35)), (0.0, (0.45, 0.62, 1.0))):
            pic.lamp((x, 6.4, 1.6), tuple(9 * k for k in c), 0.5)
    s.sets["back"] = back
    b = s.actor("broemmel", grey(), STEP, 0, lids=0.12, brows=(0.6, -0.4), smile=-0.1, left_fist=0.6, right_fist=0.6)
    ad, ri, fa = visitors(s)
    ad.first = np.array([0.04, 0, 1.72])
    b.score(-1e8, 0, see=ad)
    for v in (ad, ri, fa):
        v.score(-1e8, 0, see=b)
    warm(s, b, -1e9, 1, his_hands)
    warm(s, b, -1e9, 1, his_chest)
    warm(s, b, w + 14.2, 1.5, his_cheeks, share=0.8)
    # They look up, and take a step back.
    up = lambda n: (WINDOWS[n][0], WINDOWS[n][1], 0.0)
    for v, d in ((ad, 0.0), (ri, 0.1), (fa, 0.2)):
        v.score(T["ruth"] + 0.1 + d, 0.3, see=up("ruth")).score(T["mia"] + 0.2 + d, 0.3, see=up("mia"))
        v.score(w + 13.2, 0, see=up("amara")).score(w + 14.4 + d, 0.8, see=up("paula")).score(w + 15.8 + d, 0.8, see=up("yildiz"))
    ad.walk(w + 14.0, w + 15.4, (0.05, 2.95), step=0.36, yaw=180, back=True)
    b.score(w + 1.0, 0.4, see=(1.2, 0.6, 2.4)).score(w + 14.3, 0.8, see=(0.5, 1.0, 4.0), smile=0.2)
    q = people(s)
    # Each in their own way.
    akimbo(q["ruth"], w - 1, 0)
    q["ruth"].score(w - 1, 0, smile=-0.35, brows=(0.0, 0.6), lids=0.3).score(w + 2.3, 0.25, head=(0, 7, 0)).score(w + 2.6, 0.3, head=(0, -2, 0))
    m = q["mia"]
    m.score(w - 1, 0, smile=-0.2, brows=(0.1, 0.5), left=(0.05, 0.66, 0.24), left_way=(-0.6, 0.2, 1))
    m.score(T["mia"] + 0.35, 0.25, left=(0.19, 0.80, 0.19), right=(-0.19, 0.80, 0.19), left_way=(-0.1, 0.6, 0.8), right_way=(0.1, 0.6, 0.8), left_fist=0.55, right_fist=0.55, left_palm=(0, 1, -0.6), right_palm=(0, 1, -0.6),
            open=0.9, brows=(0, 1.0)).score(T["mia"] + 1.0, 0.3, open=0.0)
    crossed(q["tom"], w - 1, 0)
    q["tom"].score(w - 1, 0, brows=(0, 0.8), smile=-0.4, lids=0.25)
    q["emil"].score(w - 1, 0, right=("world", *(np.array(inside("mia", 0.07, -0.44, 1.02, 0.84)) + (0, 0.60, 0))), right_way=(-1, -0.2, 0.2), right_palm=(0, 1, 0), brows=(0.2, 0.4), smile=-0.25)
    p = q["paula"]
    p.score(w - 1, 0, lids=1.0, smile=0.6, see=(1.95, 11.0, 3.0))
    p.also.append(lambda pose, t: sway(1.2, 2.0)(pose, t) if t < T["paula"] + 0.15 else None)
    p.score(T["paula"] + 0.2, 0.2, lids=0.0, smile=-0.1, brows=(0.9, -0.1), see=(0, 1.5, 4)).score(T["paula"] + 0.55, 0.35, right=(-0.27, 1.43, 0.08), right_way=(0.25, 1, 0.1), right_palm=(-1, 0, 0), brows=(0, 0.7), lids=0.25, smile=-0.4)
    y = q["mr_yildiz"]
    y.score(w - 1, 0, right=(-0.10, 1.08, 0.30), right_way=(0.5, 0.5, 0.8), right_palm=(-1, 0, 0), right_fist=0.55, brows=(0, 0.4), smile=-0.2)
    y.score(T["yildiz"] + 0.2, 0.35, right=(-0.03, 1.28, 0.25), head=(0, -6, 0)).score(T["yildiz"] + 0.85, 0.3, right=(-0.10, 1.08, 0.30), head=(0, 2, 0))
    y.hold(lambda pic, a, t: props.glass_of_tea(pic, a.puppet, a.palm("right")))
    akimbo(q["mrs_yildiz"], w - 1, 0)
    q["mrs_yildiz"].score(w - 1, 0, brows=(0, 0.6), smile=-0.35, lids=0.28)
    q["tran"].score(w - 1, 0, smile=-0.25, brows=(0, 0.4), lids=0.3)
    crossed(q["tran"], T["tran"] + 0.1)
    q["schulze"].score(w - 1, 0, smile=-0.45, brows=(0, 0.9), lids=0.2, left=(0.25, 0.88, 0.05), left_way=(-1, -0.3, 0.4), left_palm=(0, 1, -0.5), left_elbow=(1, 0, -0.3), left_fist=0.5, right=(-0.34, 0.93, 0.30), right_way=(-0.2, 0, 1), right_palm=(0, 1, 0))
    am = q["amara"]
    am.score(w - 1, 0, right=(-0.20, 1.42, 0.13), right_way=(0.2, 1, 0.05), right_palm=(-1, 0, 0.2), right_fist=0.5, brows=(0.2, 0.5), smile=-0.2)
    am.hold(lambda pic, a, t: props.phone(pic, a.puppet, a.palm("right")))
    am.score(T["amara"] + 0.3, 0.25, head=(0, 7, 0)).score(T["amara"] + 0.55, 0.25, head=(0, 0, 0))
    barks = [T["schulze"] + k for k in (0.25, 0.55, 0.85)]
    for t in barks:
        s.sound(t, "bark", 1.0, pan=-0.3)
    dog = Dachshund()
    # After that.
    t1 = S("w1", -0.3)
    ri.score(t1, 0.5, see=up("mia")).score(t1 + 0.7, 0.5, see=up("paula"), brows=(0.9, -0.5), lids=0.0)
    ad.score(t1 - 0.01, 0, see=b, head=(0, 5, 0), brows=(0.1, -0.1), lids=0.35)
    t2 = S("a6")
    ad.score(t2 - 0.45, 0.4, see=ri, head=(0, 0, 0)).score(E("a6", -0.1), 0.4, see=(-3, 0.4, 5))
    ri.score(t2 + 0.1, 0.3, see=ad)
    drop = t2 - 0.55
    s.sound(drop + 0.36, "thud", 0.7)
    l = S("leave")
    ad.score(drop, 0.2, right_fist=0.1).score(l - 0.2, 0.3, see=None, right=None, left=None, right_fist=0.3)
    ad.walk(l - 0.15, l + 4.6, [(-0.6, 3.9), (-7.0, 5.2)], step=0.48)
    ri.score(l + 0.1, 0.3, see=None, left=None, right=None).walk(l + 0.1, l + 4.8, [(-1.5, 3.8), (-7.2, 4.6)], step=0.52)
    fa.score(t2, 0.3, see=ad).score(l + 0.3, 0.4, see=lambda t: ad.eyes(t)).score(l + 2.0, 0.5, see=b)
    t3 = S("f3")
    fa.score(t3 - 0.3, 0.3, head=(0, -3, 7), brows=(0.9, -0.9), lids=0.05, smile=0.2, left=(0.12, 0.96, 0.25), right=(-0.12, 0.96, 0.25), left_way=(-0.8, 0.4, 0.3), right_way=(0.8, 0.4, 0.3), left_palm=(0, 0.2, 1), right_palm=(0, 0.2, 1))
    u = q["ruth"]
    t4 = S("r19", -0.25)
    u.score(t4, 0, see=(0.98, 1.5, 3.4), lean=17, left=(0.28, 0.985, 0.34), right=(-0.28, 0.985, 0.34), left_way=(-0.2, 0, 1), right_way=(0.2, 0, 1), left_palm=(0, 1, 0), right_palm=(0, 1, 0), left_fist=0.2, right_fist=0.2)
    for i, k in enumerate((0.0, 0.19, 0.38, 0.52)):
        u.score(M("r19", k, 0.08), 0.18, head=(0, 7, 4 * (-1) ** i)).score(M("r19", k, 0.34), 0.2, head=(0, -2, 0))
    u.score(M("r19", 0.66), 0.3, right=(-0.20, 1.26, 0.34), right_way=(0, 1, 0.2), right_palm=(0, 0, -1), right_fist=0.9, right_point=1, brows=(0.4, 0.5))
    t5 = S("f4", -1.15)
    fa.score(t5 - 0.3, 0, see=up("ruth"), head=(0, 0, 0))
    fa.score(t5, 0.35, left=(0.17, 1.44, 0.03), right=(-0.17, 1.44, 0.03), left_way=(-0.2, 1, -0.4), right_way=(0.2, 1, -0.4), left_palm=(1, 0, 0), right_palm=(-1, 0, 0), left_fist=0.6, right_fist=0.6)
    fa.score(t5 + 0.42, 0, hood=0.0).score(t5 + 0.40, 0.28, left=(0.20, 1.26, -0.10), right=(-0.20, 1.26, -0.10))
    fa.score(t5 + 0.75, 0.45, left=(0.10, 0.86, 0.22), right=(-0.10, 0.86, 0.22), left_way=(-1, 0, 0.3), right_way=(1, 0, 0.3), left_palm=(0, 0.3, 1), right_palm=(0, 0.3, 1), see=b, head=(0, 7, 0), smile=-0.1)
    s.sound(t5 + 0.4, "cloth", 0.6)

    def blood(pic, t, place):
        k = smooth(t, t5 + 0.42, t5 + 1.6)
        if k > 0 and place == "back":
            pic.color(tuple(fa.puppet.head.at(0, 0, 0)), 0.1 + 1.9 * k, 0.3, 1.0, group=3)
    s.things.append(blood)

    def more(pic, t, place):
        if place == "house":
            lit = {n: k.at(t) for n, k in on.items()}
            facade(pic, lit, 1.0)
            night(pic, 0.0)
            circle(pic)
            for n, k in lit.items():
                wx, wy, _ = WINDOWS[n]
                if k > 0.01:
                    pic.color((wx, wy, 0.1), 1.35, 0.8, k)
                    pic.color((wx, wy, -1.15), 2.05, 0.35, k)
            g = flood.at(t)
            if g > 0:
                pic.color((0, 0, 1), -1.0 + 15 * g, 1.6, 1.0, plane=True)
            wx, wy, _ = WINDOWS["ruth"]
            candlestick(pic, (wx - 0.28, wy - SILL, -0.17), 9, t=t)
            pic.color((wx - 0.28, wy - 0.45, -0.1), 0.55, 0.5, 1.0)
            wx, wy, _ = WINDOWS["mia"]
            rainbow_lamp(pic, Place((wx + 0.10, wy - SILL, -0.15), turn(8)), lit["mia"], 1.15)
            wx, wy, _ = WINDOWS["schulze"]
            k = max([0.0] + [1 - abs(t - z - 0.06) / 0.10 for z in barks])
            dog.build(pic, (wx - 0.34, wy - SILL + 0.01 + 0.02 * max(k, 0), -0.16), 24, (0, -10 * max(k, 0), 0), max(k, 0), max(k, 0))
        else:
            # The stone is no longer wanted.
            if t < drop:
                props.stone(pic, ad.puppet, ad.palm("right"))
                more.last = ad.palm("right").at(0, 0.05, -0.04)
            else:
                z = t - drop
                x0, y0, z0 = getattr(more, "last", (0.35, 0.9, 2.9))
                pic.thing(Place((x0, max(y0 - 4.9 * z * z, 0.03), z0))).egg((0.050, 0.042, 0.038), "stone_hand")
        props.car(pic, KERB, 1.0)
        props.ladder(pic, Place((-0.66, 0.42, 0.21), turn(84)), 1.45, 5)
        snow_(pic, t, place == "house")
    s.things.append(more)
    street = ("broemmel", "adler", "ritter", "fahrer")
    far = Camera((0.9, 1.45, 12.9), (0.25, 5.6, 0), 23)
    s.shot(w, far, "house")

    def close(name, t, dx=0.5, z=64, aim=-0.02, **o):
        wx, wy, _ = WINDOWS[name]
        s.shot(w + t, Camera((wx + dx, wy - 0.42, 3.7), (wx, wy + aim, 0), z, focus=(wx, wy, -0.4), lens=0.008, **o), "house", without=street)
    close("ruth", 1.6, -0.5)
    for i, n in enumerate(T):
        if i:
            close(n, T[n] - w - 0.36, 0.5 if i % 2 else -0.5, 62 if n == "mia" else 64)
    s.shot(w + 13.25, Camera((0.9, 1.45, 12.9), (0.25, 5.6, 0), 23).to(w + 13.3, 4.2, eye=(0.5, 1.7, 13.2), aim=(0.1, 5.5, 0)), "house")
    three = lambda z=33: Camera((-0.30, 1.92, 0.72), (0.0, 1.44, 3.2), z, focus=(0, 1.5, 3.0), lens=0.007)
    s.shot(t1, Camera((-0.25, 1.90, 1.25), (-0.93, 1.66, 3.25), 52, focus=(-0.95, 1.7, 3.2), lens=0.009), "back")
    s.shot(t2 - 0.75, three(32), "back")
    s.shot(t3 - 0.35, Camera((0.30, 1.72, 1.35), (0.97, 1.38, 3.45), 56, focus=(0.97, 1.4, 3.4), lens=0.010), "back")
    wx, wy, _ = WINDOWS["ruth"]
    s.shot(t4, Camera((wx - 0.7, wy - 1.5, 3.3), (wx + 0.04, wy - 0.02, -0.1), 58, focus=(wx, wy, -0.3), lens=0.008), "house", without=street)
    s.shot(t5 - 0.25, Camera((0.34, 1.70, 1.50), (0.97, 1.36, 3.45), 54, focus=(0.97, 1.4, 3.4), lens=0.010).to(t5 + 0.5, 2.5, zoom=62), "back")
    return s


# ------------------------------------------------------------ 11. surprise
def hall_light(pic, k=1.0):
    """From the stairs, through the open door."""
    pic.lamp((0.50, 2.20, -2.15), tuple(5.0 * k * q for q in (1.0, 0.86, 0.62)), 0.10)


def cheer(a, t, dur=1.6, seed=0):
    """Arms up, jump."""
    r = random.Random(seed)
    b = a.puppet.body
    top = b.hip + b.waist + b.chest + 0.34 * (b.upper + b.lower) / 0.48
    a.score(t, 0.14, left=(b.shoulders + 0.13, top, 0.10), right=(-b.shoulders - 0.13, top, 0.10), left_way=(0.35, 1, 0.1), right_way=(-0.35, 1, 0.1), left_palm=(0, 0, -1), right_palm=(0, 0, -1),
            left_fist=0.0, right_fist=0.0, open=0.9, smile=1.0, brows=(0.8, 0), lids=0.12)
    a.score(t + 0.7, 0.3, open=0.3)
    a.also.append(hop(t + r.uniform(0, 0.08), 0.06 + 0.05 * r.random(), 0.40, 2))
    for i in range(3):
        q = t + 0.25 + 0.3 * i
        a.score(q, 0.14, left_way=(0.7, 1, 0.1), right_way=(-0.1, 1, 0.1)).score(q + 0.15, 0.14, left_way=(0.1, 1, 0.1), right_way=(-0.7, 1, 0.1))
    a.score(t + dur, 0.5, left=(b.shoulders + 0.05, top - 0.40, 0.22), right=(-b.shoulders - 0.05, top - 0.40, 0.22), open=0.0, smile=0.8)


def young(hood=0.0):
    """The driver without his hood."""
    v = Visitor("fahrer", hood=False)
    return v


CROWD = dict(mia=(1.04, 0, -0.16), ruth=(0.66, 0, 0.60), emil=(1.22, 0, 0.72), tom=(1.66, 0, 1.06), paula=(2.16, 0, 1.08), mr_yildiz=(2.64, 0, 1.06), mrs_yildiz=(3.06, 0, 0.98),
             tran=(3.42, 0, 1.18), amara=(0.94, 0, 1.24), schulze=(2.90, 0, 1.42), fahrer=(0.44, 0, 0.12))


def crowd(s, at=CROWD, to=(0.74, 1.3, -1.5), **o):
    """Everybody who has a light."""
    make = dict(mia=Mia, ruth=Ruth, emil=Emil, tom=Tom, fahrer=young, **NEIGHBOURS)
    out = {}
    for n, p in at.items():
        yaw = math.degrees(math.atan2(to[0] - p[0], to[2] - p[2]))
        out[n] = s.actor(n, make[n](), p, yaw, see=to, **{**dict(smile=0.5, lids=0.2, brows=(0.3, 0)), **o})
        if n == "fahrer":
            out[n].score(-1e9, 0, hood=0.0)
    return out


def surprise_():
    s = Scene("surprise")
    s.sets["light"] = lambda pic: (party_room(pic, 1.0, None, crisps=False), hall_light(pic, 0.5))
    s.sets["dusk"] = lambda pic: party_room(pic, 0.0, None, crisps=False)
    candles(s, ("light", "dusk"))
    a = S("again")
    b = s.actor("broemmel", grey(), (0.86, 0, -0.66), 20, lids=0.35, brows=(0.5, -0.9), smile=-0.3, head=(0, 6, 0))
    q = crowd(s, smile=0.0, brows=(0.2, -0.3))
    r, m = q["ruth"], q["mia"]
    # Two who talk, the others stand back.
    r.first = np.array([1.14, 0, 0.60])
    r.first_yaw = 196
    for n, p in dict(mia=(1.50, 0, 0.50), tom=(1.86, 0, 1.06), emil=(2.34, 0, 1.06), fahrer=(3.00, 0, 1.12)).items():
        q[n].first = np.array(p)
    for v in q.values():
        v.score(-1e8, 0, see=b)
    b.score(-1e8, 0, see=r)
    for p in (his_hands, his_chest, his_cheeks):
        warm(s, b, -1e9, 1, p)
    b.score(S("b41", -0.1), 0.01, see=(1.1, 0.5, 0.3)).score(M("b41", 0.40), 0.5, see=r, lids=0.15, head=(0, 0, 0))
    b.score(-1e8, 0, left=(0.07, 0.82, 0.26), right=(-0.07, 0.80, 0.26), left_way=(-1, 0.2, 0.3), right_way=(1, 0.2, 0.3), left_palm=(0, 0.3, 1), right_palm=(0, 0.3, 1), left_fist=0.5, right_fist=0.5)
    r.score(-1e8, 0, smile=-0.1, lids=0.35, brows=(0.1, 0.1))
    akimbo(r, S("r20", 0.2))
    r.score(M("r20", 0.34), 0.25, head=(0, 7, 0)).score(M("r20", 0.50), 0.3, head=(0, 0, 0))
    r.score(M("r20", 0.60), 0.3, right=(-0.12, 1.08, 0.36), right_way=(0, 0.9, 0.5), right_palm=(0, 0, 1), right_fist=0.9, right_point=1, brows=(0.0, 0.5))
    r.score(E("r20", 0.3), 0.5, right=(-0.25, 0.80, 0.05), right_way=(1, -0.3, 0.4), right_palm=(0, 1, -0.5), right_point=0, brows=(0.1, 0.0))
    b.score(S("b42", -0.1), 0.25, head=(0, 11, 0)).score(E("b42", 0.1), 0.3, head=(0, 0, 0))
    r.score(S("r21", 0.1), 0.4, smile=0.25, lids=0.42).score(M("r21", 0.42), 0.3, left=(0.20, 1.02, 0.36), left_way=(0.3, 0.2, 1), left_palm=(0, 0.2, 1), left_fist=0.8, left_point=1)
    r.score(E("r21", 0.3), 0.4, left=(0.25, 0.80, 0.05), left_way=(-1, -0.3, 0.4), left_palm=(0, 1, -0.5), left_point=0)
    b.score(S("b43", -0.2), 0.3, brows=(0.9, -0.2), head=(0, 0, 8), lids=0.05)
    r.score(S("r22", -0.1), 0.3, head=(0, 0, -7), brows=(0.6, 0.0)).score(S("r22", 0.2), 0.4, see=m)
    m.score(S("r22", -0.5), 0.3, smile=1.0, brows=(0.8, 0), lids=0.0).score(S("r22", 0.3), 0.15, head=(0, 12, 0)).score(S("r22", 0.5), 0.2, head=(0, 0, 0)).score(S("r22", 0.72), 0.15, head=(0, 12, 0)).score(S("r22", 0.9), 0.2, head=(0, 0, 0))
    # Out, and in again.
    swing = Track(84.0)
    b.score(a - 0.1, 0.4, see=None, head=(0, 0, 0), left=None, right=None, lids=0.2, brows=(0.6, -0.2), left_fist=0.3, right_fist=0.3, left_way=(0, -1, 0.1), right_way=(0, -1, 0.1), left_palm=(1, 0, 0), right_palm=(-1, 0, 0))
    b.walk(a, a + 1.25, [(0.78, -1.2), (0.76, -2.15)], step=0.34)
    swing.to(a + 1.15, 0.0, 0.45)
    dark = a + 2.0
    s.sound(a + 1.58, "door", 0.8).sound(dark, "switch", 0.8).sound(dark + 0.35, "giggle", 0.6)
    b.put(a + 1.9, (0.74, 0, -2.10), 0)
    for i in range(3):
        s.sound(a + 2.65 + 0.22 * i, "knock", 0.9)
    swing.to(a + 3.35, 84.0, 0.7)
    s.sound(a + 3.35, "creak", 0.7)
    b.walk(a + 3.55, a + 4.15, (0.74, -1.44), step=0.34, yaw=6)
    u = S("all1")
    s.sound(u - 0.05, "switch", 1.0).sound(u, "horns", 1.0).sound(u + 0.05, "cheer", 1.0)
    for i, (n, v) in enumerate(q.items()):
        v.put(a, CROWD[n], math.degrees(math.atan2(0.74 - CROWD[n][0], -1.5 - CROWD[n][2])))
        v.score(a, 0, see=(0.74, 1.35, -1.5), left=None, right=None, left_elbow=(0.6, -0.5, -0.5), right_elbow=(-0.6, -0.5, -0.5), left_point=0, right_point=0, head=(0, 0, 0), smile=0.6, brows=(0.4, 0))
        cheer(v, u - 0.04 + 0.025 * i, 1.7 + 0.1 * (i % 4), i)
    q["fahrer"].also.append(hop(u + 0.3, 0.05, 0.4, 1))
    b.score(u, 0.1, lids=0.0, brows=(1.0, -0.6), open=0.45, lean=-6, left=(0.28, 0.98, 0.20), right=(-0.28, 0.98, 0.20), left_way=(0.4, 1, 0.1), right_way=(-0.4, 1, 0.1), left_palm=(0, 0, -1), right_palm=(0, 0, -1), left_fist=0.0, right_fist=0.0)
    b.score(u + 0.1, 0.1, see=(1.3, 1.2, 0.4))
    c = S("color")
    b.score(c + 0.1, 0.5, open=0.10, lean=0, lids=0.12, brows=(0.8, -1.0), left=(0.16, 0.92, 0.20), right=(-0.16, 0.92, 0.20))
    b.score(c + 0.35, 0.4, see=(0.95, 0.15, -0.9), head=(0, 8, 0)).score(c + 1.25, 0.6, see=(1.2, 1.25, 0.2), head=(0, 0, 0), smile=0.55, open=0.0)
    g = S("m6")
    m.walk(c + 1.3, g + 0.45, (0.86, -0.98), step=0.22, yaw=200)
    m.score(g - 0.2, 0.3, see=b, left=(0.20, 0.72, 0.20), right=(-0.20, 0.72, 0.20), left_way=(0.1, 0.8, 0.6), right_way=(-0.1, 0.8, 0.6), smile=1.0)
    m.score(E("m6", -0.25), 0.3, left=(0.13, 0.66, 0.26), right=(-0.13, 0.66, 0.26), left_way=(-0.4, 0.2, 1), right_way=(0.4, 0.2, 1))
    b.score(g - 0.1, 0.4, see=m, lean=10, smile=0.6).score(M("m6", 0.35), 0.4, right=("world", 0.70, 0.93, -0.93), right_way=(0.55, -0.1, 0.8), right_palm=(-0.8, 0.2, 0.6), right_fist=0.1,
            left=("world", 1.05, 0.74, -0.96), left_way=(-0.5, -0.4, 0.6), left_palm=(0.9, 0.2, 0.3), left_fist=0.15, lids=0.4)

    def rise(pic, t, place):
        # From his slippers to the last three hairs.
        k = ease((t - c - 0.15) / 1.5)
        if k > 0:
            pic.color((0, 1, 0), -0.12 + 2.0 * k, 0.10, 1.0, group=1, plane=True)
    s.things.append(rise)

    def more(pic, t, place):
        door_r(pic, swing.at(t))
        if place == "dusk" and swing.at(t) > 2:
            hall_light(pic, smooth(swing.at(t), 0, 60))
        if place == "light":
            cake(pic, (TABLE[0] + 0.05, 0.725, TABLE[1]), 8, False)
            if t > u:
                props.confetti(pic, t - u - 0.02, (1.1, 1.5, -0.5), 90, 5, 1.2)
                props.confetti(pic, t - u - 0.10, (2.2, 1.5, 0.3), 70, 8, 1.3)
    s.things.append(more)
    his = lambda z=50, **o: Camera((1.24, 1.36, 0.66), (0.85, 1.29, -0.66), z, focus=(0.88, 1.32, -0.62), lens=0.008, **o)
    hers = lambda z=46, **o: Camera((0.74, 1.30, -0.86), (1.26, 1.06, 0.60), z, focus=(1.14, 1.25, 0.62), lens=0.008, **o)
    talk = ("broemmel", "ruth", "mia", "tom", "emil", "fahrer")
    s.shot(s.start, his(50), "light", only=("broemmel",))
    s.shot(S("r20", -0.1), hers(46), "light", only=talk, without=("broemmel",))
    s.shot(S("b42", -0.15), his(58), "light", only=("broemmel",))
    s.shot(S("r21", -0.1), hers(50), "light", only=talk, without=("broemmel",))
    s.shot(S("b43", -0.15), his(54), "light", only=("broemmel",))
    s.shot(S("r22", -0.1), hers(36), "light", only=talk, without=("broemmel",))
    wide = lambda: Camera((1.42, 1.42, 1.44), (0.72, 1.06, -1.6), 29, focus=(0.74, 1.1, -1.5), lens=0.004)
    s.shot(a - 0.05, wide(), "light", only=("broemmel",))
    s.shot(dark, wide(), "dusk", only=("broemmel",))
    s.shot(u - 0.04, Camera((0.70, 1.48, -1.56), (1.66, 1.02, 0.62), 20, focus=(1.3, 1.1, 0.3), lens=0.002), "light", without=("broemmel",))
    s.shot(c - 0.05, Camera((1.06, 0.92, 1.02), (0.74, 0.83, -1.44), 30, focus=(0.74, 1.1, -1.44), lens=0.004).to(c, 2.2, eye=(1.00, 1.00, 0.62)), "light", only=("broemmel",))
    s.shot(g - 0.15, Camera((1.86, 1.12, 0.10), (0.80, 0.96, -1.24), 42, focus=(0.82, 1.1, -1.25), lens=0.006), "light", only=("broemmel", "mia"))
    return s


# --------------------------------------------------------------- 12. party
RING = ((1.72, 0.40), (1.12, 0.74))         # middle and size of the way they dance


def ring_way(l):
    """A point of the way after `l` meters, and where it goes."""
    (x, z), (a, b) = RING
    k = l / 5.90 * math.tau
    # Equal steps for equal lengths, nearly.
    k += 0.10 * math.sin(2 * k)
    return np.array([x + a * math.cos(k), 0, z + b * math.sin(k)])


def train_hands(front, behind):
    """In a train of dancers: how far somebody leans, and where on the
    shoulders of the one in front the hands lie."""
    f, b = front.body, behind.body
    top = f.hip + f.waist + f.chest + 0.02
    high = min(top, b.hip + b.waist + b.chest + 0.05)
    # A child only gets to the back.
    spot = np.array([min(f.shoulders, 0.19) * 0.9, high, -0.07]) if high > top - 0.1 else np.array([0.10, high, -0.155])
    return clamp((b.hip + b.waist + b.chest - high) * 42, 0, 26), spot


def train_gap(front, behind):
    """The distance at which these hands still reach."""
    lean, spot = train_hands(front, behind)
    for gap in np.arange(0.52, 0.30, -0.01):
        hands = [tuple(spot * (k, 1, 1) + (0, 0, gap + 0.07)) for k in (1, -1)]
        behind.build(Picture(), Pose(left=hands[0], right=hands[1], lean=lean))
        if all(np.linalg.norm(a[3] - h) < 0.01 for a, h in zip(behind.arms, hands)):
            break
    return gap


def party_():
    s = Scene("party")
    s.sets["floor"] = lambda pic: party_room(pic, 1.0, 84, table=False, benches=False)
    s.sets["open"] = lambda pic: party_room(pic, 1.0, 84, table=False, benches=False, stand=False, walls=("left", "right", "front"))
    s.sets["seat"] = lambda pic: party_room(pic, 1.0, 84, table=False, benches=False)
    s.sets["full"] = lambda pic: party_room(pic, 1.0, 84, crisps=False, flowers=False)
    s.sets["table"] = lambda pic: party_room(pic, 1.0, 84, stand=False, walls=("left", "right", "front"), crisps=False, flowers=False)
    s.sets["dim"] = lambda pic: (party_room(pic, 0.06, 84, stand=False, walls=("left", "right", "front"), crisps=False, flowers=False), pic.lamp((1.75, 1.42, -1.15), (1.7, 1.15, 0.85), 0.25))
    candles(s, ("floor", "open", "seat"))
    candles(s, ("table", "full"), x=0.48)
    candles(s, ("dim",), k=1.3, x=0.48)
    d, e = S("dance"), E("dance")
    dance = ("floor", "open")
    # The train: 120 beats a minute, a step on every beat.
    speed, lead = 0.60, 1.9
    start = d - 1.0
    train, back = [], 0.0
    line = [("broemmel", Broemmel), ("mia", Mia), ("emil", Emil), ("tom", Tom), ("paula", NEIGHBOURS["paula"]), ("fahrer", young), ("amara", NEIGHBOURS["amara"])]
    for i, (n, make) in enumerate(line):
        # As close to the one in front as the arms are long.
        who = make()
        back += train_gap(train[-1].puppet, who) if train else 0.0
        l0 = lead - back
        at = ring_way(l0)
        on = ring_way(l0 + 0.05) - at
        v = s.actor(n, who, at, math.degrees(math.atan2(on[0], on[2])), smile=0.9, lids=0.15, brows=(0.4, 0))
        v.place = dance
        if n == "fahrer":
            v.score(-1e9, 0, hood=0.0)
        length = speed * (e + 1.0 - start)
        n_ = 44
        v.walk(start, e + 1.0, [tuple(ring_way(l0 + length * (k + 1) / n_)[[0, 2]]) for k in range(n_)], step=0.30, lift=0.075)
        v.also.append(sway(0.8, 2.0, 0.4 * i))
        train.append(v)
    b = train[0]
    b.score(-1e8, 0, see=None, right=(-0.24, 1.38, 0.20), right_way=(-0.1, 1, 0.1), right_palm=(0, 0, -1), right_fist=0.9)
    b.score(-1e8, 0, left=lambda t: np.array([0.27, 0.87 + 0.09 * math.sin(math.tau * t), 0.14 + 0.13 * math.cos(math.tau * t)]), left_way=(0, -0.1, 1), left_palm=(1, 0, 0), left_fist=0.9)
    b.hold(lambda pic, a, t: (props.red_cap(pic, a.puppet), props.paddle(pic, a.puppet, a.palm("right"))))
    for f, v in zip(train, train[1:]):
        lean, spot = train_hands(f.puppet, v.puppet)

        def shoulder(side, f=f, spot=spot):
            def g(t):
                at, yaw = f.stand(t)[:2]
                return at + turn(yaw) @ (spot * (side, 1, 1))
            return g
        v.score(-1e8, 0, see=f, left=("world", shoulder(1), 0, 0), right=("world", shoulder(-1), 0, 0), left_way=(0, -0.1, 1), right_way=(0, -0.1, 1), left_palm=(0, 1, 0), right_palm=(0, 1, 0), left_fist=0.25, right_fist=0.25, lean=lean)
    # Who does not dance claps.
    for n, at, yaw in (("ruth", (3.40, 0, 1.00), -105), ("mr_yildiz", (0.52, 0, 1.38), 128), ("mrs_yildiz", (0.36, 0, 0.96), 105), ("tran", (3.10, 0, 1.40), -125)):
        v = s.actor(n + "_", Ruth() if n == "ruth" else NEIGHBOURS[n](), at, yaw, smile=0.9, lids=0.2, see=b)
        v.place = dance
        h = v.puppet.body.hip + v.puppet.body.waist + 0.10
        v.score(-1e8, 0, left=lambda t, h=h: np.array([0.035 + 0.09 * abs(math.sin(math.pi * t * 2)), h, 0.29]), right=lambda t, h=h: np.array([-0.035 - 0.09 * abs(math.sin(math.pi * t * 2)), h, 0.29]),
                left_way=(-0.1, 0.7, 0.7), right_way=(0.1, 0.7, 0.7), left_palm=(1, 0, 0), right_palm=(-1, 0, 0), left_fist=0.0, right_fist=0.0)
        v.also.append(sway(0.4, 2.0))
    for i in range(15):
        s.sound(d + 0.5 * i, "clap", 0.5 + 0.2 * (i % 2))
    s.sound(d + 0.1, "whistle", 1.0).sound(d + 4.7, "whistle", 0.7)
    cat = s.cat((1.66, 0.80, -1.08), 20, lids=0.35)
    cat.place = ("floor", "seat")
    c2 = d + 4.75
    for i in range(5):
        cat.score(c2 - 0.3 + 0.5 * i, 0.3, head=(-26 + 13 * i, 2, 0), gaze=(-18 + 9 * i, 0))
    dog = Dachshund()
    # Two who have to talk.
    t7 = S("m7", -0.25)
    m2 = s.actor("mia", Mia(), (2.20, 0.795, -1.02), -38, lids=0.1, smile=0.8, brows=(0.4, 0.2), hip=0.105, left=(0.22, 0.56, 0.18), right=(-0.22, 0.56, 0.18), left_way=(0.1, 0.9, 0.5), right_way=(-0.1, 0.9, 0.5),
                 left_palm=(0, 0.3, -1), right_palm=(0, 0.3, -1), left_fist=0.55, right_fist=0.55, left_foot=(0.09, -0.115, 0.185, 10), right_foot=(-0.09, -0.115, 0.185, -10))
    b2 = s.actor("broemmel", Broemmel(), (1.52, 0, -0.62), 62, lids=0.25, smile=0.35, brows=(0.2, 0.2))
    b2.score(-1e8, 0, see=m2)
    m2.score(-1e8, 0, see=b2)
    b2.hold(lambda pic, a, t: props.red_cap(pic, a.puppet))
    b2.place, m2.place = ("seat",), ("seat",)
    m2.score(S("b44", -0.1), 0.4, left=(0.12, 0.30, 0.20), right=(-0.12, 0.30, 0.20), left_way=(-0.2, -0.6, 1), right_way=(0.2, -0.6, 1), left_palm=(0, 1, 0), right_palm=(0, 1, 0), smile=0.3)
    b2.score(M("b44", 0.42), 0.4, see=(1.9, 0.5, -0.5), lids=0.45, brows=(0.6, -0.8), head=(0, 4, 5), smile=0.0).score(E("b44", 0.25), 0.4, see=m2, smile=0.5, head=(0, 0, 0))
    m2.score(E("b44", 0.2), 0.25, smile=1.0, brows=(1.0, 0), lids=0.0, open=0.35)
    # At the table, all on one side, as in a painting.
    z = 0.62
    y = 0.50
    b3 = s.actor("broemmel", Broemmel(), (2.14, 0, z), 180, lids=0.28, smile=0.4, brows=(0.2, 0.0), left=(0.20, 0.80, 0.32), right=(-0.20, 0.80, 0.32), left_way=(-0.5, 0, 1), right_way=(0.5, 0, 1), left_palm=(0, 1, 0), right_palm=(0, 1, 0))
    t3 = s.actor("tom", Tom(), (1.44, 0, z), 172, lids=0.28, smile=0.5, left=(0.20, 0.82, 0.34), right=(-0.20, 0.82, 0.34), left_way=(-0.5, 0, 1), right_way=(0.5, 0, 1), left_palm=(0, 1, 0), right_palm=(0, 1, 0))
    e3 = s.actor("emil", Emil(), (2.80, 0, z), 188, lids=0.25, smile=0.5, left=(0.18, 0.80, 0.32), right=(-0.18, 0.80, 0.32), left_way=(-0.5, 0, 1), right_way=(0.5, 0, 1), left_palm=(0, 1, 0), right_palm=(0, 1, 0))
    r3 = s.actor("ruth", Ruth(), (2.90, 0, -0.46), 325, lids=0.35, smile=0.3, left=(0.14, 0.80, 0.26), right=(-0.14, 0.80, 0.26), left_way=(-0.7, 0, 1), right_way=(0.7, 0, 1), left_palm=(0, 1, 0), right_palm=(0, 1, 0))
    m3 = s.actor("mia", Mia(), (1.79, 0.47, 0.64), 172, lids=0.12, smile=0.8, brows=(0.4, 0))
    f3 = s.actor("fahrer", young(), (1.02, 0, 0.42), 128, lids=0.2, smile=0.5, hood=0.0, left=(0.10, 1.00, 0.26), right=(-0.10, 1.00, 0.26), left_way=(-0.6, 0.3, 0.6), right_way=(0.6, 0.3, 0.6), left_palm=(0, -1, 0.2), right_palm=(0, -1, 0.2))
    p3 = s.actor("paula", NEIGHBOURS["paula"](), (1.30, 0, 1.22), 160, smile=0.7, lids=0.2)
    a3 = s.actor("amara", NEIGHBOURS["amara"](), (3.16, 0, 1.16), 205, smile=0.7, lids=0.2)
    for v in (b3, t3, e3):
        v.sit(-1e9, y, 0.30, 0.10)
    for v in (b3, t3, e3, r3, m3, f3, p3, a3):
        v.place = ("table", "dim", "full")
        v.score(-1e8, 0, see=b3 if v is not b3 else (2.1, 1.0, -0.6))
    b3.hold(lambda pic, a, t: props.red_cap(pic, a.puppet))
    b3.score(S("b45", -0.2), 0.3, see=t3, lean=4, head=(0, 0, 4), brows=(0.7, -0.5), lids=0.1)
    t3.score(S("t5", -0.2), 0.3, head=(0, 0, -5), brows=(0.5, 0.0)).score(S("t5", 0.5), 0.4, smile=0.9, lids=0.5, right=(-0.24, 1.02, 0.30), right_way=(-0.4, 0.5, 0.9), right_palm=(0, -1, 0)).score(E("t5", 0.1), 0.4, right=(-0.20, 0.82, 0.34), right_way=(0.5, 0, 1), right_palm=(0, 1, 0))
    b3.score(E("t5", 0.15), 0.4, smile=0.6, lids=0.3, brows=(0.3, 0), see=(2.1, 0.9, -0.2))
    k = S("b46")
    b3.score(k - 0.1, 0.3, see=t3, lean=8, right=(-0.17, 0.94, 0.40), right_way=(0.1, 0.9, 0.5), right_palm=(0, 0, 1), right_fist=0.85, right_point=1, brows=(0.8, 0.2), lids=0.12, smile=0.2)
    b3.score(M("b46", 0.40), 0.5, see=e3).score(M("b46", 0.80), 0.5, see=t3)
    t3.score(k + 0.3, 0.4, smile=0.0, lids=0.45, brows=(0.1, 0.5))
    e3.score(k + 0.4, 0.4, smile=0.0, lids=0.35, brows=(0.5, 0.2), head=(0, 0, 6))
    r3.score(S("r23", -0.1), 0.15, lean=9, brows=(0.0, 1.0), lids=0.12, smile=-0.4)
    b3.score(S("r23", 0.1), 0.15, see=r3, lids=0.0, brows=(1.0, -0.8), lean=-4, smile=-0.3)
    b3.score(S("b47", 0.0), 0.35, see=(2.1, 1.25, -0.9), lids=0.3, brows=(0.9, -0.1), smile=0.3, lean=0, right=(-0.20, 0.80, 0.32), right_way=(0.5, 0, 1), right_palm=(0, 1, 0), right_fist=0.25, right_point=0)
    r3.score(E("b47"), 0.5, lean=0, brows=(0.3, 0.1), smile=0.4, lids=0.4)
    q = S("te")
    t3.score(q - 0.05, 0.13, see=e3, right=(-0.30, 1.03, 0.44), right_way=(-1, 0.12, 0.05), right_palm=(0, 1, 0), right_fist=0.85, right_point=1, smile=0.9, lids=0.15, brows=(0.6, 0))
    e3.score(q - 0.05, 0.13, see=t3, left=(0.30, 1.01, 0.44), left_way=(1, 0.12, 0.05), left_palm=(0, 1, 0), left_fist=0.85, left_point=1, smile=0.9, lids=0.15, brows=(0.6, 0))
    # The cake.
    n8 = S("m8", -0.3)
    for v in (t3, e3):
        v.score(n8, 0, see=b3, left=(0.20, 0.82, 0.30), right=(-0.20, 0.82, 0.30), left_way=(-0.5, 0, 1), right_way=(0.5, 0, 1), left_palm=(0, 1, 0), right_palm=(0, 1, 0), left_fist=0.25, right_fist=0.25, left_point=0, right_point=0, smile=0.6, lids=0.25, head=(0, 0, 0))
    m3.score(n8, 0, see=b3, left=(0.045, 0.56, 0.17), right=(-0.045, 0.56, 0.17), left_way=(-0.3, 0.9, 0.3), right_way=(0.3, 0.9, 0.3), left_palm=(-1, 0, 0), right_palm=(1, 0, 0), left_fist=0.5, right_fist=0.5)
    m3.also.append(hop(S("m8", 0.1), 0.04, 0.3, 3))
    top = np.array([TABLE[0], 0.725, TABLE[1]])
    b3.score(n8, 0, see=m3, lids=0.25, smile=0.4, brows=(0.3, -0.2), lean=2, head=(0, 0, 0))
    bl = S("blow")
    b3.score(bl - 0.2, 0.5, see=tuple(top + (0, 0.2, 0)), lids=1.0, smile=0.2).score(bl + 0.55, 0.45, lean=-7, lids=0.3, brows=(0.8, 0), open=0.35, wide=0.1, head=(0, -6, 0))
    b3.score(bl + 1.15, 0.2, lean=20, open=0.22, wide=0.0, brows=(0.1, 0.5), head=(0, 4, 0), lids=0.35).score(bl + 2.05, 0.5, lean=2, open=0.0, wide=0.5, smile=0.5, head=(0, 0, 0), brows=(0.3, -0.2))
    s.sound(bl + 0.6, "inhale", 0.7).sound(bl + 1.2, "blow", 1.0)
    out = [bl + 1.3 + 0.08 * i for i in range(8)]
    for v in (m3, t3, e3, p3, a3, f3):
        if v is not m3:
            cheer(v, out[-1] + 0.15, 0.7, 3)
    s.sound(out[-1] + 0.15, "cheer", 0.5)
    n9 = S("m9", -0.2)
    m3.put(n9, (1.71, 0.47, 0.60), 166).score(n9, 0, see=b3, left=None, right=(-0.16, 0.56, 0.20), right_way=(-0.5, 0, 1), smile=0.3, brows=(0.7, 0), lean=6, head=(0, 0, 6))
    b3.score(n9, 0, see=(2.3, 1.15, -0.6), lids=0.25, head=(0, -3, 0), smile=0.4)
    b3.score(S("b48", -0.35), 0.5, see=(1.72, 1.20, 0.22), lids=0.3, smile=0.7, brows=(0.6, -0.5))

    def more(pic, t, place):
        if place in dance:
            l = lead - back - 0.67 + speed * (t - start)
            p, h = ring_way(l), ring_way(l + 0.05)
            dog.build(pic, tuple(p + (0, 0.02 * abs(math.sin(math.tau * t * 2)), 0)), math.degrees(math.atan2(h[0] - p[0], h[2] - p[2])), (6 * math.sin(6 * t), 0, 0), 0.25 + 0.25 * math.sin(math.tau * t * 2))
            props.party_hat(pic, Place((1.69, 1.325, -1.03), turn(20, 6, -6)) if place == "floor" else Place((0, -5, 0)))
        if place in ("table", "dim", "full"):
            lit = sum(t < k for k in out) if place == "dim" else 0
            cake(pic, tuple(top), 8, lit, t, 3.4)
            for i, k in enumerate(out):
                if place == "dim" and t > k:
                    w = math.tau * i / 8
                    props.smoke(pic, top + (0.076 * math.sin(w), 0.215, 0.076 * math.cos(w)), t - k, i)
            for x, zz in ((1.72, 0.30), (2.55, 0.26), (2.92, 0.02)):
                pl = pic.thing(Place((x, 0.722, zz)))
                pl.cone(0.055, 0.085, 0.014, "china", (0, 0.007, 0), round=0.004)
                pl = pic.thing(Place((x, 0.736, zz)))
                pl.cone(0.050, 0.040, 0.045, "dough", (0, 0.024, 0), round=0.010)
                pl.half("dough", (0.0, 0, 0.012), up=(0.4, 0, 1), k=0.004)
    s.things.append(more)
    s.shot(d, Camera((0.66, 1.00, -1.22), (0.98, 1.04, 0.6), 24, focus=(0.9, 1.1, 0.5), lens=0.004), "floor")
    s.shot(d + 2.45, Camera((1.98, 2.10, -3.3), (1.98, 0.80, 0.35), 32, lens=0.003).to(d + 2.45, 2.4, eye=(1.9, 1.9, -3.0)), "open")
    s.shot(c2, Camera((2.46, 1.27, -0.84), (1.45, 1.10, -0.80), 27, focus=(1.66, 1.2, -1.05), lens=0.004), "floor")
    two = lambda zo=30: Camera((1.30, 1.22, 1.05), (1.86, 1.02, -0.9), zo, focus=(1.9, 1.25, -0.9), lens=0.005)
    s.shot(t7, two(), "seat", without=("cat",))
    s.shot(S("b44", -0.15), Camera((2.44, 1.28, -0.44), (1.56, 1.27, -0.63), 32, focus=(1.56, 1.3, -0.6), lens=0.006), "seat", without=("cat",))
    s.shot(E("b44", 0.05), two(36), "seat", without=("cat",))
    group = lambda zo=33: Camera((2.15, 1.36, -2.3), (2.12, 1.06, 0.5), zo, focus=(2.15, 1.2, 0.6), lens=0.004)
    s.shot(S("b45", -0.25), group(33), "table")
    s.shot(S("t5", -0.15), Camera((1.78, 1.26, -0.62), (1.48, 1.22, 0.60), 46, focus=(1.46, 1.25, 0.6), lens=0.007), "full", without=("mia", "broemmel", "paula"))
    s.shot(k - 0.15, group(40), "table")
    s.shot(S("r23", -0.08), Camera((2.34, 1.24, 0.30), (2.90, 1.14, -0.46), 40, focus=(2.9, 1.2, -0.46), lens=0.006), "full", without=("broemmel", "emil"))
    s.shot(S("b47", -0.15), Camera((2.14, 1.28, -0.95), (2.15, 1.26, 0.6), 52, focus=(2.15, 1.3, 0.55), lens=0.007), "full")
    s.shot(q - 0.08, group(36), "table")
    s.shot(n8, Camera((2.12, 1.24, -1.55), (2.10, 1.10, 0.5), 36, focus=(2.1, 1.2, 0.55), lens=0.006).to(n8, 4.2, eye=(2.12, 1.20, -1.30), zoom=40), "dim")
    s.shot(n9, Camera((1.96, 1.24, -0.84), (1.985, 1.20, 0.62), 45, focus=(2.05, 1.25, 0.6), lens=0.008).to(n9, 4.0, zoom=52), "dim", only=("mia", "broemmel", "ruth"))
    return s


# ---------------------------------------------------------- 13. his window
def all_lit(pic, t, k=1.0):
    """Number eight with all its lights, and in color."""
    on = {n: 1.0 for n in WINDOWS}
    on["broemmel"] = k
    facade(pic, on, 1.0)
    night(pic, 1.0)
    wx, wy, _ = WINDOWS["ruth"]
    candlestick(pic, (wx - 0.28, wy - SILL, -0.17), 9, t=t)
    wx, wy, _ = WINDOWS["mia"]
    rainbow_lamp(pic, Place((wx + 0.10, wy - SILL, -0.15), turn(8)), 1.0, 1.15)
    wx, wy, _ = WINDOWS["broemmel"]
    props.his_lamp(pic, Place((wx + 0.34, wy - SILL + 0.01, -0.17)), k, 1.5)


def blind(pic, wx, wy, up):
    """His blinds from outside; `up` = 1: gone."""
    n = 18
    t = pic.thing()
    for i in range(n):
        y = wy + W_H / 2 - 0.05 - i * W_H / n * (1 - up) - 0.012 * i * up * 0.3
        t.box((W_W - 0.12, 0.0035, 0.056), "slat", (wx, y, -0.24), rot=turn(0, 66 - 50 * up))


def eighth_():
    s = Scene("eighth")
    photos = photographs(True)
    s.sets["desk"] = lambda pic: (room_b(pic, photos, time=(23, 10, 5), blinds=66, monitor=False), cosy(pic), pic.lamp((-3.2, 2.2, -1.1), (1.5, 1.1, 0.7), 0.15),
                                  pic.lamp((-1.1, 2.2, 1.0), (1.8, 1.25, 0.75), 0.15), pic.look.update(ambient=(0.06, 0.05, 0.04)))

    def skirting_(pic):
        box(pic, (-1, 0, -0.1), (1, 1.2, 0), "paper_b")
        box(pic, (-1, 0, 0), (1, 0.10, 0.02), "skirting", round=0.004)
        box(pic, (-1, -0.05, 0), (1, 0, 1.4), "boards_b")
        props.socket(pic, Place((0, 0.30, 0.0)))
        cosy(pic)
        pic.lamp((0.5, 1.5, 0.9), (4.2, 3.0, 1.8), 0.10)
        pic.look.update(ambient=(0.07, 0.06, 0.055))
    s.sets["socket"] = skirting_
    s.sets["house"] = lambda pic: None
    x, z = SEAT
    b = s.actor("broemmel", Broemmel(), (x, 0, z), 0, lean=10, brows=(0.3, 0.0), smile=0.45, lids=0.3, see=(-2.45, 0.95, 0.15), **TYPE)
    b.place = ("desk",)
    b.sit(-1e9, **SIT)
    b.hold(lambda pic, a, t: props.red_cap(pic, a.puppet))
    cat = s.cat(tuple(SCREEN_AT.at(0, 0.425, 0.0)), 50, lids=0.6, head=(0, 8, 0))
    cat.place = ("desk",)
    words = ("Habe die Verschwörung aufgedeckt. Sie ist echt. Sie haben Kuchen.", "Ich bin jetzt Mitglied.")
    s0, e0, s1, e1 = S("b49"), E("b49"), S("b50"), S("b50") + 0.66 * (E("b50") - S("b50"))
    one = typing(s, b, words[0], s0 + 0.1, e0 - 0.1, 11, 0.8)
    two = typing(s, b, words[1], s1 + 0.05, e1, 12, 0.8)
    b.strokes.append((snap(e1 + 0.35), ("right", 0.17, 0.0)))
    b.strokes.sort()
    s.sound(snap(e1 + 0.35), "enter", 1.2)
    b.score(s0 + 0.2, 0.3, see=(-2.1, 0.78, 0.0)).score(s1 - 0.2, 0.3, see=(-2.5, 1.02, 0.1)).score(s1 + 0.1, 0.3, see=(-2.1, 0.78, 0.0))
    b.score(e1 + 0.4, 0.3, see=(-2.5, 1.02, 0.1), smile=0.7, head=(0, -4, 0), brows=(0.5, 0))
    log = (("Adlerblick", "Wir kommen. Denen zeigen wir es."), ("Wahrheitsritter", "Ich bringe Steine mit."))
    log2 = log + (("Brömmel", words[0] + " " + words[1]),)
    dead = S("plug", 0.85)

    def text(t):
        if t < e1 + 0.35:
            return log, one(t) + (" " + two(t) if t >= s1 else "")
        return log2, ""

    def more(pic, t, place):
        if place == "desk":
            lg, typed = text(t)
            screen(pic, SCREEN_AT, lg, typed + ("█" if int(t * 2.2) % 2 == 0 else " "))
            props.party_hat(pic, Place(tuple(SCREEN_AT.at(0, 0.425, 0.0) + (0.045, 0.52, 0.045)), turn(50, 10, -7)), 0.9)
        elif place == "socket":
            # Out with the one, in with the other.
            u = ease((t - dead + 0.12) / 0.30)
            far = ease((t - dead - 0.15) / 0.45)
            if far < 1:
                p = np.array([0.30 * far, 0.30 - 0.10 * far, 0.006 + 0.06 * u + 0.22 * far])
                fist(pic, p, 0)
                props.plug(pic, Place(p), (0.55, 0.02, 0.50))
            v = ease((t - dead - 0.75) / 0.55)
            w = ease((t - dead - 1.30) / 0.22)
            if t > dead + 0.72:
                p = np.array([0.34 * (1 - v), 0.30 - 0.08 * (1 - v), 0.30 - 0.24 * v - 0.054 * w])
                if t < dead + 1.75:
                    fist(pic, p + (0, 0, 0.30 * ease((t - dead - 1.60) / 0.3)), 1)
                props.plug(pic, Place(p), (0.50, 0.02, 0.62), "cable_o")
            glow = 1 - ease((t - dead) / 0.12)
            if glow > 0:
                pic.lamp((-0.7, 1.0, 0.8), tuple(1.5 * glow * q for q in (0.30, 0.85, 0.45)), 0.25)
        else:
            on = lamp.at(t)
            all_lit(pic, t, on)
            wx, wy, _ = WINDOWS["broemmel"]
            if on < 0.02:
                pic.lamp((wx, wy + 0.3, 0.9), (0.5, 0.55, 0.75), 0.3)
            blind(pic, wx, wy, up.at(t))
            props.car(pic, KERB, 0.0)
            snow_(pic, t, True)

    def fist(pic, p, kind):
        """Two fingers and a thumb that hold a plug."""
        who = Broemmel()
        who.pic, who.pose = pic, Pose()
        who.new = lambda place=None, **o: pic.thing(place, **o)
        h = Place(p + np.array([0.050, 0.052, 0.085]), hand_frame(unit(np.array([-0.62, -0.45, -0.55])), np.array([0.2, 1, 0.3]), -1))
        who.hand(h, -1, 0.5, 0.0)
        q = h.at(0, 0, 0)
        who.arm(-1, q + np.array([0.42, 0.30, 0.42]), q + np.array([0.20, 0.13, 0.22]), q + np.array([0.008, 0.006, 0.010]), "cardigan", cuff="cardigan_rib")
    s.things.append(more)
    s.sound(dead - 0.12, "plug", 1.0).sound(dead, "off", 0.8).sound(dead + 1.42, "plug", 0.9)
    # At the window.
    lamp, up = Track(0.0), Track(0.0)
    n = S("n14")
    up.to(n + 0.55, 1.0, 0.9)
    s.sound(n + 0.55, "blind", 0.9)
    t1 = S("lamp", 0.75)
    lamp.to(t1, 1.0, 0.18)
    s.sound(t1, "switch", 1.1).sound(t1, "tone", 1.2, n=7)
    q = people(s)
    for i, (k, v) in enumerate(q.items()):
        v.score(-1e8, 0, smile=0.6, lids=0.25, see=(0.5, 3.0, 16.0))
        if k not in ("amara", "mr_yildiz"):
            v.also.append(sway(0.25, 0.25, i))
    me = s.actor("me", Broemmel(), inside("broemmel", -0.12, -0.50, 1.62, 1.10), 0, lids=0.3, smile=0.35, brows=(0.3, 0), see=(0.0, 7.6, 6.0))
    me.place = ("house",)
    me.score(t1 - 0.45, 0.35, left=("world", *(np.array([WINDOWS["broemmel"][0] + 0.30, WINDOWS["broemmel"][1] - SILL + 0.22, -0.30]))), left_way=(0.2, 0.1, 1), left_palm=(0.3, 1, 0), left_fist=0.5)
    me.score(t1 + 0.5, 0.5, left=(0.22, 1.00, 0.28), left_way=(-0.4, 0, 1), left_palm=(0, 1, 0), left_fist=0.25, smile=0.7)
    me.score(t1 + 0.1, 0.1, lids=0.7).score(t1 + 0.35, 0.4, lids=0.28)
    k2 = s.cat((WINDOWS["broemmel"][0] - 0.44, WINDOWS["broemmel"][1] - SILL + 0.01, -0.20), 20, lids=0.55)
    k2.place = ("house",)
    h = S("house")
    # He waves, a little.
    me.score(E("n15", 0.4), 0.4, right=(-0.30, 1.28, 0.20), right_way=(-0.1, 1, 0.1), right_palm=(0, 0, -1), right_fist=0.0)
    for i in range(5):
        me.score(E("n15", 0.75 + 0.44 * i), 0.2, right_way=(0.4, 1, 0.1)).score(E("n15", 0.97 + 0.44 * i), 0.2, right_way=(-0.4, 1, 0.1))
    s.shot(s.start, Camera((-1.10, 1.50, 1.44), (-2.34, 1.31, -0.42), 30, focus=(x, 1.2, z + 0.2), lens=0.007).to(s.start + 0.1, 3.5, eye=(-1.22, 1.47, 1.34), zoom=32), "desk")
    p = SCREEN_AT
    s.shot(M("b49", 0.52), Camera(p.at(-0.14, 0.35, 1.02), p.at(0, 0.272, 0.15), 46, lens=0.004).to(M("b49", 0.52), 5, eye=p.at(-0.04, 0.29, 0.86)), "desk", without=("broemmel", "cat"))
    s.shot(e1 + 0.2, Camera((-1.24, 1.38, 1.02), (-2.06, 1.24, -0.38), 50, focus=(x, 1.3, z + 0.2), lens=0.009), "desk")
    s.shot(S("plug"), Camera((-0.36, 0.52, 0.78), (0.035, 0.28, 0.03), 52, focus=(0, 0.30, 0.04), lens=0.006), "socket")
    wx, wy, _ = WINDOWS["broemmel"]
    near = ("ruth", "mia", "tom", "emil", "paula", "mr_yildiz", "mrs_yildiz", "tran", "schulze", "amara")
    c = s.shot(n - 0.1, Camera((wx - 0.5, wy - 0.45, 5.6), (wx, wy - 0.05, 0), 58, focus=(wx, wy, -0.3), lens=0.008), "house")
    c.to(n, t1 - n, eye=(wx - 0.3, wy - 0.25, 3.9))
    c.to(h + 0.15, 7.2, eye=(0.4, 6.4, 29), aim=(0.0, 6.9, 0), zoom=41)
    return s


# --------------------------------------------------------------- 14. cards
def cards_():
    s = Scene("cards")
    s.sets["house"] = lambda pic: None
    s.sets["lantern"] = lambda pic: None
    an, bi, ne, be, cr = (S(k) for k in ("an", "billings", "neighbours", "begin", "credits"))
    q = people(s)
    for i, (k, v) in enumerate(q.items()):
        v.score(-1e8, 0, smile=0.6, lids=0.25, see=(0.5, 3.0, 16.0))
        v.also.append(sway(0.25, 0.25, i))
    me = s.actor("me", Broemmel(), inside("broemmel", -0.12, -0.50, 1.62, 1.10), 0, lids=0.3, smile=0.6, brows=(0.3, 0), see=(0.0, 7.6, 6.0))
    me.place = ("house",)

    def more(pic, t, place):
        if place == "house":
            all_lit(pic, t)
            snowfall(pic, t, ((-19, 0, 0.3), (11, 16, 10)), 1100)
        else:
            porch(pic, 1.0)
            props.light_bulb(pic, (0, 3.40, 0.36), 1.0, 1.35)
            night(pic, 1.0)
            snowfall(pic, t, ((-3, 1.4, 0.4), (3, 5.2, 1.9)), 130, (0.006, 0.013), 0.55)
    s.things.append(more)
    title = lambda: Camera((-4.6, 6.1, 34), (-4.6, 7.1, 0), 46)
    s.shot(s.start, title(), "house", name="title")
    s.shot(bi, Camera((-4.6, 6.1, 34), (-4.6, 7.1, 0), 46, focus=(0, 7, 27.5), lens=0.055), "house", look=dict(exposure=lambda t: mix(1.0, 0.42, smooth(t, bi, bi + 1.2)), sky=(0.012, 0.016, 0.032)), name="soft")
    s.shot(be, Camera((1.5, 2.66, 3.4), (1.05, 3.08, 0.3), 40, focus=(0, 3.3, 0.36), lens=0.010).to(be, 7.0, eye=(1.35, 2.72, 3.1)), "lantern")
    s.shot(cr, title(), "house", look=dict(exposure=0.75), name="end")
    return s
