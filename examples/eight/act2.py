"""Act two: a grey man in a colorful room."""

import maps
import props
from play import *


# ------------------------------------------------------ 6. a grey man sneaks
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
            candlestick(pic, at, 0, yaw=180, k=0.9, candles=0)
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
    m.walk(a + 0.02, a + 0.92, (1.18, -0.62), step=0.40, yaw=30, lift=0.10)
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
    to.score(t4, 0, left=("world", 1.19, 0.97, -0.16), left_way=(0.4, -0.5, 1), left_palm=(0.3, 1, 0), left_fist=0.2)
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
    r.put(d, (2.42, 0, 1.06), -62).score(d, 0, see=m, lids=0.35, brows=(0.5, -0.7), smile=-0.2)
    m.score(E("m5", 0.5), 0.6, see=(1.95, 0.55, 0.0), lids=0.4, head=(0, 6, 0))
    b.score(E("m5", 0.4), 0.8, see=(2.05, 1.1, 1.54), lids=0.25)
    # Her hands, and his.
    g = S("reach")
    foot = (WINDOW_R[0], WINDOW_R[1] - 0.625, 1.54)
    r.score(g - 0.3, 0.6, see=(2.05, 1.1, 1.54), lids=0.5)
    r.score(g + 0.3, 0.9, right=("world", 2.19, 0.985, 1.42), right_way=(-0.75, 0.15, 0.5), right_palm=(0.2, 1, -0.5), right_fist=0.35, lean=10)
    b.score(S("b30", -0.75), 0.55, right=("world", 2.05, 1.04, 1.36), right_way=(0.9, 0.0, 0.35), right_palm=(0, 1, -0.2), right_fist=0.25, lean=16, lids=0.1, brows=(0.6, -0.3), smile=-0.1)
    r.score(S("b30", 0.3), 0.4, see=b, lids=0.15, brows=(0.7, -0.4))
    # Where he touches the brass, he gets his color back.
    warm(s, b, S("b30", -0.15), 0.9, lambda p: his_hands(p, (1,)))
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
    s.shot(S("b32", -0.45), Camera((2.36, 1.32, 0.30), (1.54, 1.27, 1.06), 52, focus=(1.46, 1.3, 1.05), lens=0.008), "candle", look=dict(exposure=0.8))
    return s
