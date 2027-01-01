"""The photographs on Mr Broemmel's board. He took them himself, through the
spyhole, the letterbox and the blinds, and they prove nothing."""

from play import *


def photos_():
    s = Scene("party")
    a = s.start

    def yard(pic):
        """In front of the house by day."""
        entrance(pic, 0.0)
        w = pic.thing(Place((0, 3.0, -0.15)))
        w.box((9, 6.0, 0.30), "bricks")
        w.box((1.16, 2.50, 1.0), "stone", (0, 1.67 - 3.0, 0), op=CUT)
        box(pic, (-5, -0.2, -0.3), (5, 0, 9), "snow")
        pic.lamp((3.0, 5.0, 7.0), (90, 88, 84), 1.2)
        pic.lamp((-4.0, 4.0, 5.0), (30, 32, 36), 1.5)
        pic.look.update(ambient=(0.30, 0.31, 0.34), haze=0.0, tone=1.0, exposure=0.9)

    def height(pic):
        """A wall with a scale, as at the police."""
        box(pic, (-1.5, 0, -0.1), (1.5, 2.2, 0), "ceiling")
        box(pic, (-1.5, -0.1, -0.1), (1.5, 0, 2.5), "boards_b")
        t = pic.thing()
        for i in range(1, 14):
            t.box((1.6 if i % 5 else 2.4, 0.010, 0.006), "black", (0, 0.1 * i, 0.002))
        pic.lamp((-0.9, 1.9, 1.9), (16, 15, 14), 0.25)
        pic.lamp((1.2, 1.2, 2.2), (5, 5, 5.4), 0.4)
        pic.look.update(ambient=(0.10, 0.10, 0.11), haze=0.0, tone=1.0)

    def window_(pic):
        wx, wy, _ = WINDOWS["ruth"]
        facade(pic, {"ruth": 0.5}, 0.0)
        candlestick(pic, (wx - 0.02, wy - SILL, -0.17), 7, candles=7)
        pic.lamp((wx - 1.4, wy + 1.2, 3.0), (5, 5.5, 7), 0.3)
        pic.look.update(tone=1.0, haze=0.0)

    def rainbow(pic):
        wx, wy, _ = WINDOWS["mia"]
        facade(pic, {"mia": 0.35}, 0.0)
        rainbow_lamp(pic, Place((wx + 0.02, wy - SILL, -0.17), turn(6)), 0.8, 1.5)
        pic.lamp((wx - 1.4, wy + 1.2, 3.0), (5, 5.5, 7), 0.3)
        pic.look.update(tone=1.0, haze=0.0)
    s.sets.update(ruth=lambda pic: (yard(pic), motorcycle(pic, Place((0.25, 0, 1.75), turn(-16)))), pair=yard, mia=height, leuchter=window_, lamp=rainbow)
    # Ruth waves with a spanner. He thinks it is a signal.
    r = s.actor("ruth", Ruth(), (0.62, 0, 1.18), -6, smile=0.9, lids=0.3, see=(-0.2, 1.5, 5), right=(-0.34, 1.34, 0.16), right_way=(-0.2, 1, 0.1), right_palm=(0, 0, -1), right_fist=0.9, left=(0.16, 0.84, 0.34), left_way=(-0.3, 0, 1), left_palm=(0, 1, 0))
    r.place = ("ruth",)

    def spanner(pic, who, t):
        p = who.palm("right") * Place((0, 0.05, -0.03))
        k = pic.thing(p)
        k.box((0.022, 0.26, 0.008), "chrome", (0, 0.06, 0), round=0.004)
        k.ball(0.026, "chrome", (0, 0.20, 0))
        k.box((0.020, 0.05, 0.06), "chrome", (0, 0.222, 0), op=CUT)
    r.hold(spanner)
    # Tom has his arm round Emil.
    t = s.actor("tom", Tom(), (0.25, 0.42, 0.20), -4, smile=0.8, lids=0.3, left=(0.24, 1.0, 0.24), left_way=(-0.5, 0.2, 0.7), left_palm=(0, 0, 1))
    e = s.actor("emil", Emil(), (-0.27, 0.42, 0.22), 8, smile=1.0, lids=0.25, left=(0.12, 1.02, 0.25), left_way=(0.8, 0.4, 0.2), left_palm=(0, 0, 1))
    t.score(-1e8, 0, see=e, right=("world", -0.42, 1.60, 0.16), right_way=(-0.8, -0.5, 0.3), right_palm=(0, 0, 1), right_fist=0.15)
    e.score(-1e8, 0, see=t)
    t.place = e.place = ("pair",)
    # A dangerous lizard, one meter and two.
    m = s.actor("mia", Mia(), (0, 0, 0.42), 0, open=1.0, smile=0.8, brows=(0, 1.0), lids=0.05, see=(0, 0.9, 4), left=(0.20, 0.84, 0.16), right=(-0.20, 0.84, 0.16), left_way=(-0.1, 0.6, 0.8), right_way=(0.1, 0.6, 0.8),
                left_fist=0.5, right_fist=0.5, left_palm=(0, 1, -0.6), right_palm=(0, 1, -0.6))
    m.place = ("mia",)
    s.shot(a, Camera((-0.5, 1.45, 5.6), (0.28, 0.90, 1.5), 58), "ruth")
    s.shot(a + 1, Camera((0.55, 1.75, 3.6), (0.0, 1.62, 0.2), 52), "pair")
    wx, wy, _ = WINDOWS["ruth"]
    s.shot(a + 2, Camera((wx - 0.9, wy - 0.7, 3.2), (wx, wy - 0.38, -0.1), 78), "leuchter")
    s.shot(a + 3, Camera((0, 0.72, 3.1), (0, 0.62, 0.2), 62), "mia")
    wx, wy, _ = WINDOWS["mia"]
    s.shot(a + 4, Camera((wx + 0.9, wy - 0.9, 3.2), (wx, wy - 0.42, -0.1), 78), "lamp")
    s.shot(a + 5, Camera((wx + 0.9, wy - 0.9, 3.2), (wx, wy - 0.42, -0.1), 78), "lamp")
    return s
