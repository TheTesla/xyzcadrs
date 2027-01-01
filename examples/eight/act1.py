"""Act one: a man watches the house."""

import maps
import props
from play import *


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
    b.score(fall + 0.02, 0.34, lean=-24, over=0.1, left=(0.32, 0.09, -0.30), right=(-0.32, 0.09, -0.30), left_palm=(0, 1, 0), right_palm=(0, 1, 0))
    down = b.puppet.body.hip
    b.also.append(lambda p, t: setattr(p, "hip", mix(down, 0.13, ((t - fall) / 0.33) ** 2)) if fall <= t < fall + 0.32 else None)
    b.sit(fall + 0.33, 0.13, 0.50, 0.15)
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
